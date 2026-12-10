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
from backend.app.models.camps import CoachAssignmentChange
from backend.app.models.user import User
from backend.app.routers import admin_stats, admin_users, assessments, training_logs
from backend.app.routers.camps import router
from backend.app.services.auth_sessions import issue_session
from backend.app.services.camp_access import assign_coach, revoke_coach_assignment


@dataclass
class CampTest:
    client: TestClient
    ids: dict[str, int]
    tokens: dict[str, str]
    engine: Engine

    def request(self, role: str, method: str, path: str, data=None):
        kwargs = {"json": data} if data is not None else {}
        return self.client.request(
            method,
            "/api/camps" + path,
            headers={"Authorization": f"Bearer {self.tokens[role]}"},
            **kwargs,
        )

    def decide(self, learner: str, camp: str, decision: str = "grant", **extra):
        return self.request(
            "coach",
            "POST",
            f"/learners/{self.ids[learner]}/{camp}/decisions",
            {"decision": decision, "reason": "Verified against agreed evidence", **extra},
        )


@pytest.fixture
def api(tmp_path) -> Generator[CampTest, None, None]:
    engine = create_engine(f"sqlite:///{tmp_path / 'camps.db'}")
    SQLModel.metadata.create_all(engine)
    accounts = {"learner": "student", "other": "user", "coach": "coach", "outsider": "coach"}
    with Session(engine) as session:
        users = {name: User(nickname=name, role=role) for name, role in accounts.items()}
        session.add_all(users.values())
        session.flush()
        ids: dict[str, int] = {}
        for name, user in users.items():
            assert user.id is not None
            ids[name] = user.id
        for name in ("coach", "outsider"):
            session.add(CoachApproval(user_id=ids[name], approved_at=int(time())))
        tokens = {name: issue_session(session, user_id) for name, user_id in ids.items()}
        session.commit()
        assign_coach(session, coach_id=ids["coach"], learner_id=ids["learner"], operator="qa")

    app = FastAPI()
    app.include_router(router, prefix="/api/camps")
    app.include_router(training_logs.router, prefix="/api/training-logs")
    app.include_router(assessments.router, prefix="/api/assessments")
    app.include_router(admin_stats.router, prefix="/api/admin/stats")
    app.include_router(admin_users.router, prefix="/api/admin/users")

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    with TestClient(app) as client:
        yield CampTest(client, ids, tokens, engine)
    engine.dispose()


def states(response):
    assert response.status_code == 200, response.text
    return {row["camp"]: row["state"] for row in response.json()["camps"]}


def test_camps_are_scoped_to_authenticated_account_and_active_coach_assignment(api):
    target = f"/learners/{api.ids['learner']}"
    assert api.client.get("/api/camps/me").status_code == 401
    assert api.request("coach", "GET", "/me").status_code == 403
    assert api.request("learner", "GET", target).status_code == 403
    assert api.request("outsider", "GET", target).status_code == 403
    assert api.request("coach", "GET", f"/learners/{api.ids['other']}").status_code == 403

    with Session(api.engine) as session:
        assign_coach(session, coach_id=api.ids["coach"], learner_id=api.ids["learner"])
        revoke_coach_assignment(session, coach_id=api.ids["coach"], learner_id=api.ids["learner"])
        revoke_coach_assignment(session, coach_id=api.ids["coach"], learner_id=api.ids["learner"])
        events = session.exec(select(CoachAssignmentChange).order_by(CoachAssignmentChange.id)).all()
        assert [event.action for event in events] == ["assign", "revoke"]

    assert api.request("coach", "GET", target).status_code == 403
    assert api.decide("learner", "foundation", attest_screening=True).status_code == 403
    assert api.request("learner", "GET", "/me").status_code == 200


def test_foundation_screening_and_direct_return_to_sport(api):
    initial = api.request("learner", "GET", "/me")
    assert states(initial) == {
        "foundation": "available", "rebuild": "locked", "return_to_sport": "locked"
    }
    assert initial.json()["dossier"] is None
    assert api.request("learner", "POST", "/me/return_to_sport/applications").status_code == 409
    assert api.request("learner", "POST", "/me/rebuild/applications").status_code == 409
    assert api.decide("learner", "rebuild").status_code == 409
    assert api.decide("learner", "foundation").status_code == 409

    reported = api.request(
        "learner", "PUT", "/me/screening", {"training_clearance": True, "goal": "球场耐力"}
    )
    assert reported.status_code == 200
    assert reported.json()["dossier"]["goal"] == "球场耐力"
    assert states(api.decide("learner", "foundation"))["foundation"] == "passed"
    assert api.decide("learner", "return_to_sport").status_code == 409

    request = api.request("learner", "POST", "/me/return_to_sport/applications")
    assert states(request)["return_to_sport"] == "requested"
    assert api.request("learner", "POST", "/me/return_to_sport/applications").json() == request.json()
    reviewed = api.decide("learner", "return_to_sport")
    assert states(reviewed) == {
        "foundation": "passed", "rebuild": "available", "return_to_sport": "active"
    }
    assert reviewed.json()["history"][-1]["actor_id"] == api.ids["coach"]
    assert api.decide("learner", "return_to_sport").json() == reviewed.json()
    assert api.request("other", "GET", "/me").json()["dossier"] is None


