"""Account and session behavior against an isolated in-process database."""

import unittest
from hashlib import sha256
from time import time
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.app.core.database import get_session
from backend.app.core.config import Settings
from backend.app.models.auth_session import AuthSession, CoachApproval
from backend.app.models.user import User
from backend.app.routers.users import router
from backend.app.services.auth_sessions import SESSION_COOKIE
from backend.app.services.passwords import hash_password


class TestAccountSessions(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        self.addCleanup(self.engine.dispose)

        def session_dependency():
            with Session(self.engine) as session:
                yield session

        app = FastAPI()
        app.dependency_overrides[get_session] = session_dependency
        app.include_router(router, prefix="/api/users")
        self.client = TestClient(app, base_url="https://app.example.test")
        self.addCleanup(self.client.close)

    def register(self, name="example", **extra):
        return self.client.post(
            "/api/users/register",
            json={"nickname": name, "password": "old-test-password", **extra},
        )

    def login(self, **extra):
        return self.client.post(
            "/api/users/login",
            json={"nickname": "example", "password": "old-test-password", **extra},
        )

    def test_cookie_is_httponly_and_uses_server_identity(self):
        self.assertEqual(self.client.get("/api/users/me").status_code, 401)
        response = self.register()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()["token"])
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=lax", response.headers["set-cookie"])
        first_id = response.json()["user"]["id"]

        other = self.register("second learner", session_transport="bearer")
        self.assertEqual(other.status_code, 200, other.text)
        other_id = other.json()["user"]["id"]
        response = self.client.get("/api/users/me", params={"user_id": other_id})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["id"], first_id)
        response = self.client.get("/api/users/status", params={"user_id": other_id})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user_id"], first_id)

    def test_cookie_mutation_checks_origin(self):
        self.assertEqual(self.register().status_code, 200)
        response = self.client.put(
            "/api/users/me",
            json={"nickname": "new name"},
            headers={"Origin": "https://outside.example.test"},
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.put(
            "/api/users/me",
            json={"nickname": "new name"},
            headers={"Origin": "https://app.example.test"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["nickname"], "new name")

    def test_production_cookie_is_secure(self):
        with patch(
            "backend.app.services.auth_sessions.get_settings",
            return_value=Settings(APP_ENV="production"),
        ):
            response = self.register()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("Secure", response.headers["set-cookie"])

    def test_bearer_token_stored_as_hash_and_expires(self):
        response = self.register(session_transport="bearer")
        self.assertEqual(response.status_code, 200, response.text)
        token = response.json()["token"]
        self.assertIsInstance(token, str)
        self.assertIsNone(response.headers.get("set-cookie"))
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.get("/api/users/me", headers=headers).status_code, 200)

        with Session(self.engine) as session:
            item = session.get(AuthSession, sha256(token.encode()).hexdigest())
            self.assertIsNotNone(item)
            self.assertIsNone(session.get(AuthSession, token))
            assert item is not None
            item.expires_at = 0
            session.add(item)
            session.commit()
        self.assertEqual(self.client.get("/api/users/me", headers=headers).status_code, 401)

    def test_logout_revokes_cookie_and_is_idempotent(self):
        self.assertEqual(self.register().status_code, 200)
        token = self.client.cookies.get(SESSION_COOKIE)
        response = self.client.post("/api/users/logout")
        self.assertEqual(response.status_code, 204, response.text)
        self.assertIsNone(self.client.cookies.get(SESSION_COOKIE))
        self.assertEqual(
            self.client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}).status_code,
            401,
        )
        self.assertEqual(self.client.post("/api/users/logout").status_code, 204)

    def test_public_roles_and_profile_fields_remain_restricted(self):
        self.assertEqual(self.register(role="coach").status_code, 403)
        self.assertEqual(self.register().status_code, 200)
        self.assertEqual(self.login(expected_role="coach").status_code, 403)
        self.assertEqual(
            self.client.put("/api/users/me", json={"role": "coach"}).status_code,
            422,
        )
        self.assertEqual(
            self.client.put("/api/users/me", json={"current_stage": "return"}).status_code,
            422,
        )

    def test_legacy_coach_requires_approval_and_can_be_revoked(self):
        with Session(self.engine) as session:
            coach = User(
                nickname="example",
                role="coach",
                password=hash_password("old-test-password"),
            )
            session.add(coach)
            session.commit()
            session.refresh(coach)
            coach_id = coach.id
        assert coach_id is not None
        self.assertEqual(self.login(expected_role="coach").status_code, 403)

        with Session(self.engine) as session:
            session.add(CoachApproval(user_id=coach_id, approved_at=int(time())))
            session.commit()
        response = self.login(expected_role="coach")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.get("/api/users/me").status_code, 200)

        with Session(self.engine) as session:
            approval = session.get(CoachApproval, coach_id)
            assert approval is not None
            approval.revoked_at = int(time())
            session.add(approval)
            session.commit()
        self.assertEqual(self.client.get("/api/users/me").status_code, 403)

    def test_missing_auth_migration_fails_closed(self):
        AuthSession.__table__.drop(self.engine)
        response = self.register()
        self.assertEqual(response.status_code, 503, response.text)

    def test_verified_password_change_revokes_all_sessions(self):
        change = {
            "current_password": "old-test-password",
            "new_password": "new-test-password",
            "confirm_password": "new-test-password",
        }
        self.assertEqual(
            self.client.post("/api/users/reset-password", json=change).status_code, 401
        )
        self.assertEqual(self.register().status_code, 200)
        other = self.login(session_transport="bearer")
        self.assertEqual(other.status_code, 200, other.text)
        headers = {"Authorization": f"Bearer {other.json()['token']}"}
        invalid = self.client.post(
            "/api/users/reset-password", json={**change, "current_password": "incorrect"}
        )
        self.assertEqual(invalid.status_code, 403)
        success = self.client.post("/api/users/reset-password", json=change)
        self.assertEqual(success.status_code, 200, success.text)
        self.assertEqual(self.client.get("/api/users/me").status_code, 401)
        self.assertEqual(self.client.get("/api/users/me", headers=headers).status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login(password="new-test-password").status_code, 200)
