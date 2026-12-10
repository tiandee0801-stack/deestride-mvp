"""Training log high-risk ticket creation."""

from __future__ import annotations

import time
import unittest

from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.risk_ticket import RiskTicket
from backend.app.routers.training_logs import create_training_log, list_training_logs
from backend.app.routers.users import register_user
from backend.app.schemas.auth import UserRegister
from backend.app.schemas.training_log import TrainingLogCreate
from backend.app.services.training_log_risk import assess_training_log_risk


class TestTrainingLogRisk(unittest.TestCase):
    def _suffix(self) -> str:
        return str(int(time.time() * 1000))[-8:]

    def test_high_risk_log_creates_ticket(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            user_id = register_user(
                session,
                UserRegister(nickname=f"风险日志{suffix}", password="123456"),
            ).user.id
            log = create_training_log(
                session,
                TrainingLogCreate(
                    user_id=user_id,
                    title="高风险训练",
                    content="今天训练后疼痛明显加重，肿胀加重，不太敢落地",
                    pain_after=8,
                    swelling_change="increased",
                ),
            )
            tickets = list(
                session.exec(
                    select(RiskTicket).where(
                        RiskTicket.source_type == "training_log",
                        RiskTicket.source_id == log.id,
                    )
                ).all()
            )
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0].user_id, user_id)
        self.assertEqual(tickets[0].risk_level, "high")
        self.assertEqual(tickets[0].status, "open")

    def test_normal_log_does_not_create_ticket(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            user_id = register_user(
                session,
                UserRegister(nickname=f"普通日志{suffix}", password="123456"),
            ).user.id
            log = create_training_log(
                session,
                TrainingLogCreate(
                    user_id=user_id,
                    title="普通训练",
                    content="今天训练感觉良好",
                    pain_after=2,
                ),
            )
            tickets = list(
                session.exec(
                    select(RiskTicket).where(
                        RiskTicket.source_type == "training_log",
                        RiskTicket.source_id == log.id,
                    )
                ).all()
            )
            logs = list_training_logs(session, user_id=user_id)
        self.assertEqual(len(tickets), 0)
        self.assertEqual(len(logs), 1)

    def test_assess_training_log_risk_keywords(self):
        should, level, label = assess_training_log_risk(
            content="训练后疼痛明显加重",
            pain_before=None,
            pain_after=3,
            swelling_change="none",
            instability_status="none",
        )
        self.assertTrue(should)
        self.assertEqual(level, "high")
        self.assertIn("疼痛", label)


if __name__ == "__main__":
    unittest.main()
