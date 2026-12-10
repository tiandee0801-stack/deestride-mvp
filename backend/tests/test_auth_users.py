"""MVP auth: register/login and user-scoped data binding."""

from __future__ import annotations

import time
import unittest

from fastapi import HTTPException
from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.routers.ask import ask_history
from backend.app.routers.users import login_user, register_user
from backend.app.schemas.auth import UserLogin, UserRegister


class TestAuthUsers(unittest.TestCase):
  def _suffix(self) -> str:
    return str(int(time.time() * 1000))[-8:]

  def test_register_two_users_get_distinct_ids(self):
    suffix = self._suffix()
    with Session(get_engine()) as session:
      a = register_user(
        session,
        UserRegister(
          nickname=f"测试学员A{suffix}",
          phone=f"199{suffix[:8]}",
          password="123456",
        ),
      )
      b = register_user(
        session,
        UserRegister(
          nickname=f"测试学员B{suffix}",
          phone=f"198{suffix[:8]}",
          password="123456",
        ),
      )
    self.assertNotEqual(a.user.id, b.user.id)
    self.assertEqual(a.user.nickname, f"测试学员A{suffix}")

  def test_login_returns_same_user_id(self):
    suffix = self._suffix()
    with Session(get_engine()) as session:
      phone = f"197{suffix[:8]}"
      created = register_user(
        session,
        UserRegister(
          nickname=f"测试学员C{suffix}",
          phone=phone,
          password="123456",
        ),
      )
      logged_in = login_user(
        session,
        UserLogin(phone=phone, password="123456"),
      )
    self.assertEqual(logged_in.user.id, created.user.id)

  def test_duplicate_register_rejected(self):
    suffix = self._suffix()
    with Session(get_engine()) as session:
      register_user(
        session,
        UserRegister(
          nickname=f"重复用户{suffix}",
          phone=f"196{suffix[:8]}",
          password="123456",
        ),
      )
      with self.assertRaises(HTTPException) as ctx:
        register_user(
          session,
          UserRegister(
            nickname=f"重复用户{suffix}",
            phone=f"195{suffix[:8]}",
            password="123456",
          ),
        )
    self.assertEqual(ctx.exception.status_code, 409)

  def test_ask_history_scoped_to_user(self):
    from backend.app.routers.ask import _process_ask
    from backend.app.schemas.ask import AskRequest

    suffix = self._suffix()
    with Session(get_engine()) as session:
      user = register_user(
        session,
        UserRegister(
          nickname=f"历史学员{suffix}",
          phone=f"194{suffix[:8]}",
          password="123456",
        ),
      )
      user_id = user.user.id
      _process_ask(
        AskRequest(query="崴脚多久能打篮球？", user_id=user_id),
        session,
      )
      history = ask_history(session=session, user_id=user_id, limit=20)
    self.assertGreaterEqual(len(history), 1)
    self.assertIn("篮球", history[0].answer)


if __name__ == "__main__":
  unittest.main()
