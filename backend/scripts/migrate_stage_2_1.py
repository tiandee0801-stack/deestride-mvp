"""Add stage 2-1 tables on an explicitly selected existing database.

For a new local SQLite database, run backend.scripts.init_db instead. Back up
and rehearse against a copy before invoking this script on another database.
"""

import os

from sqlalchemy import inspect

from backend.app.core.database import get_engine
from backend.app.models import (
    AuthSession,
    CampDecision,
    CampEnrollment,
    CoachApproval,
    CoachAssignment,
    CoachAssignmentChange,
    LearnerDossier,
    User,
)

STAGE_TABLES = (
    AuthSession,
    CoachApproval,
    LearnerDossier,
    CoachAssignment,
    CoachAssignmentChange,
    CampEnrollment,
    CampDecision,
)


def create_stage_tables() -> None:
    with get_engine().begin() as connection:
        if not inspect(connection).has_table(User.__tablename__):
            raise RuntimeError("Existing user table missing; initialize a fresh database separately.")
        for model in STAGE_TABLES:
            model.__table__.create(connection, checkfirst=True)


if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL explicitly for the database you intend to migrate.")
    create_stage_tables()
    print("Stage 2-1 tables verified; existing records retained.")
