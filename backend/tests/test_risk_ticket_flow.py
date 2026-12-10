from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Barrier
from time import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.core.database import get_session
from backend.app.models.auth_session import CoachApproval
from backend.app.models.coach_reply import CoachReply
from backend.app.models.delivery import DeliveryTask
from backend.app.models.knowledge import FAQ
from backend.app.models.retrieval_log import RetrievalLog
from backend.app.models.risk_rule import RiskRule
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.routers import (
    admin_coach_replies, admin_retrieval_logs, admin_risk_tickets, admin_stats,
    admin_users, ask, coach_replies,
)
from backend.app.schemas.camps import Camp, DecisionCreate, ScreeningUpdate
from backend.app.services.auth_sessions import issue_session
from backend.app.services.camp_access import (
    apply_for_camp, assign_coach, decide_camp, revoke_coach_assignment, submit_screening,
)
from backend.app.services.chunk_retriever import ChunkRetrievalItem
from backend.app.services.hybrid_retrieval import SearchResult


RISK_QUERY = "我现在脚踝麻木，吃什么比较好？"


@dataclass
class TicketTest:
    client: TestClient
    ids: dict[str, int]
    tokens: dict[str, str]
    engine: Engine

    def request(self, actor, method, path, **kwargs):
        return self.client.request(
            method, f"/api/{path}", headers={"Authorization": f"Bearer {self.tokens[actor]}"}, **kwargs
        )

    def ask(self, query=RISK_QUERY, *, conversation_id=17):
        return self.request("learner", "POST", "ask", json={"query": query, "conversation_id": conversation_id})

    def history(self, *, conversation_id=17):
        return self.request(
            "learner", "GET", "ask/history",
            params={"user_id": self.ids["learner"], "conversation_id": conversation_id},
        ).json()


