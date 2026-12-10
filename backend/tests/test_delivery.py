from datetime import datetime, timedelta, timezone
from time import time
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.core.database import get_session
from backend.app.models.auth_session import CoachApproval
from backend.app.models.delivery import DeliveryLesson
from backend.app.models.user import User
from backend.app.routers import camps, delivery
from backend.app.services.auth_sessions import issue_session
from backend.app.services.camp_access import assign_coach, revoke_coach_assignment
from backend.scripts.seed_delivery_demo import seed_delivery_demo


@pytest.fixture
def delivery_api(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'training.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        accounts = {
            name: User(nickname=name, role=role)
            for name, role in {
                "learner": "student", "other": "student",
                "coach": "coach", "peer": "coach", "unassigned": "coach",
            }.items()
        }
        session.add_all(accounts.values())
        session.flush()
        ids = {name: row.id for name, row in accounts.items()}
        session.add_all([
            CoachApproval(user_id=ids[name], approved_at=int(time()))
            for name in ("coach", "peer", "unassigned")
        ])
        tokens = {name: issue_session(session, user_id) for name, user_id in ids.items()}
        session.commit()
        assign_coach(session, coach_id=ids["coach"], learner_id=ids["learner"])
        assign_coach(session, coach_id=ids["peer"], learner_id=ids["learner"])
        seed_delivery_demo(session)
        lesson_ids = {row.code: row.id for row in session.exec(select(DeliveryLesson))}

    app = FastAPI()
    app.include_router(camps.router, prefix="/camps")
    app.include_router(delivery.router, prefix="/delivery")

    def get_test_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_db
    with TestClient(app) as client:
        def request(actor, method, path, data=None):
            return client.request(
                method, path, headers={"Authorization": f"Bearer {tokens[actor]}"},
                **({"json": data} if data is not None else {}),
            )

        yield request, ids, lesson_ids, engine
    engine.dispose()


def view(response):
    assert response.status_code == 200, response.text
    return response.json()


def clear_foundation(request, learner_id, *, passed=True):
    view(request("learner", "PUT", "/camps/me/screening", {"training_clearance": True}))
    if passed:
        camp_decision(request, learner_id, "foundation", "grant")


def camp_decision(request, learner_id, camp, decision):
    return view(request(
        "coach", "POST", f"/camps/learners/{learner_id}/{camp}/decisions",
        {"decision": decision, "reason": "Synthetic review"},
    ))


def test_catalog_grants_shared_courses_without_enrolling_second_camp(delivery_api):
    request, ids, lessons, _ = delivery_api
    endpoint = f"/delivery/learners/{ids['learner']}"
    assert view(request("learner", "GET", "/delivery/me"))["lessons"] == []
    assert request("unassigned", "GET", endpoint).status_code == 403
    assert request("learner", "GET", endpoint).status_code == 403
    clear_foundation(request, ids["learner"], passed=False)
    foundation = view(request("learner", "GET", "/delivery/me"))["lessons"]
    assert [item["camp"] for item in foundation] == ["foundation"]
    lesson = lessons["demo-rebuild-training-record"]
    completion = f"/delivery/me/lessons/{lesson}/completion"
    assert request("learner", "PUT", completion).status_code == 404
    camp_decision(request, ids["learner"], "foundation", "grant")
    view(request("learner", "POST", "/camps/me/return_to_sport/applications"))
    camp_status = camp_decision(request, ids["learner"], "return_to_sport", "grant")
    states = {row["camp"]: row["state"] for row in camp_status["camps"]}
    assert states == {
        "foundation": "passed", "rebuild": "available", "return_to_sport": "active",
    }
    available = view(request("learner", "GET", "/delivery/me"))["lessons"]
    assert {item["camp"] for item in available} == {"foundation", "rebuild"}
    completed = view(request("learner", "PUT", completion))
    assert next(row for row in completed["lessons"] if row["id"] == lesson)["completed_at"]
    assert view(request("learner", "PUT", completion)) == completed
    assert view(request("coach", "GET", endpoint))["can_assign_personal_task"]
    assert not view(request("peer", "GET", endpoint))["can_assign_personal_task"]
    assert {item["camp"] for item in view(request("peer", "GET", endpoint))["lessons"]} == {"foundation"}


