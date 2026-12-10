"""Training log list scoped by user_id."""

from __future__ import annotations

import time
import unittest

from fastapi import HTTPException
from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.routers.training_logs import create_training_log, list_training_logs
from backend.app.routers.users import register_user
from backend.app.schemas.auth import UserRegister
from backend.app.schemas.training_log import TrainingLogCreate


class TestTrainingLogsScope(unittest.TestCase):
    def _suffix(self) -> str:
        return str(int(time.time() * 1000))[-8:]

    def test_user_d_logs_isolated_from_user_c(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            user_d = register_user(
                session,
                UserRegister(nickname=f"日志学员D{suffix}", password="123456"),
            ).user.id
            user_c = register_user(
                session,
                UserRegister(nickname=f"日志学员C{suffix}", password="123456"),
            ).user.id

            create_training_log(
                session,
                TrainingLogCreate(
                    user_id=user_d,
                    title="D 的训练日志",
                    content="D content",
                    pain_after=3,
                ),
            )

            logs_d = list_training_logs(session, user_id=user_d)
            logs_c = list_training_logs(session, user_id=user_c)

        self.assertEqual(len(logs_d), 1)
        self.assertEqual(logs_d[0].user_id, user_d)
        self.assertEqual(len(logs_c), 0)

    def test_list_requires_user_id(self):
        with Session(get_engine()) as session:
            with self.assertRaises(HTTPException) as ctx:
                list_training_logs(session, user_id=None)
        self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
