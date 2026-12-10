"""Create delivery tables on an explicitly selected stage 2-1 database."""

import os

from sqlalchemy import inspect

from backend.app.core.database import get_engine
from backend.app.models.camps import LearnerDossier
from backend.app.models.training_video import TrainingVideo
from backend.app.models.delivery import (
    DeliveryFeedback,
    DeliveryLesson,
    DeliveryLessonCompletion,
    DeliveryLessonPublication,
    DeliveryReport,
    DeliveryTask,
)


def create_delivery_tables() -> None:
    with get_engine().begin() as connection:
        if not inspect(connection).has_table(LearnerDossier.__tablename__):
            raise RuntimeError("Apply the stage 2-1 migration before creating delivery tables.")
        for model in (
            DeliveryLesson, DeliveryLessonPublication, DeliveryLessonCompletion,
            DeliveryTask, DeliveryFeedback, DeliveryReport, TrainingVideo,
        ):
            model.__table__.create(connection, checkfirst=True)


if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL explicitly for the database you intend to migrate.")
    create_delivery_tables()
    print("Delivery tables verified; existing account and camp records retained.")
