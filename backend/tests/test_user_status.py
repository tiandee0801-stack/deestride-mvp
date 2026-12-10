"""Tests for per-user learner status board calculations."""

from __future__ import annotations

import time
import unittest
from datetime import date

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.models.checkin import Checkin
from backend.app.models.training_log import TrainingLog
from backend.app.routers.users import get_user_status, register_user
from backend.app.schemas.auth import UserRegister
from backend.app.services.user_status import build_user_status, compute_consecutive_checkin_days


class TestUserStatus(unittest.TestCase):
  def _suffix(self) -> str:
    return str(int(time.time() * 1000))[-8:]

  def test_new_user_status_is_empty(self):
    suffix = self._suffix()
    with Session(get_engine()) as session:
      created = register_user(
        session,
        UserRegister(
          nickname=f"状态学员{suffix}",
          phone=f"187{suffix[:8]}",
          password="123456",
        ),
      )
      status = get_user_status(session=session, user_id=created.user.id)
    self.assertFalse(status.today_checked_in)
    self.assertEqual(status.current_stage, "待评估")
    self.assertEqual(status.consecutive_days, 0)
    self.assertIsNone(status.latest_pain_score)
    self.assertFalse(status.has_assessment)
    self.assertEqual(status.total_training_logs, 0)

  def test_total_training_logs_scoped_per_user(self):
    suffix = self._suffix()
    with Session(get_engine()) as session:
      user_a = register_user(
        session,
        UserRegister(nickname=f"日志A{suffix}", phone=f"183{suffix[:8]}", password="123456"),
      ).user
      user_b = register_user(
        session,
        UserRegister(nickname=f"日志B{suffix}", phone=f"182{suffix[:8]}", password="123456"),
      ).user
      for idx in range(4):
        session.add(
          TrainingLog(
            user_id=user_a.id,
            title=f"训练日志{idx}",
            content="正常训练",
          )
        )
      session.add(
        TrainingLog(
          user_id=user_b.id,
          title="B 的唯一日志",
          content="正常训练",
        )
      )
      session.commit()
      status_a = build_user_status(session, user_a.id)
      status_b = build_user_status(session, user_b.id)
    self.assertEqual(status_a["total_training_logs"], 4)
    self.assertEqual(status_b["total_training_logs"], 1)

  def test_first_checkin_sets_consecutive_one(self):
    suffix = self._suffix()
    today = date.today().isoformat()
    with Session(get_engine()) as session:
      created = register_user(
        session,
        UserRegister(
          nickname=f"打卡学员{suffix}",
          phone=f"186{suffix[:8]}",
          password="123456",
        ),
      )
      user_id = created.user.id
      session.add(
        Checkin(
          user_id=user_id,
          training_day=1,
          pain_score=2,
          note="首次打卡",
          checkin_date=today,
        )
      )
      session.commit()
      status = get_user_status(session=session, user_id=user_id)
    self.assertTrue(status.today_checked_in)
    self.assertEqual(status.consecutive_days, 1)
    self.assertEqual(status.latest_pain_score, 2)
    self.assertEqual(status.current_stage, "待评估")

  def test_users_do_not_share_checkin_status(self):
    suffix = self._suffix()
    today = date.today().isoformat()
    with Session(get_engine()) as session:
      a = register_user(
        session,
        UserRegister(nickname=f"学员C{suffix}", phone=f"185{suffix[:8]}", password="123456"),
      )
      b = register_user(
        session,
        UserRegister(nickname=f"学员D{suffix}", phone=f"184{suffix[:8]}", password="123456"),
      )
      session.add(
        Checkin(
          user_id=a.user.id,
          training_day=1,
          pain_score=2,
          checkin_date=today,
        )
      )
      session.commit()
      status_b = get_user_status(session=session, user_id=b.user.id)
    self.assertFalse(status_b.today_checked_in)
    self.assertEqual(status_b.consecutive_days, 0)
    self.assertIsNone(status_b.latest_pain_score)

  def test_consecutive_days_requires_today(self):
    today = date.today().isoformat()
    yesterday = (date.today().fromordinal(date.today().toordinal() - 1)).isoformat()
    self.assertEqual(
      compute_consecutive_checkin_days({yesterday}, today=today),
      0,
    )
    self.assertEqual(
      compute_consecutive_checkin_days({today}, today=today),
      1,
    )
    self.assertEqual(
      compute_consecutive_checkin_days({yesterday, today}, today=today),
      2,
    )


if __name__ == "__main__":
  unittest.main()