def test_advance_grants_are_independent_and_clearance_withdrawal_closes_them(api):
    assert states(api.decide("learner", "foundation", attest_screening=True))["foundation"] == "passed"
    assert states(api.decide("learner", "rebuild"))["rebuild"] == "active"
    assert api.request("learner", "POST", "/me/return_to_sport/applications").status_code == 200
    assert states(api.decide("learner", "return_to_sport"))["return_to_sport"] == "active"
    result = api.decide("learner", "rebuild", "revoke")
    assert states(result)["return_to_sport"] == "active"
    assert states(result)["rebuild"] == "revoked"

    withdrawn = api.request("learner", "PUT", "/me/screening", {"training_clearance": False})
    assert states(withdrawn) == {
        "foundation": "revoked", "rebuild": "locked", "return_to_sport": "locked"
    }
    assert api.decide("learner", "foundation", attest_screening=True).status_code == 409
    assert api.request("learner", "PUT", "/me/screening", {"training_clearance": True}).status_code == 200
    revised = api.decide("learner", "foundation")
    assert states(revised) == {
        "foundation": "passed", "rebuild": "revoked", "return_to_sport": "revoked"
    }
    assert api.decide("learner", "return_to_sport").status_code == 409
    assert any(event["screening_attested"] for event in revised.json()["history"])


def test_concurrent_applications_only_record_one_request(api):
    assert api.decide("learner", "foundation", attest_screening=True).status_code == 200
    start = Barrier(2)

    def apply():
        start.wait(timeout=5)
        return api.request("learner", "POST", "/me/return_to_sport/applications")

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(apply) for _ in range(2)]
        responses = [future.result(timeout=10) for future in futures]

    for response in responses:
        assert states(response)["return_to_sport"] == "requested"
        assert [event["action"] for event in response.json()["history"]] == ["grant", "apply"]


def test_concurrent_foundation_revocation_cannot_leave_upgrade_open(api):
    assert api.decide("learner", "foundation", attest_screening=True).status_code == 200
    assert api.request("learner", "POST", "/me/return_to_sport/applications").status_code == 200
    start = Barrier(2)

    def decide(camp, action):
        start.wait(timeout=5)
        return api.decide("learner", camp, action)

    with ThreadPoolExecutor(max_workers=2) as pool:
        grant = pool.submit(decide, "return_to_sport", "grant")
        revoke = pool.submit(decide, "foundation", "revoke")
        assert grant.result(timeout=10).status_code in (200, 409)
        assert revoke.result(timeout=10).status_code == 200

    latest = api.request("learner", "GET", "/me")
    assert states(latest) == {"foundation": "revoked", "rebuild": "locked", "return_to_sport": "locked"}
    assert latest.json()["history"][-1]["action"] == "foundation_revoked"


def test_legacy_training_routes_and_coach_roster_obey_the_same_identity_boundary(api):
    learner = api.ids["learner"]
    other = api.ids["other"]
    log_path = "/api/training-logs/"
    learner_headers = {"Authorization": f"Bearer {api.tokens['learner']}"}
    coach_headers = {"Authorization": f"Bearer {api.tokens['coach']}"}
    outsider_headers = {"Authorization": f"Bearer {api.tokens['outsider']}"}

    assert api.client.get(log_path).status_code == 401
    log = api.client.post(log_path, headers=learner_headers, json={"user_id": learner, "title": "QA record"})
    assert log.status_code == 200
    assert api.client.post(log_path, headers=learner_headers, json={"user_id": other, "title": "QA record"}).status_code == 404
    assert api.client.get(log_path, headers=learner_headers, params={"user_id": other}).status_code == 404
    assert [row["id"] for row in api.client.get(log_path, headers=learner_headers).json()] == [log.json()["id"]]

    roster = api.client.get("/api/admin/users/", headers=coach_headers)
    assert roster.status_code == 200
    assert [row["id"] for row in roster.json()] == [learner]
    assert api.client.get("/api/admin/users/", headers=learner_headers).status_code == 403
    assert api.client.get("/api/admin/users/", headers=outsider_headers).json() == []
    assert api.client.get(f"/api/admin/users/{other}", headers=coach_headers).status_code in (403, 404)
    assert api.client.get("/api/assessments/", headers=coach_headers, params={"user_id": learner}).status_code == 200
    assert api.client.get("/api/admin/stats/overview", headers=outsider_headers).json()["training_logs"]["total"] == 0
    assert api.client.get("/api/admin/stats/overview", headers=coach_headers).json()["training_logs"]["total"] == 1
