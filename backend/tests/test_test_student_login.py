"""Username generation + hashed password login for test students."""

from __future__ import annotations

import time
from secrets import token_urlsafe
import unittest

from fastapi import HTTPException
from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.user import User
from backend.app.routers.admin_users import admin_reset_student_password, create_test_student
from backend.app.routers.users import login_user, register_user
from backend.app.schemas.auth import UserLogin, UserRegister
from backend.app.schemas.user import CreateTestStudentRequest
from backend.app.services.auth_constants import DEFAULT_LEARNER_ROLE
from backend.app.services.passwords import hash_password, looks_hashed, verify_password
from backend.app.services.username_gen import generate_unique_username, name_to_pinyin, phone_last4


FIXTURE_PASSWORD = token_urlsafe(15)


class TestUsernameAndPassword(unittest.TestCase):
    def _suffix(self) -> str:
        return str(int(time.time() * 1000))[-8:]

    def test_phone_last4_and_pinyin(self):
        self.assertEqual(phone_last4("****5678"), "5678")
        self.assertEqual(phone_last4("synthetic-5678"), "5678")
        self.assertEqual(name_to_pinyin("李明"), "liming")

    def test_username_priority_chain(self):
        suffix = self._suffix()
        # Same last4 for a/b/c so last4 is occupied after first user.
        # Use unique latin display_name so polluted shared SQLite cannot steal "liming".
        last4 = suffix[-4:]
        display = f"xm{suffix}"
        phone_a = f"1380000{last4}"
        phone_b = f"1390000{last4}"
        phone_c = f"1370000{last4}"
        with Session(get_engine()) as session:
            u1 = generate_unique_username(
                session, phone=phone_a, display_name=display
            )
            self.assertEqual(u1, last4)
            session.add(
                User(
                    nickname=u1,
                    phone=phone_a,
                    password=hash_password(FIXTURE_PASSWORD),
                    role=DEFAULT_LEARNER_ROLE,
                )
            )
            session.commit()

            u2 = generate_unique_username(
                session, phone=phone_b, display_name=display
            )
            self.assertEqual(u2, display)
            session.add(
                User(
                    nickname=u2,
                    phone=phone_b,
                    password=hash_password(FIXTURE_PASSWORD),
                    role=DEFAULT_LEARNER_ROLE,
                )
            )
            session.commit()

            u3 = generate_unique_username(
                session, phone=phone_c, display_name=display
            )
            self.assertEqual(u3, f"{display}{last4}")

    def test_create_student_hashed_password_and_login(self):
        suffix = self._suffix()
        phone = f"136{suffix}"
        with Session(get_engine()) as session:
            created = create_test_student(
                CreateTestStudentRequest(display_name="测试甲", phone=phone),
                session,
            )
            self.assertEqual(created.user.role, "student")
            self.assertTrue(looks_hashed(
                session.exec(select(User).where(User.id == created.user.id)).one().password
            ))
            logged = login_user(
                session,
                UserLogin(nickname=created.username, password=created.temporary_password),
            )
            self.assertEqual(logged.user.id, created.user.id)
            self.assertIsNotNone(logged.token)
            self.assertNotEqual(logged.token, f"mvp-user-{created.user.id}")

    def test_admin_reset_password(self):
        suffix = self._suffix()
        phone = f"135{suffix}"
        with Session(get_engine()) as session:
            created = create_test_student(
                CreateTestStudentRequest(display_name="重置测", phone=phone),
                session,
            )
            # Change password away from default
            user = session.get(User, created.user.id)
            assert user is not None
            user.password = hash_password("oldpass1")
            session.add(user)
            session.commit()

            with self.assertRaises(HTTPException):
                login_user(
                    session,
                    UserLogin(nickname=created.username, password=created.temporary_password),
                )

            reset = admin_reset_student_password(created.user.id, session)
            self.assertNotEqual(reset.temporary_password, created.temporary_password)
            login_user(
                session,
                UserLogin(nickname=created.username, password=reset.temporary_password),
            )

    def test_register_defaults_to_student_and_rejects_admin_role(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            res = register_user(
                session,
                UserRegister(
                    nickname=f"reg{suffix}",
                    phone=f"134{suffix}",
                    password="123456",
                    role="admin",
                ),
            )
            self.assertEqual(res.user.role, "student")

    def test_legacy_plaintext_still_verifies(self):
        self.assertTrue(verify_password("123456", "123456"))
        self.assertFalse(verify_password("123456", "654321"))
        hashed = hash_password("12345678")
        self.assertTrue(verify_password("12345678", hashed))
        self.assertFalse(verify_password("wrong", hashed))


if __name__ == "__main__":
    unittest.main()
