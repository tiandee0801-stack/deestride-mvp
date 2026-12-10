"""Audit and optionally remove historical eval pollution in app.db.

Eval runs tag retrieval_logs with negative conversation_id values. This script
finds those rows and linked risk_ticket rows (ask uses source_type='message').

Usage (from project root):
  backend/.venv/bin/python backend/eval/cleanup_eval_artifacts.py
  backend/.venv/bin/python backend/eval/cleanup_eval_artifacts.py --apply
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlmodel import Session, text  # noqa: E402

from backend.app.core.database import get_engine  # noqa: E402

# Same value as backend/app/routers/ask.py::_create_risk_ticket
_ASK_RISK_TICKET_SOURCE_TYPE = "message"

_MAX_TICKET_IDS_PRINT = 50


def _count(session: Session, table: str) -> int:
    return int(session.exec(text(f"SELECT COUNT(*) FROM {table}")).one()[0])


def _fetch_eval_conversation_groups(session: Session) -> list[tuple[int, int]]:
    rows = session.exec(
        text(
            "SELECT conversation_id, COUNT(*) AS cnt "
            "FROM retrieval_logs "
            "WHERE conversation_id IS NOT NULL AND conversation_id < 0 "
            "GROUP BY conversation_id "
            "ORDER BY conversation_id"
        ),
    ).all()
    return [(int(r[0]), int(r[1])) for r in rows]


def _fetch_candidate_log_ids(session: Session) -> list[int]:
    rows = session.exec(
        text(
            "SELECT id FROM retrieval_logs "
            "WHERE conversation_id IS NOT NULL AND conversation_id < 0 "
            "ORDER BY id"
        ),
    ).all()
    return [int(r[0]) for r in rows]


def _fetch_candidate_ticket_ids(session: Session, log_ids: list[int]) -> list[int]:
    if not log_ids:
        return []
    ids_csv = ",".join(str(i) for i in log_ids)
    rows = session.exec(
        text(
            f"SELECT id FROM risk_ticket "
            f"WHERE source_id IN ({ids_csv}) "
            f"AND source_id IS NOT NULL AND source_id > 0 "
            f"AND source_type = '{_ASK_RISK_TICKET_SOURCE_TYPE}' "
            f"ORDER BY id"
        ),
    ).all()
    return [int(r[0]) for r in rows]


def _format_ticket_ids(ticket_ids: list[int]) -> str:
    if not ticket_ids:
        return "(none)"
    if len(ticket_ids) <= _MAX_TICKET_IDS_PRINT:
        return ", ".join(str(i) for i in ticket_ids)
    head = ticket_ids[:_MAX_TICKET_IDS_PRINT]
    return (
        ", ".join(str(i) for i in head)
        + f" ... (+{len(ticket_ids) - _MAX_TICKET_IDS_PRINT} more)"
    )


def _delete_candidates(
    session: Session, log_ids: list[int], ticket_ids: list[int]
) -> tuple[int, int]:
    tickets_deleted = 0
    if ticket_ids:
        ids_csv = ",".join(str(i) for i in ticket_ids)
        session.exec(text(f"DELETE FROM risk_ticket WHERE id IN ({ids_csv})"))
        tickets_deleted = len(ticket_ids)
    logs_deleted = 0
    if log_ids:
        ids_csv = ",".join(str(i) for i in log_ids)
        session.exec(text(f"DELETE FROM retrieval_logs WHERE id IN ({ids_csv})"))
        logs_deleted = len(log_ids)
    session.commit()
    return logs_deleted, tickets_deleted


def _print_audit(
    *,
    conversation_groups: list[tuple[int, int]],
    log_ids: list[int],
    ticket_ids: list[int],
    dry_run: bool,
) -> None:
    print("=== eval artifact cleanup audit ===")
    print(f"mode: {'dry-run' if dry_run else 'apply'}")
    print()
    print("candidate eval conversation_id (negative):")
    if not conversation_groups:
        print("  (none)")
    else:
        for conv_id, cnt in conversation_groups:
            print(f"  conversation_id={conv_id}  retrieval_logs={cnt}")
    print()
    print(f"candidate retrieval_logs total: {len(log_ids)}")
    print(f"candidate risk_ticket total: {len(ticket_ids)}")
    print(f"candidate risk_ticket ids: {_format_ticket_ids(ticket_ids)}")
    print()
    if dry_run:
        print("NO DATA DELETED. Re-run with --apply to delete the candidates above.")
    print("rules: retrieval_logs with conversation_id < 0; risk_ticket with")
    print(f"  source_id in those log ids and source_type='{_ASK_RISK_TICKET_SOURCE_TYPE}'")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit/remove historical eval retrieval_logs and risk_ticket rows",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Delete candidate rows (default: dry-run only)",
    )
    args = parser.parse_args()
    apply = bool(args.apply)

    with Session(get_engine()) as session:
        logs_total_before = _count(session, "retrieval_logs")
        tickets_total_before = _count(session, "risk_ticket")
        conversation_groups = _fetch_eval_conversation_groups(session)
        log_ids = _fetch_candidate_log_ids(session)
        ticket_ids = _fetch_candidate_ticket_ids(session, log_ids)

    _print_audit(
        conversation_groups=conversation_groups,
        log_ids=log_ids,
        ticket_ids=ticket_ids,
        dry_run=not apply,
    )

    if not apply:
        return 0

    if not log_ids and not ticket_ids:
        print()
        print("apply: nothing to delete.")
        return 0

    print()
    print("=== applying deletions ===")
    with Session(get_engine()) as session:
        logs_deleted, tickets_deleted = _delete_candidates(session, log_ids, ticket_ids)
        logs_total_after = _count(session, "retrieval_logs")
        tickets_total_after = _count(session, "risk_ticket")

    print(f"retrieval_logs before: {logs_total_before}  after: {logs_total_after}")
    print(f"risk_ticket before: {tickets_total_before}  after: {tickets_total_after}")
    print(f"deleted_log_count: {logs_deleted}")
    print(f"deleted_ticket_count: {tickets_deleted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
