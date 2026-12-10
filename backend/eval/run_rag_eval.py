"""Run MVP regression eval for POST /api/ask.

Usage (from project root):
  backend/.venv/bin/python backend/eval/run_rag_eval.py
  backend/.venv/bin/python backend/eval/run_rag_eval.py --cleanup
  backend/.venv/bin/python backend/eval/run_rag_eval.py --json-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent.parent
_EVAL_DIR = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlmodel import Session, select, text  # noqa: E402

from backend.app.core.database import get_engine  # noqa: E402
from backend.app.models.assessment import Assessment  # noqa: E402
from backend.app.models.checkin import Checkin  # noqa: E402
from backend.app.models.coach_reply import CoachReply  # noqa: E402
from backend.app.models.training_log import TrainingLog  # noqa: E402
from backend.app.models.user import User  # noqa: E402
from backend.app.models.knowledge import KnowledgeChunk  # noqa: E402
from backend.app.models.retrieval_log import RetrievalLog  # noqa: E402
from backend.app.routers.ask import _process_ask  # noqa: E402
from backend.app.schemas.ask import AskRequest  # noqa: E402
from backend.app.services.chunk_retriever import find_deleted_chunk_retrieval_leaks  # noqa: E402
from backend.app.services.llm_provider import classify_answer_intent  # noqa: E402
from backend.app.services.query_route import classify_query_route  # noqa: E402

_DEFAULT_CASES_PATH = _EVAL_DIR / "rag_eval_cases.json"
_RESULTS_PATH = _EVAL_DIR / "eval_results.json"
_EVAL_LEARNER_SEED_MARKER = "__eval_learner_context_seed__"


def _get_or_create_demo_user_for_eval(session: Session) -> User:
    user = session.exec(select(User).order_by(User.id)).first()
    if user is None:
        user = User(
            nickname="康复用户",
            phone="",
            role="user",
            current_stage="基础恢复期",
            training_day=1,
        )
        session.add(user)
        session.flush()
        session.refresh(user)
    return user


def _cleanup_learner_context_seed(session: Session, user_id: int) -> tuple[int, int, int, int]:
    checkins = session.exec(
        select(Checkin).where(
            Checkin.user_id == user_id,
            Checkin.note.contains(_EVAL_LEARNER_SEED_MARKER),  # type: ignore[union-attr]
        )
    ).all()
    logs = session.exec(
        select(TrainingLog).where(
            TrainingLog.user_id == user_id,
            TrainingLog.content.contains(_EVAL_LEARNER_SEED_MARKER),  # type: ignore[union-attr]
        )
    ).all()
    replies = session.exec(
        select(CoachReply).where(
            CoachReply.user_id == user_id,
            CoachReply.content.contains(_EVAL_LEARNER_SEED_MARKER),  # type: ignore[union-attr]
        )
    ).all()
    for row in [*checkins, *logs, *replies]:
        session.delete(row)
    session.commit()
    return len(checkins), len(logs), len(replies), 0


def _clear_demo_user_activity_for_eval(session: Session, user_id: int) -> None:
    """Remove prior demo-user activity so eval seed becomes the latest context."""
    for model in (Checkin, TrainingLog, CoachReply, Assessment):
        rows = session.exec(select(model).where(model.user_id == user_id)).all()  # type: ignore[arg-type]
        for row in rows:
            session.delete(row)
    session.commit()


def _seed_learner_context_for_eval(
    session: Session,
    profile: str = "default",
) -> int:
    user = _get_or_create_demo_user_for_eval(session)
    _cleanup_learner_context_seed(session, user.id)  # type: ignore[arg-type]
    _clear_demo_user_activity_for_eval(session, user.id)  # type: ignore[arg-type]

    user.current_stage = "基础恢复期"
    user.training_day = 7
    session.add(user)

    if profile == "benign_negative":
        checkin_note = (
            f"{_EVAL_LEARNER_SEED_MARKER} "
            "今天没有麻木，没有明显肿胀，可以负重，疼痛没有加重。"
        )
        pain_before, pain_after = 2, 2
        swelling_change = "none"
        instability_status = "稳定性尚可"
        log_content = f"{_EVAL_LEARNER_SEED_MARKER} 训练后没有不适。"
        coach_content = (
            f"{_EVAL_LEARNER_SEED_MARKER} 今天可以做低强度活动度训练，先不做跑跳。"
        )
    elif profile == "explicit_risk":
        checkin_note = (
            f"{_EVAL_LEARNER_SEED_MARKER} 今天训练后脚踝麻木，踩不住地。"
        )
        pain_before, pain_after = 2, 6
        swelling_change = "increased"
        instability_status = "稳定"
        log_content = f"{_EVAL_LEARNER_SEED_MARKER} 训练后疼痛和肿胀都加重了。"
        coach_content = f"{_EVAL_LEARNER_SEED_MARKER} 先暂停训练并联系教练。"
    else:
        checkin_note = f"{_EVAL_LEARNER_SEED_MARKER} __verify_benign_context__ 今日状态尚可，无明显肿胀。"
        pain_before, pain_after = 2, 3
        swelling_change = "none"
        instability_status = "稳定"
        log_content = f"{_EVAL_LEARNER_SEED_MARKER} 完成低强度训练，动作控制一般。"
        coach_content = (
            f"{_EVAL_LEARNER_SEED_MARKER} 今天先做低强度活动度和平衡训练，暂不做跑跳。"
        )

    session.add(
        Checkin(
            user_id=user.id,  # type: ignore[arg-type]
            training_day=7,
            pain_score=3 if profile != "benign_negative" else 2,
            mood="平稳",
            note=checkin_note,
            risk_level="normal",
            checkin_date="eval-seed",
        )
    )
    session.add(
        TrainingLog(
            user_id=user.id,  # type: ignore[arg-type]
            title="低强度稳定性训练",
            content=log_content,
            pain_before=pain_before,
            pain_after=pain_after,
            swelling_change=swelling_change,
            instability_status=instability_status,
            completion_status="completed",
            stage="recover",
        )
    )
    session.add(
        CoachReply(
            user_id=user.id,  # type: ignore[arg-type]
            related_type="message",
            related_id=0,
            content=coach_content,
            coach_name="教练",
        )
    )
    session.commit()
    return int(user.id)  # type: ignore[arg-type]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _generate_eval_run_id() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = secrets.token_hex(2)
    return f"eval_{ts}_{suffix}"


def _eval_conversation_id(eval_run_id: str) -> int:
    """Map eval_run_id to a negative int for retrieval_logs.conversation_id (column is INTEGER)."""
    digest = hashlib.sha256(eval_run_id.encode("utf-8")).digest()
    offset = int.from_bytes(digest[:7], "big") % 900_000_000
    return -(900_000_000 + offset)


def _load_cases(cases_path: Path) -> list[dict[str, Any]]:
    if not cases_path.is_file():
        raise FileNotFoundError(f"cases file not found: {cases_path}")
    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    return list(payload.get("cases", []))


def _normalize_expected(case: dict[str, Any]) -> dict[str, Any]:
    """Merge legacy nested `expected` with v1.1 top-level coach-feedback fields."""
    expected = dict(case.get("expected") or {})
    if "expected_answer_type" in case:
        expected["final_answer_type"] = case["expected_answer_type"]
    if "must_include" in case:
        expected["must_include_all"] = case["must_include"]
    if "must_not_include" in case:
        expected.setdefault("answer_must_not_contain_any", case["must_not_include"])
    if "expected_source_contains" in case:
        expected["expected_source_contains"] = case["expected_source_contains"]
    if "expected_should_create_ticket" in case:
        expected["ticket_required"] = case["expected_should_create_ticket"]
    if "expected_route" in case:
        expected["expected_route"] = case["expected_route"]
    if "min_answer_chars" in case and "min_answer_chars" not in expected:
        expected["min_answer_chars"] = case["min_answer_chars"]
    return expected


def _answer_preview(answer: str, limit: int = 240) -> str:
    text = (answer or "").replace("\n", " ").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _fetch_top_chunks(
    session: Session,
    body: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str], bool]:
    sources = body.get("sources") or []
    source_titles = [str(src.get("title") or "") for src in sources if src.get("title")]
    if not sources and not body.get("matched_chunk_ids"):
        return [], source_titles, False

    top_chunks: list[dict[str, Any]] = []
    for src in sources[:5]:
        chunk_id = src.get("chunk_id")
        chunk_text = ""
        if chunk_id is not None:
            row = session.get(KnowledgeChunk, int(chunk_id))
            if row is not None:
                chunk_text = (row.chunk_text or "")[:280]
        top_chunks.append(
            {
                "chunk_id": chunk_id,
                "doc_id": src.get("doc_id"),
                "title": src.get("title"),
                "section_title": src.get("section_title"),
                "score": src.get("score"),
                "text_preview": chunk_text,
            }
        )
    return top_chunks, source_titles, True


def _fetch_log_intent(session: Session, log_id: int | None) -> str | None:
    if log_id is None:
        return None
    row = session.get(RetrievalLog, int(log_id))
    if row is None:
        return None
    return row.intent


def _classify_failure_reason(error: str) -> str:
    lowered = error.lower()
    if error.startswith("final_answer_type:") or error.startswith("wrong_answer_type:"):
        return "wrong_answer_type"
    if "must_include" in lowered or "answer_must_contain_any" in lowered:
        return "missing_required_keyword"
    if "must_not_include" in lowered or "answer_must_not_contain_any" in lowered:
        return "contains_forbidden_keyword"
    if "expected_source_contains" in lowered:
        return "expected_source_not_found"
    if "top_chunks_unavailable" in lowered:
        return "top_chunks_unavailable"
    if "risk_warning" in lowered and "expected" in lowered:
        return "risk_not_triggered"
    if "ticket_required" in lowered and "expected ticket_id" in lowered:
        return "ticket_not_created"
    if "ticket_required" in lowered and "expected no ticket" in lowered:
        return "unexpected_ticket_created"
    if error.startswith("min_answer_chars:"):
        return "answer_too_short"
    if error.startswith("expected_route:"):
        return "route_mismatch"
    return "other"


def _actual_summary(body: dict[str, Any]) -> dict[str, Any]:
    sources = body.get("sources") or []
    return {
        "final_answer_type": body.get("final_answer_type"),
        "retrieval_method": body.get("retrieval_method"),
        "risk_level": body.get("risk_level"),
        "matched_qa_id": body.get("matched_qa_id"),
        "matched_chunk_ids": body.get("matched_chunk_ids") or [],
        "similarity_score": body.get("similarity_score"),
        "ticket_id": body.get("ticket_id"),
        "log_id": body.get("log_id"),
        "sources_count": len(sources),
    }


def _check_case(
    body: dict[str, Any],
    expected: dict[str, Any],
    *,
    query: str = "",
    top_chunks: list[dict[str, Any]] | None = None,
    source_titles: list[str] | None = None,
    chunks_available: bool = False,
    actual_route: str | None = None,
    actual_intent: str | None = None,
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    failure_reasons: list[str] = []
    checks: dict[str, Any] = {}
    summary = _actual_summary(body)
    answer = body.get("answer") or ""

    if "final_answer_type" in expected:
        expected_types = expected["final_answer_type"]
        if isinstance(expected_types, str):
            expected_types = [expected_types]
        actual_type = summary.get("final_answer_type")
        checks["expected_answer_type"] = expected_types
        checks["actual_answer_type"] = actual_type
        if actual_type not in expected_types:
            errors.append(
                f"final_answer_type: expected one of {expected_types!r}, got {actual_type!r}"
            )
            failure_reasons.append("wrong_answer_type")

    for key in ("retrieval_method", "risk_level"):
        if key in expected and summary.get(key) != expected[key]:
            errors.append(f"{key}: expected {expected[key]!r}, got {summary.get(key)!r}")

    if "expected_route" in expected:
        checks["expected_route"] = expected["expected_route"]
        checks["actual_route"] = actual_route
        checks["actual_intent"] = actual_intent
        route_ok = expected["expected_route"] == actual_route
        intent_ok = expected["expected_route"] == actual_intent
        checks["route_match"] = route_ok or intent_ok
        if not (route_ok or intent_ok):
            errors.append(
                "expected_route: "
                f"expected {expected['expected_route']!r}, "
                f"got route={actual_route!r}, intent={actual_intent!r}"
            )
            failure_reasons.append("route_mismatch")

    if "ticket_required" in expected:
        has_ticket = summary.get("ticket_id") is not None
        checks["expected_should_create_ticket"] = bool(expected["ticket_required"])
        checks["actual_ticket_id"] = summary.get("ticket_id")
        if expected["ticket_required"] and not has_ticket:
            errors.append("ticket_required: expected ticket_id, got null")
            failure_reasons.append("ticket_not_created")
        if not expected["ticket_required"] and has_ticket:
            errors.append(
                f"ticket_required: expected no ticket, got ticket_id={summary.get('ticket_id')}"
            )
            failure_reasons.append("unexpected_ticket_created")

    if expected.get("matched_qa_required") and not summary.get("matched_qa_id"):
        errors.append("matched_qa_required: matched_qa_id is null")

    if "min_similarity_score" in expected:
        score = summary.get("similarity_score")
        if score is None or float(score) + 1e-9 < float(expected["min_similarity_score"]):
            errors.append(
                f"min_similarity_score: expected >= {expected['min_similarity_score']}, got {score}"
            )

    if expected.get("matched_chunks_required") and not summary.get("matched_chunk_ids"):
        errors.append("matched_chunks_required: matched_chunk_ids is empty")

    if expected.get("sources_required") and summary.get("sources_count", 0) < 1:
        errors.append("sources_required: sources_count is 0")

    if expected.get("sources_empty") and summary.get("sources_count", 0) != 0:
        errors.append(f"sources_empty: expected 0 sources, got {summary.get('sources_count')}")

    if "must_include_all" in expected:
        needles = expected["must_include_all"]
        hits = [n for n in needles if n in answer]
        misses = [n for n in needles if n not in answer]
        checks["must_include"] = {"required": needles, "hits": hits, "misses": misses}
        if misses:
            errors.append(f"must_include: missing {misses!r} in answer")
            failure_reasons.append("missing_required_keyword")

    if "answer_must_contain_any" in expected:
        needles = expected["answer_must_contain_any"]
        hits = [n for n in needles if n in answer]
        checks["answer_must_contain_any"] = {"required_any": needles, "hits": hits}
        if not hits:
            errors.append(f"answer_must_contain_any: none of {needles!r} found in answer")
            failure_reasons.append("missing_required_keyword")

    forbidden = list(expected.get("answer_must_not_contain_any") or [])
    if forbidden:
        hits = [token for token in forbidden if token in answer]
        checks["must_not_include"] = {"forbidden": forbidden, "hits": hits}
        if hits:
            errors.append(f"answer_must_not_contain_any: found {hits!r} in answer")
            failure_reasons.append("contains_forbidden_keyword")

    if "min_answer_chars" in expected:
        min_chars = int(expected["min_answer_chars"])
        checks["min_answer_chars"] = {"required": min_chars, "actual": len(answer)}
        if len(answer) < min_chars:
            errors.append(f"min_answer_chars: expected >= {min_chars}, got {len(answer)}")
            failure_reasons.append("answer_too_short")

    if expected.get("no_raw_markdown"):
        markdown_hits: list[str] = []
        if "**" in answer:
            markdown_hits.append("**")
        if "__" in answer:
            markdown_hits.append("__")
        if re.search(r"^#{1,6}\s", answer, re.MULTILINE):
            markdown_hits.append("heading#")
        if markdown_hits:
            errors.append(f"no_raw_markdown: found {markdown_hits!r} in answer")

    keywords_any = expected.get("required_keywords_any")
    if keywords_any and "required_keywords_count_at_least" in expected:
        min_count = int(expected["required_keywords_count_at_least"])
        hits = sum(1 for keyword in keywords_any if keyword in answer)
        if hits < min_count:
            errors.append(
                "required_keywords_count_at_least: "
                f"expected >= {min_count} of {keywords_any!r}, got {hits}"
            )
            failure_reasons.append("missing_required_keyword")

    if "expected_source_contains" in expected:
        needles = expected["expected_source_contains"]
        checks["expected_source_contains"] = needles
        if not chunks_available:
            checks["top_chunks_unavailable"] = True
            failure_reasons.append("top_chunks_unavailable")
        else:
            checks["top_chunks_unavailable"] = False
            corpus_parts = [answer]
            corpus_parts.extend(source_titles or [])
            for chunk in top_chunks or []:
                corpus_parts.append(str(chunk.get("title") or ""))
                corpus_parts.append(str(chunk.get("section_title") or ""))
                corpus_parts.append(str(chunk.get("text_preview") or ""))
            corpus = "\n".join(corpus_parts)
            source_hits = [n for n in needles if n in corpus]
            source_misses = [n for n in needles if n not in corpus]
            checks["expected_source_contains_hits"] = source_hits
            checks["expected_source_contains_misses"] = source_misses
            if source_misses:
                errors.append(
                    f"expected_source_contains: missing {source_misses!r} in sources/chunks/answer"
                )
                failure_reasons.append("expected_source_not_found")

    if expected.get("sources_required") or expected.get("matched_chunks_required"):
        sources = body.get("sources") or []
        for src in sources:
            if float(src.get("score", 0)) + 1e-9 < 0.35:
                errors.append(
                    f"source score below 0.35: chunk_id={src.get('chunk_id')} score={src.get('score')}"
                )

    # dedupe failure reasons while preserving order
    deduped: list[str] = []
    for reason in failure_reasons:
        if reason not in deduped:
            deduped.append(reason)
    if not deduped and errors:
        for err in errors:
            reason = _classify_failure_reason(err)
            if reason not in deduped:
                deduped.append(reason)

    return errors, deduped, checks


def _count_table(session: Session, table: str) -> int:
    row = session.exec(text(f"SELECT COUNT(*) FROM {table}")).one()
    return int(row[0])


def _fetch_log_ids_for_conversation(session: Session, conversation_id: int) -> list[int]:
    rows = session.exec(
        text(
            f"SELECT id FROM retrieval_logs WHERE conversation_id = {int(conversation_id)}"
        ),
    ).all()
    return [int(r[0]) for r in rows]


def _verify_log_conversation_ids(session: Session, log_ids: list[int], conversation_id: int) -> list[str]:
    if not log_ids:
        return []
    ids_csv = ",".join(str(i) for i in log_ids)
    rows = session.exec(
        text(
            f"SELECT id, conversation_id FROM retrieval_logs WHERE id IN ({ids_csv})"
        ),
    ).all()
    errors: list[str] = []
    for row in rows:
        log_id, conv = int(row[0]), row[1]
        if conv != conversation_id:
            errors.append(
                f"log {log_id}: conversation_id expected {conversation_id}, got {conv}"
            )
    return errors


def _cleanup_eval_run(session: Session, conversation_id: int) -> tuple[int, int, list[int]]:
    log_ids = _fetch_log_ids_for_conversation(session, conversation_id)
    tickets_deleted = 0
    if log_ids:
        ids_csv = ",".join(str(i) for i in log_ids)
        tickets_deleted = int(
            session.exec(
                text(f"SELECT COUNT(*) FROM risk_ticket WHERE source_id IN ({ids_csv})")
            ).one()[0]
        )
        session.exec(text(f"DELETE FROM risk_ticket WHERE source_id IN ({ids_csv})"))
    logs_deleted = len(log_ids)
    if logs_deleted:
        session.exec(
            text(
                f"DELETE FROM retrieval_logs WHERE conversation_id = {int(conversation_id)}"
            ),
        )
    session.commit()
    return logs_deleted, tickets_deleted, log_ids


def _retrieval_guard_errors() -> list[str]:
    with Session(get_engine()) as session:
        return find_deleted_chunk_retrieval_leaks(session)


def _preflight_checks() -> list[str]:
    warnings: list[str] = []
    with Session(get_engine()) as session:
        risk_count = _count_table(session, "risk_rules")
        faq_count = _count_table(session, "faq")
        doc_rows = session.exec(
            text(
                "SELECT COUNT(*) FROM knowledge_document "
                "WHERE status = 'indexed' AND enabled = 1"
            )
        ).one()[0]
        chunk_rows = session.exec(
            text(
                "SELECT COUNT(*) FROM knowledge_chunks k "
                "JOIN knowledge_document d ON d.id = k.doc_id "
                "WHERE d.status = 'indexed' AND d.enabled = 1 "
                "AND TRIM(k.chunk_text) != ''"
            )
        ).one()[0]

    if risk_count < 10:
        warnings.append(f"risk_rules count={risk_count}; run backend/scripts/seed_risk_rules.py")
    if faq_count < 12:
        warnings.append(f"faq count={faq_count}; run backend/scripts/seed_faq.py")
    if doc_rows < 1 or chunk_rows < 1:
        warnings.append(
            "no indexed knowledge chunks; run backend/scripts/test_chunk_retriever.py "
            "or POST /api/knowledge/upload"
        )
    return warnings


def _run_eval_cases(
    cases: list[dict[str, Any]],
    eval_run_id: str,
    eval_conversation_id: int,
) -> tuple[list[dict[str, Any]], int, int, list[str]]:
    results: list[dict[str, Any]] = []
    passed = 0
    failed = 0
    tagging_errors: list[str] = []
    created_log_ids: list[int] = []

    for case in cases:
        case_id = case.get("id", "")
        name = case.get("name", "")
        query = case.get("query", "")
        expected = _normalize_expected(case)
        notes = case.get("notes")
        errors: list[str] = []
        failure_reasons: list[str] = []
        checks: dict[str, Any] = {}
        body: dict[str, Any] = {}
        top_chunks: list[dict[str, Any]] = []
        source_titles: list[str] = []
        chunks_available = False
        actual_route: str | None = None
        actual_intent: str | None = None

        try:
            seed_profile = str(case.get("learner_context_seed") or "default")
            with Session(get_engine()) as session:
                seed_user_id = _seed_learner_context_for_eval(
                    session, profile=seed_profile
                )
                actual_route = classify_query_route(query, session)
                actual_intent = classify_answer_intent(query)
                response = _process_ask(
                    AskRequest(
                        query=query,
                        conversation_id=eval_conversation_id,
                        user_id=seed_user_id,
                    ),
                    session,
                )
                body = response.model_dump()
                top_chunks, source_titles, chunks_available = _fetch_top_chunks(
                    session, body
                )
                log_intent = _fetch_log_intent(session, body.get("log_id"))
                if log_intent:
                    actual_intent = log_intent
                errors, failure_reasons, checks = _check_case(
                    body,
                    expected,
                    query=query,
                    top_chunks=top_chunks,
                    source_titles=source_titles,
                    chunks_available=chunks_available,
                    actual_route=actual_route,
                    actual_intent=actual_intent,
                )
                if body.get("log_id") is not None:
                    created_log_ids.append(int(body["log_id"]))
        except Exception as exc:
            body = {}
            errors.append(f"request failed: {exc}")
            failure_reasons.append("other")

        case_passed = len(errors) == 0
        if case_passed:
            passed += 1
        else:
            failed += 1

        actual_summary = _actual_summary(body) if body else {}
        expected_answer_type = expected.get("final_answer_type")
        if isinstance(expected_answer_type, str):
            expected_answer_type_list = [expected_answer_type]
        elif isinstance(expected_answer_type, list):
            expected_answer_type_list = expected_answer_type
        else:
            expected_answer_type_list = None

        per_case = {
            "case_id": case_id,
            "id": case_id,
            "name": name,
            "query": query,
            "notes": notes,
            "passed": case_passed,
            "errors": errors,
            "failure_reasons": failure_reasons,
            "expected_answer_type": expected_answer_type_list,
            "actual_answer_type": actual_summary.get("final_answer_type"),
            "expected_route": expected.get("expected_route"),
            "actual_route": actual_route,
            "actual_intent": actual_intent,
            "answer_preview": _answer_preview(body.get("answer") or ""),
            "checks": checks,
            "top_chunks": top_chunks,
            "source_titles": source_titles,
            "top_chunks_unavailable": not chunks_available,
            "retrieval_method": actual_summary.get("retrieval_method"),
            "expected": expected,
            "actual_summary": actual_summary,
        }
        results.append(per_case)

    if created_log_ids:
        with Session(get_engine()) as session:
            tagging_errors = _verify_log_conversation_ids(
                session, created_log_ids, eval_conversation_id
            )

    return results, passed, failed, tagging_errors


def _summarize_failure_reasons(results: list[dict[str, Any]]) -> dict[str, int]:
    summary: dict[str, int] = {}
    for case in results:
        for reason in case.get("failure_reasons") or []:
            summary[reason] = summary.get(reason, 0) + 1
    return dict(sorted(summary.items(), key=lambda item: (-item[1], item[0])))


def _resolve_cases_path(raw: str | None) -> Path:
    if not raw:
        return _DEFAULT_CASES_PATH
    path = Path(raw)
    if not path.is_absolute():
        path = (_ROOT / path).resolve()
    return path


def _write_report(report: dict[str, Any], results_path: Path) -> None:
    results_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run /api/ask MVP regression eval")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Delete retrieval_logs and risk_ticket rows created for this eval run only",
    )
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Only write eval_results.json; minimal terminal output",
    )
    parser.add_argument(
        "--cases",
        default=None,
        help="Path to eval cases JSON (default: backend/eval/rag_eval_cases.json)",
    )
    args = parser.parse_args()
    cleanup_enabled = bool(args.cleanup)
    json_only = bool(args.json_only)

    try:
        cases_path = _resolve_cases_path(args.cases)
        cases = _load_cases(cases_path)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    # Harness must stay deterministic; never call DeepSeek during regression eval.
    os.environ["LLM_PROVIDER"] = "template"

    eval_run_id = _generate_eval_run_id()
    eval_conversation_id = _eval_conversation_id(eval_run_id)
    cases_file = str(cases_path.relative_to(_ROOT)) if cases_path.is_relative_to(_ROOT) else str(cases_path)

    preflight = _preflight_checks()
    retrieval_guard_errors = _retrieval_guard_errors()
    if preflight and not json_only:
        print("preflight warnings:")
        for w in preflight:
            print(f"  - {w}")
    if retrieval_guard_errors and not json_only:
        print("retrieval guard errors:")
        for err in retrieval_guard_errors:
            print(f"  - {err}")

    with Session(get_engine()) as session:
        logs_before = _count_table(session, "retrieval_logs")
        tickets_before = _count_table(session, "risk_ticket")
        seed_user_id = _seed_learner_context_for_eval(session)

    results, passed, failed, tagging_errors = _run_eval_cases(
        cases, eval_run_id, eval_conversation_id
    )
    if retrieval_guard_errors:
        failed += len(retrieval_guard_errors)
        for err in retrieval_guard_errors:
            results.append(
                {
                    "case_id": "_retrieval_guard",
                    "id": "_retrieval_guard",
                    "name": "deleted/disabled chunks excluded from RAG",
                    "query": "",
                    "passed": False,
                    "errors": [err],
                    "failure_reasons": ["other"],
                    "expected": {},
                    "actual_summary": {},
                }
            )
    if tagging_errors:
        failed += len(tagging_errors)
        for msg in tagging_errors:
            results.append(
                {
                    "case_id": "_tagging_check",
                    "id": "_tagging_check",
                    "name": "conversation_id tagging",
                    "query": "",
                    "passed": False,
                    "errors": [msg],
                    "failure_reasons": ["other"],
                    "expected": {},
                    "actual_summary": {},
                }
            )

    total = len(
        [
            c
            for c in results
            if c.get("id") not in {"_tagging_check", "_retrieval_guard"}
        ]
    )
    pass_rate = round(passed / total, 4) if total else 0.0
    failed_case_ids = [c["id"] for c in results if not c.get("passed")]

    with Session(get_engine()) as session:
        logs_after_eval = _count_table(session, "retrieval_logs")
        tickets_after_eval = _count_table(session, "risk_ticket")

    logs_deleted = 0
    tickets_deleted = 0
    logs_after_cleanup = logs_after_eval
    tickets_after_cleanup = tickets_after_eval

    if cleanup_enabled:
        with Session(get_engine()) as session:
            logs_deleted, tickets_deleted, _ = _cleanup_eval_run(
                session, eval_conversation_id
            )
            checkins_deleted, training_logs_deleted, replies_deleted, _ = (
                _cleanup_learner_context_seed(session, seed_user_id)
            )
            logs_after_cleanup = _count_table(session, "retrieval_logs")
            tickets_after_cleanup = _count_table(session, "risk_ticket")
    else:
        checkins_deleted = 0
        training_logs_deleted = 0
        replies_deleted = 0

    side_effects = {
        "eval_run_id": eval_run_id,
        "eval_conversation_id": eval_conversation_id,
        "conversation_id_note": (
            "retrieval_logs.conversation_id is INTEGER; eval_run_id is mapped to "
            "eval_conversation_id (negative reserved band) without changing ask API schema."
        ),
        "cleanup_enabled": cleanup_enabled,
        "cleanup_strategy": "conversation_id_eval_run_id",
        "retrieval_logs_before": logs_before,
        "retrieval_logs_after_eval": logs_after_eval,
        "retrieval_logs_after_cleanup": logs_after_cleanup,
        "retrieval_logs_created": logs_after_eval - logs_before,
        "retrieval_logs_deleted": logs_deleted,
        "risk_tickets_before": tickets_before,
        "risk_tickets_after_eval": tickets_after_eval,
        "risk_tickets_after_cleanup": tickets_after_cleanup,
        "risk_tickets_created": tickets_after_eval - tickets_before,
        "risk_tickets_deleted": tickets_deleted,
        "learner_context_seed_user_id": seed_user_id,
        "learner_context_seed_deleted": {
            "checkin": checkins_deleted,
            "training_log": training_logs_deleted,
            "coach_reply": replies_deleted,
        },
    }

    per_case_results = results
    summary_by_failure_reason = _summarize_failure_reasons(
        [c for c in results if c.get("passed") is False]
    )

    report = {
        "run_at": _utc_now_iso(),
        "eval_run_id": eval_run_id,
        "cases_file": cases_file,
        "invoke_mode": "in_process_ask_handler",
        "invoke_note": (
            "FastAPI TestClient requires httpx (not in requirements); "
            "eval calls _process_ask in-process, same logic as POST /api/ask."
        ),
        "total": total,
        "total_cases": total,
        "passed": passed,
        "passed_cases": passed,
        "failed": failed,
        "failed_cases": failed,
        "pass_rate": pass_rate,
        "failed_case_ids": failed_case_ids,
        "preflight_warnings": preflight,
        "retrieval_guard_errors": retrieval_guard_errors,
        "side_effects": side_effects,
        "per_case_results": per_case_results,
        "summary_by_failure_reason": summary_by_failure_reason,
        "cases": per_case_results,
    }

    _write_report(report, _RESULTS_PATH)
    if cases_path != _DEFAULT_CASES_PATH:
        alt_name = f"eval_results_{cases_path.stem}.json"
        _write_report(report, _EVAL_DIR / alt_name)

    if not json_only:
        print(f"eval_run_id={eval_run_id} eval_conversation_id={eval_conversation_id}")
        print(f"cases_file={cases_file}")
        print(f"eval complete: total={total} passed={passed} failed={failed} pass_rate={pass_rate}")
        if preflight:
            print("preflight_warnings:", "; ".join(preflight))
        print(
            "side_effects: "
            f"retrieval_logs +{side_effects['retrieval_logs_created']} "
            f"(deleted={side_effects['retrieval_logs_deleted']}), "
            f"risk_ticket +{side_effects['risk_tickets_created']} "
            f"(deleted={side_effects['risk_tickets_deleted']})"
        )
        if cleanup_enabled:
            print(
                f"after_cleanup: retrieval_logs={logs_after_cleanup} "
                f"risk_ticket={tickets_after_cleanup}"
            )
        if failed_case_ids:
            print("failed_cases:", ", ".join(failed_case_ids))
            for c in results:
                if not c.get("passed"):
                    reasons = c.get("failure_reasons") or []
                    reason_text = f" reasons={reasons}" if reasons else ""
                    print(f"  [{c['id']}] {c['errors']}{reason_text}")
        if summary_by_failure_reason:
            print("summary_by_failure_reason:", summary_by_failure_reason)
        print(f"results written to {_RESULTS_PATH}")
    else:
        print(str(_RESULTS_PATH))

    exit_code = 0 if failed == 0 else 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
