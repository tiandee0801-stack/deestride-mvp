"""Assign or revoke a verified coach for one learner from the operator console."""

import os
from argparse import ArgumentParser

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.services.camp_access import assign_coach, revoke_coach_assignment


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("assign", "revoke"))
    parser.add_argument("coach_id", type=int)
    parser.add_argument("learner_id", type=int)
    parser.add_argument("--operator", required=True, help="Operator identifier for the audit record")
    args = parser.parse_args()
    if not os.environ.get("DATABASE_URL"):
        parser.error("Set DATABASE_URL explicitly for the selected database.")
    action = assign_coach if args.action == "assign" else revoke_coach_assignment
    with Session(get_engine()) as session:
        action(
            session,
            coach_id=args.coach_id,
            learner_id=args.learner_id,
            operator=args.operator,
        )
    print("Coach assignment updated.")


if __name__ == "__main__":
    main()
