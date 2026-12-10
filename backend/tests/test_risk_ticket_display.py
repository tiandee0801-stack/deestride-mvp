"""Risk ticket list includes learner display names."""

from __future__ import annotations

import time
import unittest

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.models.risk_ticket import RiskTicket
from backend.app.routers.admin_risk_tickets import get_risk_ticket, list_risk_tickets
from backend.app.routers.users import register_user
from backend.app.schemas.auth import UserRegister


class TestRiskTicketDisplay(unittest.TestCase):
    def _suffix(self) -> str:
        return str(int(time.time() * 1000))[-8:]

    def test_ticket_list_includes_display_user_name(self):
        suffix = self._suffix()
        nickname = f"工单学员{suffix}"
        with Session(get_engine()) as session:
            user = register_user(
                session,
                UserRegister(nickname=nickname, password="123456"),
            ).user
            ticket = RiskTicket(
                user_id=user.id,
                source_type="manual",
                source_id=0,
                title="测试工单",
                description="desc",
                risk_level="medium",
                status="open",
            )
            session.add(ticket)
            session.commit()
            session.refresh(ticket)

            items = list_risk_tickets(session, user_id=None, status=None, risk_level=None)
            matched = [row for row in items if row["id"] == ticket.id]

        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["display_user_name"], nickname)
        self.assertEqual(matched[0]["user_nickname"], nickname)

    def test_ticket_list_and_detail_preserve_real_id(self):
        suffix = self._suffix()
        with Session(get_engine()) as session:
            user = register_user(
                session,
                UserRegister(nickname=f"工单ID{suffix}", password="123456"),
            ).user
            ticket = RiskTicket(
                user_id=user.id,
                source_type="training_log",
                source_id=42,
                title="训练日志风险工单",
                description="desc",
                risk_level="high",
                status="open",
            )
            session.add(ticket)
            session.commit()
            session.refresh(ticket)
            ticket_id = ticket.id

            items = list_risk_tickets(session, user_id=None, status=None, risk_level=None)
            matched = [row for row in items if row["id"] == ticket_id]
            detail = get_risk_ticket(ticket_id=ticket_id, session=session)

        self.assertIsNotNone(ticket_id)
        self.assertGreater(ticket_id, 0)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["source_id"], 42)
        self.assertNotEqual(matched[0]["id"], matched[0]["source_id"])
        self.assertEqual(detail["id"], ticket_id)


if __name__ == "__main__":
    unittest.main()