def test_private_coach_scope_and_revocation_preserve_learner_history(delivery_api):
    request, ids, lessons, engine = delivery_api
    endpoint = f"/delivery/learners/{ids['learner']}"
    clear_foundation(request, ids["learner"])
    view(request("learner", "POST", "/camps/me/return_to_sport/applications"))
    camp_decision(request, ids["learner"], "return_to_sport", "grant")
    body = {"lesson_id": None, "title": "Synthetic 1:1", "instructions": "Synthetic assignment"}
    assert request("peer", "POST", endpoint + "/tasks", body).status_code == 403
    personalized = view(request("coach", "POST", endpoint + "/tasks", body))["tasks"][0]
    assert personalized["camp"] == "return_to_sport" and personalized["lesson_id"] is None
    body["lesson_id"] = lessons["demo-rebuild-module-3-calf-observation"]
    body["request_id"] = str(uuid4())
    created = view(request("coach", "POST", endpoint + "/tasks", body))
    assert created["tasks"][0]["allows_limited_calf"]
    assert created["tasks"][0]["camp"] == "return_to_sport"
    assert view(request("coach", "POST", endpoint + "/tasks", body)) == created
    assert request("coach", "POST", endpoint + "/tasks", {**body, "title": "other"}).status_code == 409
    assert view(request("peer", "GET", endpoint))["tasks"] == []

    task_id = personalized["id"]
    feedback = {"occurred_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(), "notes": "Demo"}
    assert request("other", "PUT", f"/delivery/me/tasks/{task_id}/feedback/T0", feedback).status_code == 404
    view(request("learner", "PUT", f"/delivery/me/tasks/{task_id}/feedback/T0", feedback))
    with Session(engine) as session:
        revoke_coach_assignment(session, coach_id=ids["coach"], learner_id=ids["learner"])
    assert request("coach", "GET", endpoint).status_code == 403
    assert request("learner", "PUT", f"/delivery/me/tasks/{task_id}/feedback/T1", feedback).status_code == 409
    history = view(request("learner", "GET", "/delivery/me"))["tasks"][-1]
    assert not history["can_submit"]
    assert history["feedback"][0]["notes"] == "Demo"


def test_open_third_camp_limits_all_new_coach_service_when_second_is_also_open(delivery_api):
    request, ids, lessons, engine = delivery_api
    learner_id = ids["learner"]
    endpoint = f"/delivery/learners/{learner_id}"
    clear_foundation(request, learner_id)
    view(request("peer", "POST", f"/camps/learners/{learner_id}/rebuild/decisions", {
        "decision": "grant", "reason": "Synthetic second-camp authorization",
    }))
    assignment = {
        "lesson_id": lessons["demo-rebuild-training-record"],
        "title": "Existing shared record",
        "instructions": "Synthetic task",
    }
    original = view(request("peer", "POST", endpoint + "/tasks", assignment))["tasks"][0]
    assert original["camp"] == "rebuild"
    report_route = f"{endpoint}/tasks/{original['id']}/reports"
    rationale = {"decision": "HOLD", "summary": "Synthetic review"}
    view(request("peer", "POST", report_route, rationale))

    view(request("learner", "POST", "/camps/me/return_to_sport/applications"))
    camps = camp_decision(request, learner_id, "return_to_sport", "grant")["camps"]
    assert {row["camp"]: row["state"] for row in camps} == {
        "foundation": "passed", "rebuild": "active", "return_to_sport": "active",
    }

    peer_view = view(request("peer", "GET", endpoint))
    assert not peer_view["can_assign_task"]
    assert peer_view["tasks"][0]["reports"][0]["decision"] == "HOLD"
    assert not peer_view["tasks"][0]["can_review"]
    assert request("peer", "POST", endpoint + "/tasks", assignment).status_code == 403
    foundation = {**assignment, "lesson_id": lessons["demo-foundation-orientation"]}
    assert request("peer", "POST", endpoint + "/tasks", foundation).status_code == 403
    assert request("peer", "POST", report_route, rationale).status_code == 403

    new = view(request("coach", "POST", endpoint + "/tasks", assignment))
    assert new["can_assign_task"] and new["can_assign_personal_task"]
    assert new["tasks"][0]["camp"] == "return_to_sport"
    assert new["tasks"][0]["lesson_id"] == assignment["lesson_id"]
    view(request("coach", "POST", report_route, rationale))
    assert [row["id"] for row in view(request("peer", "GET", endpoint))["tasks"]] == [
        original["id"]
    ]
    assert len(view(request("learner", "GET", "/delivery/me"))["tasks"]) == 2

    with Session(engine) as session:
        revoke_coach_assignment(session, coach_id=ids["coach"], learner_id=learner_id)
    assert request("peer", "POST", endpoint + "/tasks", assignment).status_code == 403
    assert request("peer", "POST", report_route, rationale).status_code == 403


def test_feedback_completion_and_report_versions_retain_evidence(delivery_api):
    request, ids, lessons, _ = delivery_api
    endpoint = f"/delivery/learners/{ids['learner']}"
    clear_foundation(request, ids["learner"], passed=False)
    body = {
        "lesson_id": lessons["demo-foundation-orientation"],
        "title": "Demo task", "instructions": "Record neutral synthetic data.",
    }
    task = view(request("coach", "POST", endpoint + "/tasks", body))["tasks"][0]
    assert not task["allows_limited_calf"]
    task_id = task["id"]
    feedback_path = f"/delivery/me/tasks/{task_id}/feedback"
    report_path = f"{endpoint}/tasks/{task_id}/reports"
    complete = {"decision": "completed", "summary": "Synthetic task reviewed"}
    t0 = datetime(2025, 2, 10, 18, tzinfo=timezone(timedelta(hours=8)))
    for index, phase in enumerate(("T0", "T1", "T2")):
        view(request("learner", "PUT", f"{feedback_path}/{phase}", {
            "occurred_at": (t0 + timedelta(hours=index)).isoformat(), "notes": phase,
        }))
    assert request("coach", "POST", report_path, complete).status_code == 409
    assert request("learner", "PUT", feedback_path + "/T3", {
        "occurred_at": (t0 + timedelta(hours=3)).isoformat(), "notes": "Same-day T3",
    }).status_code == 422
    follow_up = view(request("coach", "POST", report_path, {
        "decision": "needs_follow_up", "summary": "T3 missing",
    }))
    assert follow_up["tasks"][0]["reports"][0]["is_current"]
    feedback = {"occurred_at": (t0 + timedelta(hours=19)).isoformat(), "notes": "T3 original"}
    result = view(request("learner", "PUT", feedback_path + "/T3", feedback))
    submitted = result["tasks"][0]["feedback"][-1]
    assert submitted["phase"] == "T3"
    assert datetime.fromisoformat(submitted["submitted_at"]) > datetime.fromisoformat(submitted["occurred_at"])
    assert not result["tasks"][0]["reports"][0]["is_current"]
    reviewed = view(request("coach", "POST", report_path, complete))
    assert reviewed["tasks"][0]["reports"][0]["version"] == 2
    assert view(request("coach", "POST", report_path, complete)) == reviewed

    view(request("learner", "PUT", feedback_path + "/T3", {**feedback, "notes": "T3 amended"}))
    current = view(request("learner", "GET", "/delivery/me"))["tasks"][0]
    assert current["feedback"][-1]["revision"] == 2
    assert not current["reports"][0]["is_current"]
    assert current["reports"][0]["feedback"][-1]["notes"] == "T3 original"
    assert view(request("coach", "POST", report_path, complete))["tasks"][0]["reports"][0]["version"] == 3
    view(request("learner", "PUT", "/camps/me/screening", {"training_clearance": False}))
    assert request("coach", "POST", report_path, complete).status_code == 409
    saved = view(request("learner", "GET", "/delivery/me"))["tasks"][0]
    assert not saved["can_submit"] and len(saved["reports"]) == 3


def test_stage_decisions_protect_incomplete_tasks_without_advancing_camp(delivery_api):
    request, ids, lessons, _ = delivery_api
    endpoint = f"/delivery/learners/{ids['learner']}"
    clear_foundation(request, ids["learner"], passed=False)
    task_id = view(request("coach", "POST", endpoint + "/tasks", {
        "lesson_id": lessons["demo-foundation-orientation"],
        "title": "Demo task", "instructions": "Record neutral synthetic data.",
    }))["tasks"][0]["id"]
    report_path = f"{endpoint}/tasks/{task_id}/reports"
    rationale = {"summary": "Synthetic coach decision based on the recorded evidence."}
    assert request("unassigned", "POST", report_path, {**rationale, "decision": "STOP"}).status_code == 403
    for decision in ("PASS", "REGRESS"):
        assert request("coach", "POST", report_path, {**rationale, "decision": decision}).status_code == 409

    t0 = datetime(2025, 2, 10, 18, tzinfo=timezone(timedelta(hours=8)))
    feedback_path = f"/delivery/me/tasks/{task_id}/feedback"
    view(request("learner", "PUT", feedback_path + "/T0", {"occurred_at": t0.isoformat(), "notes": "T0"}))
    for decision in ("HOLD", "STOP"):
        report = view(request("coach", "POST", report_path, {
            **rationale, "decision": decision,
        }))["tasks"][0]["reports"][0]
        assert report["decision"] == decision
        assert [item["phase"] for item in report["feedback"]] == ["T0"]

    for phase, delay in (("T1", 1), ("T2", 2), ("T3", 19)):
        view(request("learner", "PUT", f"{feedback_path}/{phase}", {
            "occurred_at": (t0 + timedelta(hours=delay)).isoformat(), "notes": phase,
        }))
    for decision in ("PASS", "REGRESS"):
        report = view(request("coach", "POST", report_path, {
            **rationale, "decision": decision,
        }))["tasks"][0]["reports"][0]
        assert report["decision"] == decision
        assert [item["phase"] for item in report["feedback"]] == ["T0", "T1", "T2", "T3"]

    states = view(request("learner", "GET", "/camps/me"))["camps"]
    assert {item["camp"]: item["state"] for item in states} == {
        "foundation": "available", "rebuild": "locked", "return_to_sport": "locked",
    }