@pytest.fixture
def api(tmp_path, monkeypatch) -> Generator[TicketTest, None, None]:
    monkeypatch.setenv("LLM_PROVIDER", "template")
    engine = create_engine(f"sqlite:///{tmp_path / 'tickets.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        accounts = {"learner": "student", "other": "student", "coach": "coach", "unassigned": "coach"}
        users = {name: User(nickname=name, role=role) for name, role in accounts.items()}
        session.add_all(users.values())
        session.flush()
        ids: dict[str, int] = {}
        for name, user in users.items():
            assert user.id is not None
            ids[name] = user.id
        for name in ("coach", "unassigned"):
            session.add(CoachApproval(user_id=ids[name], approved_at=int(time())))
        tokens = {name: issue_session(session, user_id) for name, user_id in ids.items()}
        session.add(
            RiskRule(
                name="合成规则", risk_level="high", trigger_keywords='["麻木"]', action="create_ticket"
            )
        )
        session.add(FAQ(question=RISK_QUERY, answer="A fixture FAQ should be bypassed."))
        session.commit()
        assign_coach(session, coach_id=ids["coach"], learner_id=ids["learner"], operator="qa")

    app = FastAPI()
    app.include_router(ask.router, prefix="/api/ask")
    app.include_router(coach_replies.router, prefix="/api/coach/replies")
    app.include_router(admin_risk_tickets.router, prefix="/api/admin/risk-tickets")
    app.include_router(admin_coach_replies.router, prefix="/api/admin/coach-replies")
    app.include_router(admin_retrieval_logs.router, prefix="/api/admin/retrieval-logs")
    app.include_router(admin_stats.router, prefix="/api/admin/stats")
    app.include_router(admin_users.router, prefix="/api/admin/users")

    def get_test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    with TestClient(app) as client:
        yield TicketTest(client, ids, tokens, engine)
    engine.dispose()


@pytest.mark.parametrize(
    ("question", "method", "next_step"),
    [
        ("我这是不是骨折？", "medical_boundary", "医生"),
        ("我的 MRI 报告显示什么，帮我解读", "medical_boundary", "医生"),
        ("我能吃布洛芬吗？", "medical_boundary", "医生"),
        ("我做完手术了，帮我写训练计划", "medical_boundary", "医生"),
        ("医生还没允许我负重，可以跑步吗？", "medical_boundary", "医生"),
        ("医生说我暂时不能负重，怎么样练？", "medical_boundary", "医生"),
        ("我可以跑步吗？", "coach_review", "主动联系教练"),
        ("请写一份训练计划", "coach_review", "主动联系教练"),
        ("我今天练什么？", "coach_review", "主动联系教练"),
        ("我这两天基本不疼，可以开始打球吗？", "coach_review", "主动联系教练"),
        ("这张训练卡我今天可以多加两组吗？", "coach_review", "主动联系教练"),
        ("今天把两组改成三组行不行？", "coach_review", "主动联系教练"),
        ("查看今天的训练安排", "posted_schedule", "没有找到明确的今日训练安排"),
    ],
)
def test_ask_boundaries_stop_before_faq_retrieval_and_generation(api, monkeypatch, question, method, next_step):
    def unexpected(*args, **kwargs):
        pytest.fail("The boundary must be decided before FAQ, retrieval, or generation.")

    monkeypatch.setattr(ask, "match_faq", unexpected)
    monkeypatch.setattr(ask, "retrieve_for_learner", unexpected)
    monkeypatch.setattr(ask, "generate_rag_answer", unexpected)
    response = api.ask(question)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["final_answer_type"] == "fallback"
    assert result["retrieval_method"] == method
    assert next_step in result["answer"]
    assert all(phrase not in result["answer"] for phrase in ("已通知", "已转交", "已提交"))
    assert result["sources"] == []
    assert result["ticket_id"] is None
    assert api.history()[0]["retrieval_method"] == method


def test_reported_risk_precedes_medical_boundary(api):
    result = api.ask("脚踝麻木，我是不是骨折？").json()
    assert result["retrieval_method"] == "risk_rule"
    assert result["ticket_submission"] == "created"


def test_lookup_of_verified_schedule_does_not_return_training_permission(api, monkeypatch):
    monkeypatch.setattr(
        ask, "get_learner_context",
        lambda *_: {"today_plan_available": True, "today_plan_summary": "训练安排已发布，请查看课程页。"},
    )
    query = "今天的训练安排是什么？"
    result = api.ask(query).json()
    assert result["retrieval_method"] == "posted_schedule"
    assert result["answer"] == "训练安排已发布，请查看课程页。"
    mixed = api.ask(query + "我可以跑步吗？").json()
    assert mixed["retrieval_method"] == "coach_review"


@pytest.mark.parametrize("score", [None, 0.42])
def test_training_and_sport_queries_require_evidence_even_if_template_exists(api, monkeypatch, score):
    def unexpected(*args, **kwargs):
        pytest.fail("The weak evidence path must not call generation.")

    items = [] if score is None else [
        ChunkRetrievalItem(1, 1, "一般训练", "sample.md", "md", "低匹配内容", "这条资料无直接关联。", score, "test"),
    ]
    monkeypatch.setattr(ask, "retrieve_for_learner", lambda *_: SearchResult(items, "lexical_chunk"))
    monkeypatch.setattr(ask, "generate_rag_answer", unexpected)
    for question in ("脚踝怎样做单脚训练？", "重返运动有哪些评估维度？"):
        result = api.ask(question).json()
        assert result["retrieval_method"] == "insufficient_evidence"
        assert result["sources"] == []
        assert result["matched_chunk_ids"] == []
        assert result["ticket_id"] is None


@pytest.mark.parametrize("query", ["运动营养为什么要考虑补水？", "重返运动时需要了解哪些脚踝评估维度？"])
def test_answer_with_evidence_uses_only_selected_knowledge(api, monkeypatch, query):
    source_text = "这里是与问题匹配的课程资料。"
    item = ChunkRetrievalItem(7, 3, "已入库资料", "sample.md", "md", "课程说明", source_text, .9, "test")
    monkeypatch.setattr(ask, "retrieve_for_learner", lambda *_: SearchResult([item], "lexical_chunk"))
    result = api.ask(query).json()
    assert result["final_answer_type"] == "rag_answer"
    assert result["answer"] == source_text
    assert result["matched_chunk_ids"] == [7]
    assert result["sources"][0]["title"] == "已入库资料"


def test_risk_precedes_faq_and_other_routes_without_treating_education_as_a_report(api):
    # The query matches a fixture FAQ and a nutrition intent, but it also reports current risk.
    response = api.ask()
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["final_answer_type"] == "risk_warning"
    assert result["ticket_submission"] == "created"
    assert result["ticket_status"] == "open"
    with Session(api.engine) as session:
        assert session.get(RetrievalLog, result["log_id"]).ticket_id == result["ticket_id"]

    for query in ("什么是脚踝麻木？", "假设走路变差，脚踝麻木怎么办？", "我现在没有麻木，想问日常训练。"):
        result = api.ask(query, conversation_id=18).json()
        assert result["final_answer_type"] != "risk_warning", query
        assert result["ticket_id"] is None

    mixed = api.ask("我现在脚踝麻木。科普一下饮食。", conversation_id=19).json()
    assert mixed["ticket_submission"] == "created"
    assert api.ask("我现在有点肿，但没有麻木。", conversation_id=20).json()["ticket_id"] is None


def test_owner_sees_committed_coach_reply_and_accurate_history_even_after_close(api):
    ticket_id = api.ask().json()["ticket_id"]
    path = f"coach/replies/tickets/{ticket_id}"
    decision_path = f"admin/risk-tickets/{ticket_id}/decision"
    assert api.client.get(f"/api/{path}").status_code == 401
    assert api.request("other", "GET", path).status_code == 404
    assert api.request("other", "GET", "coach/replies/tickets").json() == []
    assert api.request("coach", "GET", path).status_code == 403
    assert api.request("learner", "POST", decision_path, json={"action": "close"}).status_code == 403
    assert api.request("unassigned", "POST", decision_path, json={"action": "close"}).status_code == 403

    owner = api.request("learner", "GET", path).json()
    assert owner["status"] == "open"
    assert owner["description"] == RISK_QUERY
    assert "assigned_to" not in owner
    assert owner["replies"] == []
    reply = {"action": "reply", "content": "QA 教练回复"}
    assert api.request("coach", "POST", decision_path, json=reply).json()["status"] == "replied"
    assert len(api.request("coach", "POST", decision_path, json=reply).json()["replies"]) == 1
    assert api.history()[0]["ticket_status"] == "replied"

    result = api.request("coach", "POST", decision_path, json={"action": "close"}).json()
    assert result["status"] == "closed"
    owner = api.request("learner", "GET", path).json()
    assert owner["replies"][0]["content"] == reply["content"]
    assert owner["replies"][0]["coach_name"] == "coach"
    assert owner["status"] == "closed"
    assert api.history()[0]["ticket_status"] == "closed"
    assert api.request("coach", "POST", decision_path, json=reply).status_code == 409


def test_ticket_creation_failure_rolls_back_ticket_and_persists_truthful_history(api, monkeypatch):
    real_create = ask._create_risk_ticket

    def fail_after_insert(*args, **kwargs):
        real_create(*args, **kwargs)
        raise RuntimeError("simulated persistence failure")

    monkeypatch.setattr(ask, "_create_risk_ticket", fail_after_insert)
    result = api.ask().json()
    assert result["ticket_status"] is None
    assert result["ticket_id"] is None
    assert result["ticket_submission"] == "failed"
    assert api.history()[0]["ticket_submission"] == "failed"
    with Session(api.engine) as session:
        assert session.exec(select(RiskTicket)).first() is None
        assert session.exec(select(RetrievalLog)).one().ticket_id is None


def test_legacy_ticket_history_and_legacy_reply_entry_stay_consistent(api):
    case = api.ask().json()
    with Session(api.engine) as session:
        log = session.get(RetrievalLog, case["log_id"])
        ticket = session.get(RiskTicket, case["ticket_id"])
        log.ticket_id = None
        ticket.status = "processing"
        session.add_all([log, ticket])
        session.commit()
    assert api.history()[0]["ticket_id"] == case["ticket_id"]
    assert api.history()[0]["ticket_status"] == "processing"

    result = api.request(
        "coach", "POST", "admin/coach-replies/", json={
            "user_id": api.ids["learner"],
            "related_type": "risk_ticket",
            "related_id": case["ticket_id"],
            "content": "QA legacy reply",
            "coach_name": "Untrusted body name",
        }
    )
    assert result.status_code == 200, result.text
    assert result.json()["coach_name"] == "coach"
    legacy_update = api.request("coach", "PUT", f"admin/risk-tickets/{case['ticket_id']}", json={"status": "processing"})
    assert legacy_update.status_code == 200, legacy_update.text
    assert legacy_update.json()["status"] == "replied"
    assert api.history()[0]["ticket_status"] == "replied"
    with Session(api.engine) as session:
        assert session.exec(select(CoachReply)).one().content == "QA legacy reply"


def test_concurrent_close_and_reply_leave_a_consistent_ticket(api):
    ticket_id = api.ask().json()["ticket_id"]
    path = f"admin/risk-tickets/{ticket_id}/decision"
    start = Barrier(2)

    def decide(body):
        start.wait(timeout=5)
        return api.request("coach", "POST", path, json=body)

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending_reply = pool.submit(decide, {"action": "reply", "content": "QA 并发回复"})
        pending_close = pool.submit(decide, {"action": "close"})
        reply = pending_reply.result(timeout=10)
        close = pending_close.result(timeout=10)

    assert reply.status_code in {200, 409}
    assert close.status_code == 200
    ticket = api.request("learner", "GET", f"coach/replies/tickets/{ticket_id}").json()
    assert ticket["status"] == "closed"
    assert len(ticket["replies"]) == int(reply.status_code == 200)


def test_only_current_third_camp_coach_can_read_or_handle_work_orders(api):
    first_case = api.ask().json()
    case_id = first_case["ticket_id"]
    case_path = f"admin/risk-tickets/{case_id}"
    assert api.request("coach", "GET", case_path).status_code == 200
    with Session(api.engine) as session:
        learner = session.get(User, api.ids["learner"])
        earlier_coach = session.get(User, api.ids["coach"])
        current_coach = session.get(User, api.ids["unassigned"])
        assign_coach(session, coach_id=current_coach.id, learner_id=learner.id, operator="qa")
        assign_coach(session, coach_id=earlier_coach.id, learner_id=api.ids["other"], operator="qa")
        submit_screening(session, learner, ScreeningUpdate(training_clearance=True))
        approved = DecisionCreate(decision="grant", reason="QA verified")
        decide_camp(session, earlier_coach, learner.id, Camp.FOUNDATION, approved)
        apply_for_camp(session, learner, Camp.RETURN_TO_SPORT)
        decide_camp(session, current_coach, learner.id, Camp.RETURN_TO_SPORT, approved)

    other_case = api.request("other", "POST", "ask", json={"query": RISK_QUERY}).json()
    other_path = f"admin/risk-tickets/{other_case['ticket_id']}"
    assert [row["id"] for row in api.request("coach", "GET", "admin/risk-tickets/").json()] == [other_case["ticket_id"]]
    assert api.request("coach", "GET", other_path).status_code == 200
    assert api.request(
        "coach", "POST", f"{other_path}/decision", json={"action": "reply", "content": "QA 其他学员回复"}
    ).status_code == 200
    assert [row["id"] for row in api.request("unassigned", "GET", "admin/risk-tickets/").json()] == [case_id]
    assert api.request("coach", "GET", case_path).status_code == 403
    assert api.request("coach", "PUT", case_path, json={"status": "processing"}).status_code == 403
    assert api.request("coach", "POST", f"{case_path}/decision", json={"action": "close"}).status_code == 403
    assert api.request(
        "coach", "POST", "admin/risk-tickets/", json={"user_id": api.ids["learner"], "title": "QA manual"}
    ).status_code == 403
    assert api.request("coach", "GET", f"admin/retrieval-logs/{first_case['log_id']}").status_code == 403
    log_list = api.request("coach", "GET", "admin/retrieval-logs/").json()
    assert [row["id"] for row in log_list] == [other_case["log_id"]]
    assert api.request("coach", "GET", "admin/stats/overview").json()["risk_tickets"]["total"] == 1

    sent = api.request(
        "unassigned", "POST", f"{case_path}/decision", json={"action": "reply", "content": "QA 服务负责教练"}
    )
    assert sent.status_code == 200, sent.text
    reply_id = sent.json()["replies"][0]["id"]
    assert api.request("coach", "GET", f"admin/coach-replies/{reply_id}").status_code == 403
    replies = api.request("coach", "GET", "admin/coach-replies/").json()
    assert [row["content"] for row in replies] == ["QA 其他学员回复"]
    assert api.request(
        "coach", "POST", "admin/coach-replies/", json={
            "user_id": api.ids["learner"], "related_type": "risk_ticket", "related_id": case_id,
            "content": "QA old scope attempt",
        }
    ).status_code == 403
    context_path = f"admin/users/{api.ids['learner']}/context-summary"
    earlier_context = api.request("coach", "GET", context_path)
    assert earlier_context.status_code == 200
    assert earlier_context.json()["latest_coach_reply"] is None
    assert "QA 服务负责教练" not in earlier_context.text
    assert api.request("learner", "GET", f"coach/replies/tickets/{case_id}").json()["status"] == "replied"

    with Session(api.engine) as session:
        revoke_coach_assignment(session, coach_id=api.ids["unassigned"], learner_id=api.ids["learner"])
    assert api.request("coach", "GET", case_path).status_code == 403
    assert api.request("unassigned", "GET", case_path).status_code == 403


def test_coach_review_request_requires_opt_in_and_retries_safely(api):
    path = "coach/replies/review-requests"
    question = "我可以跑步吗？"
    answer = api.ask(question).json()
    assert answer["retrieval_method"] == "coach_review"
    assert answer["ticket_id"] is None
    assert api.request("learner", "GET", "coach/replies/tickets").json() == []

    body = {"log_id": answer["log_id"]}
    assert api.client.post(f"/api/{path}", json=body).status_code == 401
    assert api.request("other", "POST", path, json=body).status_code == 404
    assert api.request("coach", "POST", path, json=body).status_code == 403
    medical = api.ask("我这是不是骨折？", conversation_id=19).json()
    assert api.request("learner", "POST", path, json={"log_id": medical["log_id"]}).status_code == 409
    assert api.request("learner", "POST", path, json={**body, "title": "Forged"}).status_code == 422
    with Session(api.engine) as session:
        evaluation = RetrievalLog(user_id=api.ids["learner"], conversation_id=-1, retrieval_method="coach_review")
        session.add(evaluation)
        session.commit()
        evaluation_id = evaluation.id
    assert api.request("learner", "POST", path, json={"log_id": evaluation_id}).status_code == 404

    start = Barrier(2)

    def submit():
        start.wait(timeout=5)
        response = api.request("learner", "POST", path, json=body)
        assert response.status_code == 200, response.text
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(pool.map(lambda _: submit(), range(2)))
    assert sorted(receipt["created"] for receipt in receipts) == [False, True]
    ticket_id = receipts[0]["ticket_id"]
    assert {receipt["ticket_id"] for receipt in receipts} == {ticket_id}
    assert {receipt["status"] for receipt in receipts} == {"open"}
    ticket_path = f"coach/replies/tickets/{ticket_id}"
    learner_ticket = api.request("learner", "GET", ticket_path).json()
    assert learner_ticket["title"] == "训练调整复核"
    assert learner_ticket["description"] == question
    assert api.request("learner", "GET", "coach/replies/tickets").json()[0]["title"] == "训练调整复核"
    assert api.request("unassigned", "GET", "admin/risk-tickets/").json() == []
    coach_ticket = api.request("coach", "GET", "admin/risk-tickets/").json()[0]
    assert (coach_ticket["id"], coach_ticket["title"], coach_ticket["risk_level"]) == (
        ticket_id, "训练调整复核", "low",
    )
    update = api.request(
        "coach", "PUT", f"admin/risk-tickets/{ticket_id}", json={"description": "QA internal work order text"}
    )
    assert update.status_code == 200, update.text
    assert api.request("learner", "GET", ticket_path).json()["description"] == question
    reply = api.request(
        "coach", "POST", f"admin/risk-tickets/{ticket_id}/decision", json={"action": "reply", "content": "QA已复核"}
    )
    assert reply.status_code == 200, reply.text
    history = api.history()[0]
    assert (history["ticket_id"], history["ticket_status"]) == (ticket_id, "replied")
    assert api.request("learner", "POST", path, json=body).json() == {
        "ticket_id": ticket_id, "status": "replied", "created": False,
    }
    with Session(api.engine) as session:
        assert session.exec(select(RiskTicket)).one().id == ticket_id
        assert session.get(RetrievalLog, body["log_id"]).ticket_id == ticket_id


def test_coach_review_only_shares_current_task_learner_can_access(api):
    path = "coach/replies/review-requests"
    question = "我可以跑步吗？"
    log_id = api.ask(question).json()["log_id"]
    with Session(api.engine) as session:
        tasks = [
            DeliveryTask(
                learner_id=api.ids[account], coach_id=api.ids["coach"],
                camp=Camp.FOUNDATION, title=f"QA-{account}-task", instructions="不随复核共享的任务内容",
            )
            for account in ("learner", "other")
        ]
        session.add_all(tasks)
        session.flush()
        own_task_id, other_task_id = (task.id for task in tasks)
        session.commit()

    own = {"log_id": log_id, "training_task_id": own_task_id}
    assert api.request("learner", "POST", path, json={**own, "training_task_id": other_task_id}).status_code == 404
    assert api.request("learner", "POST", path, json=own).status_code == 409
    assert api.request("learner", "GET", "coach/replies/tickets").json() == []
    with Session(api.engine) as session:
        submit_screening(session, session.get(User, api.ids["learner"]), ScreeningUpdate(training_clearance=True))

    created = api.request("learner", "POST", path, json=own)
    assert created.status_code == 200, created.text
    ticket_id = created.json()["ticket_id"]
    ticket = api.request("coach", "GET", f"admin/risk-tickets/{ticket_id}").json()
    assert ticket["description"] == (
        f"学员提交的问题：{question}\n学员当前选择的训练任务（#{own_task_id}）：QA-learner-task"
    )
