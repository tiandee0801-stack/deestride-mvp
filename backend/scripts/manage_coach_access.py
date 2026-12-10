"""Provision or revoke a coach after verifying their identity offline.

Run from the repository root after the additive access-schema migration.
Passwords are read from the terminal and never accepted as arguments.
"""

import os
from argparse import ArgumentParser
from datetime import datetime, timezone
from getpass import getpass
from time import time

from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.auth_session import CoachApproval
from backend.app.models.user import User
from backend.app.services.auth_constants import COACH_ROLE
from backend.app.services.auth_sessions import revoke_user_sessions
from backend.app.services.passwords import hash_password


def _read_new_password() -> str:
    password = getpass("New coach password: ")
    if not 12 <= len(password) <= 128:
        raise SystemExit("Enter a password between 12 and 128 characters.")
    if password != getpass("Confirm coach password: "):
        raise SystemExit("Passwords did not match.")
    return hash_password(password)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("create", help="create a verified coach")
    create.add_argument("nickname")
    for action in ("approve", "revoke"):
        existing = commands.add_parser(action, help=f"{action} an existing coach")
        existing.add_argument("user_id", type=int)
    args = parser.parse_args()
    if not os.environ.get("DATABASE_URL"):
        parser.error("Set DATABASE_URL explicitly for the selected database.")

    with Session(get_engine()) as session:
        if args.action == "create":
            name = args.nickname.strip()
            if not name or len(name) > 64:
                raise SystemExit("Enter a nickname between 1 and 64 characters.")
            if session.exec(select(User).where(User.nickname == name)).first():
                raise SystemExit("Nickname already in use.")
            user = User(nickname=name, role=COACH_ROLE, password=_read_new_password())
            session.add(user)
            session.flush()
        else:
            user = session.exec(
                select(User).where(User.id == args.user_id).with_for_update()
            ).one_or_none()
            if user is None or user.role != COACH_ROLE:
                raise SystemExit("No coach with that user ID.")

        assert user.id is not None
        user_id = user.id
        approval = session.get(CoachApproval, user_id)
        if args.action == "revoke":
            if approval is not None:
                approval.revoked_at = int(time())
                session.add(approval)
        else:
            if args.action == "approve":
                user.password = _read_new_password()
                user.updated_at = datetime.now(timezone.utc)
                session.add(user)
            if approval is None:
                approval = CoachApproval(user_id=user_id, approved_at=int(time()))
            else:
                approval.approved_at = int(time())
                approval.revoked_at = None
            session.add(approval)
        revoke_user_sessions(session, user_id)
        session.commit()
    print(f"{args.action}: coach user ID {user_id}")


if __name__ == "__main__":
    main()
