"""Minimal regression tests for weak-binding /api/ask user_id handling."""

from __future__ import annotations

import unittest

from fastapi import HTTPException
from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.user import User
from backend.app.routers.ask import (
    _process_ask,
    _resolve_conversation_id,
    _resolve_user_id,
)
from backend.app.schemas.ask import AskRequest


class TestAskWeakBinding(unittest.TestCase):
  def _ask(self, **kwargs: object):
    with Session(get_engine()) as session:
      return _process_ask(AskRequest(**kwargs), session)  # type: ignore[arg-type]

  def test_unknown_user_id_does_not_return_user_id_not_found(self):
    response = self._ask(
      query="今天疼痛加重了还能练吗？",
      user_id=999999,
      conversation_id=0,
    )
    self.assertTrue(response.answer.strip())
    self.assertIn(
      response.final_answer_type,
      ("faq_direct", "rag_answer", "fallback", "risk_warning"),
    )

  def test_zero_user_id_does_not_return_user_id_not_found(self):
    response = self._ask(
      query="崴脚后多久能打篮球？",
      user_id=0,
      conversation_id=0,
    )
    self.assertTrue(response.answer.strip())

  def test_missing_user_id_does_not_return_user_id_not_found(self):
    response = self._ask(query="训练后肿胀正常吗？", conversation_id=0)
    self.assertTrue(response.answer.strip())

  def test_faq_query_with_unknown_user_id_returns_faq_direct(self):
    response = self._ask(
      query="崴脚多久能打篮球？",
      user_id=999999,
      conversation_id=0,
    )
    self.assertEqual(response.final_answer_type, "faq_direct")
    self.assertEqual(response.retrieval_method, "qa")

  def test_faq_query_with_large_user_id_returns_faq_direct(self):
    response = self._ask(
      query="崴脚多久能打篮球？",
      user_id=1750000000000,
      conversation_id=0,
    )
    self.assertEqual(response.final_answer_type, "faq_direct")
    self.assertEqual(response.retrieval_method, "qa")

  def test_faq_query_with_frontend_conversation_id_returns_200(self):
    response = self._ask(
      query="崴脚多久能打篮球？",
      user_id=999999,
      conversation_id=1750000000000,
    )
    self.assertEqual(response.final_answer_type, "faq_direct")
    self.assertTrue(response.answer.strip())

  def test_risk_query_with_unknown_user_id_returns_risk_warning(self):
    response = self._ask(
      query="今天疼痛加重了还能练吗？",
      user_id=999999,
      conversation_id=0,
    )
    self.assertEqual(response.final_answer_type, "risk_warning")
    self.assertEqual(response.retrieval_method, "risk_rule")
    self.assertIsNone(response.ticket_id)

  def test_risk_query_with_zero_user_id_returns_risk_warning(self):
    response = self._ask(
      query="我现在脚有点麻木",
      user_id=0,
      conversation_id=0,
    )
    self.assertEqual(response.final_answer_type, "risk_warning")
    self.assertEqual(response.retrieval_method, "risk_rule")
    self.assertIsNone(response.ticket_id)

  def test_resolve_user_id_rejects_out_of_range_without_db_lookup(self):
    with Session(get_engine()) as session:
      self.assertIsNone(_resolve_user_id(session, 1750000000000))

  def test_resolve_conversation_id_normalizes_frontend_timestamp(self):
    self.assertIsNone(_resolve_conversation_id(1750000000000))
    self.assertEqual(_resolve_conversation_id(42), 42)

  def test_valid_user_id_still_returns_answer(self):
    with Session(get_engine()) as session:
      user = session.exec(select(User).order_by(User.id)).first()
      if user is None:
        self.skipTest("no users in database")
      user_id = int(user.id)  # type: ignore[arg-type]

    response = self._ask(
      query="今天疼痛加重了还能练吗？",
      user_id=user_id,
      conversation_id=0,
    )
    self.assertTrue(response.answer.strip())
    self.assertIsNotNone(response.log_id)

  def test_query_required_still_validates(self):
    with Session(get_engine()) as session:
      with self.assertRaises(HTTPException) as ctx:
        _process_ask(AskRequest(query="   ", conversation_id=0), session)
    self.assertEqual(ctx.exception.status_code, 400)
    self.assertEqual(ctx.exception.detail, "query is required")


if __name__ == "__main__":
  unittest.main()
