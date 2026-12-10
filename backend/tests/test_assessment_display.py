"""Assessment list includes learner display names."""

from __future__ import annotations

import time
import unittest

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.routers.assessments import create_assessment, list_assessments
from backend.app.routers.users import register_user
from backend.app.schemas.assessment import AssessmentCreate
from backend.app.schemas.auth import UserRegister


class TestAssessmentDisplay(unittest.TestCase):
    def _suffix(self) -> str:
        return str(int(time.time() * 1000))[-8:]

    def test_assessment_list_includes_display_user_name(self):
        suffix = self._suffix()
        nickname = f"自测学员{suffix}"
        with Session(get_engine()) as session:
            user = register_user(
                session,
                UserRegister(nickname=nickname, password="123456"),
            ).user
            create_assessment(
                session,
                AssessmentCreate(
                    user_id=user.id,
                    assessment_type="ankle_full_v1",
                    score=4,
                    result_summary="推荐阶段：recover；风险等级：low",
                    risk_flag=False,
                ),
            )
            items = list_assessments(session, user_id=user.id)
        self.assertGreaterEqual(len(items), 1)
        self.assertEqual(items[0]["display_user_name"], nickname)
        self.assertEqual(items[0]["user_nickname"], nickname)

    def test_assessment_list_scoped_by_user(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            user_d = register_user(
                session,
                UserRegister(nickname=f"自测D{suffix}", password="123456"),
            ).user.id
            user_c = register_user(
                session,
                UserRegister(nickname=f"自测C{suffix}", password="123456"),
            ).user.id
            create_assessment(
                session,
                AssessmentCreate(
                    user_id=user_d,
                    assessment_type="ankle_full_v1",
                    score=5,
                    result_summary="推荐阶段：recover；风险等级：low",
                ),
            )
            items_d = list_assessments(session, user_id=user_d)
            items_c = list_assessments(session, user_id=user_c)
        self.assertGreaterEqual(len(items_d), 1)
        self.assertEqual(len(items_c), 0)


if __name__ == "__main__":
    unittest.main()
