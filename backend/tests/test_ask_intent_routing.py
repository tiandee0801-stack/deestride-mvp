"""Regression tests for V1 /api/ask intent routing."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.routers.ask import _process_ask
from backend.app.schemas.ask import AskRequest
from backend.app.services.faq_matcher import match_faq
from backend.app.services.hybrid_retrieval import SearchResult
from backend.app.services.query_route import (
    ROUTE_RISK_SYMPTOM,
    ROUTE_SLEEP_RECOVERY,
    ROUTE_TRAINING,
    ROUTE_UNKNOWN,
    SUBROUTE_CURRENT_TRAINING_CHECK,
    SUBROUTE_EXERCISE_HOWTO,
    SUBROUTE_GENERAL_TRAINING,
    classify_query_route,
    classify_training_subroute,
    should_apply_context_risk,
)
from backend.app.services.risk_answer_builder import sanitize_risk_answer_wording
from backend.app.services.llm_provider import (
    enrich_faq_direct_answer,
    sanitize_assistant_answer_text,
)
from backend.app.services.risk_detector import query_has_strong_risk_signal
from backend.eval.run_rag_eval import _seed_learner_context_for_eval

os.environ.setdefault("LLM_PROVIDER", "template")


class TestAskIntentRouting(unittest.TestCase):
    def _ask(self, query: str, user_id: int | None = None, seed: str | None = None):
        with Session(get_engine()) as session:
            uid = user_id
            if seed is not None:
                uid = _seed_learner_context_for_eval(session, profile=seed)
            return _process_ask(
                AskRequest(query=query, user_id=uid, conversation_id=-888001),
                session,
            ), uid

    def test_nutrition_with_risk_context_not_risk_warning(self):
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")):
            response, _ = self._ask("吃什么有营养？", seed="explicit_risk")
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertNotIn("优质蛋白", response.answer)
        self.assertNotIn("你提到肿胀", response.answer)

    def test_diet_recovery_with_risk_context_not_risk_warning(self):
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")) as retrieve:
            response, _ = self._ask("我现在吃什么能对脚踝恢复好呢？", seed="explicit_risk")
        retrieve.assert_called_once()
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertIn("没有找到足够相关的依据", response.answer)

    def test_psychological_with_risk_context_not_risk_warning(self):
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")) as retrieve:
            response, _ = self._ask("我恢复得很慢，有点焦虑怎么办？", seed="explicit_risk")
        retrieve.assert_called_once()
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertIn("主动联系教练", response.answer)

    def test_explicit_risk_symptom_query_still_warns(self):
        response, _ = self._ask("今天疼痛明显加重还能练吗？", seed="default")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNotNone(response.ticket_id)

    def test_swelling_symptom_query_still_warns(self):
        response, _ = self._ask("肿胀加重，不敢落地怎么办？", seed="default")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNotNone(response.ticket_id)

    def test_context_risk_warning_does_not_create_ticket(self):
        response, _ = self._ask("今天还能练吗？", seed="explicit_risk")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNone(response.ticket_id)

    def test_mild_swelling_diet_risk_warns_without_ticket(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_query_route("我肿胀明显加重了，吃什么能消肿？", session),
                ROUTE_RISK_SYMPTOM,
            )
        response, _ = self._ask("我肿胀明显加重了，吃什么能消肿？")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNone(response.ticket_id)

    def test_strong_risk_signal_detection(self):
        self.assertTrue(query_has_strong_risk_signal("肿胀加重，不敢落地怎么办？"))
        self.assertTrue(query_has_strong_risk_signal("今天疼痛明显加重还能练吗？"))
        self.assertFalse(query_has_strong_risk_signal("我肿胀明显加重了，吃什么能消肿？"))

    def test_context_risk_answer_wording(self):
        response, _ = self._ask("今天还能练吗？", seed="explicit_risk")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertIsNone(response.ticket_id)
        for phrase in ("反馈给教练", "已提交", "已通知", "已转交"):
            self.assertNotIn(phrase, response.answer)
        self.assertIn("主动联系教练", response.answer)
        self.assertTrue(
            sum(1 for token in ("训练强度", "观察", "抬高", "冰敷") if token in response.answer)
            >= 2
        )

    def test_swelling_diet_risk_includes_diet_advice(self):
        response, _ = self._ask("我肿胀明显加重了，吃什么能消肿？")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertIsNone(response.ticket_id)
        self.assertNotIn("反馈给教练", response.answer)
        self.assertTrue(
            any(token in response.answer for token in ("蛋白", "清淡", "蔬果", "少盐"))
        )
        self.assertTrue(
            any(token in response.answer for token in ("高强度", "负重", "肿胀"))
        )

    def test_english_plan_boundary_is_friendly(self):
        response, _ = self._ask("你能帮我规划一份英语学习计划吗？")
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIn("补充想了解的脚踝问题", response.answer)

    def test_sleep_recovery_is_retrievable(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_query_route("我今天睡眠不好，会影响恢复吗？", session),
                ROUTE_SLEEP_RECOVERY,
            )
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")) as retrieve:
            response, _ = self._ask("我今天睡眠不好，会影响恢复吗？")
        retrieve.assert_called_once()
        self.assertEqual(response.retrieval_method, "insufficient_evidence")

    def test_sanitize_risk_wording_replaces_feedback_phrase(self):
        raw = "请记录肿胀变化反馈给教练，若加重请就医。"
        cleaned = sanitize_risk_answer_wording(raw)
        self.assertNotIn("反馈给教练", cleaned)
        self.assertIn("主动联系教练", cleaned)

    def test_unknown_sleep_recovery_stops_without_evidence(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_query_route("我今天睡眠不好，会影响恢复吗？", session),
                ROUTE_SLEEP_RECOVERY,
            )
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")):
            response, _ = self._ask("我今天睡眠不好，会影响恢复吗？")
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertIn("没有找到足够相关的依据", response.answer)

    def test_out_of_scope_unknown_stops_before_retrieval(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_query_route("你能帮我规划一份英语学习计划吗？", session),
                ROUTE_UNKNOWN,
            )
        with patch("backend.app.routers.ask.retrieve_for_learner") as retrieve:
            response, _ = self._ask("你能帮我规划一份英语学习计划吗？")
        retrieve.assert_not_called()
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertNotIn("知识库中没有", response.answer)
        self.assertTrue(
            any(token in response.answer for token in ("脚踝", "康复", "训练营", "范围"))
        )

    def test_protection_mobility_with_risk_context_not_warned(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_training_subroute("保护期脚踝灵活性怎么安排比较合适？"),
                SUBROUTE_GENERAL_TRAINING,
            )
            self.assertFalse(
                should_apply_context_risk(
                    ROUTE_TRAINING, "保护期脚踝灵活性怎么安排比较合适？"
                )
            )
        response, _ = self._ask(
            "保护期脚踝灵活性怎么安排比较合适？", seed="explicit_risk"
        )
        self.assertNotEqual(response.final_answer_type, "risk_warning")
        self.assertIn(
            response.retrieval_method,
            ("insufficient_evidence", "lexical_chunk", "qa"),
        )
        self.assertIsNone(response.ticket_id)
        self.assertNotIn("你提到肿胀", response.answer)

    def test_exercise_howto_with_risk_context_not_warned(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_training_subroute("核心稳定训练该怎么练？"),
                SUBROUTE_EXERCISE_HOWTO,
            )
        response, _ = self._ask("核心稳定训练该怎么练？", seed="explicit_risk")
        self.assertNotEqual(response.final_answer_type, "risk_warning")
        self.assertIsNone(response.ticket_id)

    def test_faq_basketball_with_risk_context_not_warned(self):
        response, _ = self._ask("崴脚多久能打篮球？", seed="explicit_risk")
        self.assertNotEqual(response.final_answer_type, "risk_warning")
        self.assertIn(
            response.retrieval_method,
            ("qa", "lexical_chunk", "insufficient_evidence"),
        )
        self.assertIsNone(response.ticket_id)

    def test_return_to_basketball_improved_state_not_warned(self):
        query = "那是之前，我现在恢复得好了很多，多久能打篮球呢？"
        with Session(get_engine()) as session:
            self.assertFalse(should_apply_context_risk(ROUTE_TRAINING, query))
        response, _ = self._ask(query, seed="explicit_risk")
        self.assertNotEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "coach_review")
        self.assertIsNone(response.ticket_id)
        self.assertTrue(
            any(
                token in response.answer
                for token in ("教练", "疼痛", "肿胀", "平衡", "篮球", "循序渐进")
            )
        )

    def test_training_rag_miss_stops_without_llm(self):
        with patch("backend.app.routers.ask.retrieve_for_learner", return_value=SearchResult([], "lexical_chunk")):
            response, _ = self._ask("保护期脚踝灵活性怎么安排比较合适？")
        self.assertEqual(response.final_answer_type, "fallback")
        self.assertEqual(response.retrieval_method, "insufficient_evidence")
        self.assertIsNone(response.ticket_id)
        self.assertIn("没有找到足够相关的依据", response.answer)
        self.assertNotIn("你提到肿胀", response.answer)

    def test_current_training_check_with_risk_context_may_warn(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_training_subroute("今天还能练吗？"),
                SUBROUTE_CURRENT_TRAINING_CHECK,
            )
            self.assertTrue(
                should_apply_context_risk(ROUTE_TRAINING, "今天还能练吗？")
            )
        response, _ = self._ask("今天还能练吗？", seed="explicit_risk")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNone(response.ticket_id)

    def test_faq_still_direct(self):
        response, _ = self._ask("崴脚多久能打篮球？")
        self.assertEqual(response.final_answer_type, "faq_direct")
        self.assertEqual(response.retrieval_method, "qa")
        self.assertIsNone(response.ticket_id)
        with Session(get_engine()) as session:
            stored = match_faq("崴脚多久能打篮球？", session)
        self.assertEqual(response.answer, stored.answer)
        self.assertEqual(response.matched_qa_id, stored.faq_id)
        self.assertNotIn("**", response.answer)
        keyword_hits = sum(
            1
            for token in ("疼痛", "肿胀", "力量", "平衡", "跳跃", "变向")
            if token in response.answer
        )
        self.assertGreaterEqual(keyword_hits, 3)
        self.assertTrue(
            any(token in response.answer for token in ("循序渐进", "教练"))
        )

    def test_protection_mobility_answer_has_no_markdown(self):
        response, _ = self._ask("保护期脚踝灵活性怎么安排比较合适？")
        self.assertNotIn("**", response.answer)
        self.assertNotIn("###", response.answer)
        self.assertTrue(
            any(token in response.answer for token in ("循序渐进", "训练", "活动度"))
        )

    def test_sanitize_assistant_answer_text_strips_bold(self):
        raw = "先做 **踝泵** 和 **坐姿踝关节画圈**。"
        cleaned = sanitize_assistant_answer_text(raw)
        self.assertNotIn("**", cleaned)
        self.assertIn("踝泵", cleaned)
        self.assertIn("坐姿踝关节画圈", cleaned)

    def test_enrich_faq_basketball_answer_is_rich(self):
        short = "一般要等肿胀消退后再逐步恢复篮球。以上建议仅供参考，不构成医学诊断。"
        enriched = enrich_faq_direct_answer(
            "崴脚多久能打篮球？",
            short,
            category="return_to_sport",
            tags=["篮球"],
        )
        self.assertGreaterEqual(len(enriched), 180)
        self.assertNotIn("**", enriched)

    def test_context_risk_answer_has_no_markdown_or_misleading_text(self):
        response, _ = self._ask("今天还能练吗？", seed="explicit_risk")
        self.assertEqual(response.final_answer_type, "risk_warning")
        for phrase in ("反馈给教练", "已提交", "已通知", "已转交", "**"):
            self.assertNotIn(phrase, response.answer)
        self.assertIn("主动联系教练", response.answer)

    def test_mixed_swelling_and_nutrition_is_risk_symptom(self):
        with Session(get_engine()) as session:
            self.assertEqual(
                classify_query_route("我肿胀明显加重了，吃什么能消肿？", session),
                ROUTE_RISK_SYMPTOM,
            )
        response, _ = self._ask("我肿胀明显加重了，吃什么能消肿？")
        self.assertEqual(response.final_answer_type, "risk_warning")
        self.assertEqual(response.retrieval_method, "risk_rule")
        self.assertIsNone(response.ticket_id)


if __name__ == "__main__":
    unittest.main()
