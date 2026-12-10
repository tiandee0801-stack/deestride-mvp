"""Prepare two synthetic accounts for the local portfolio demo."""

import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from secrets import token_urlsafe
from tempfile import gettempdir
from time import time as timestamp

from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.auth_session import CoachApproval
from backend.app.models.delivery import DeliveryLesson
from backend.app.models.user import User
from backend.app.schemas.camps import Camp, Decision, DecisionCreate, ScreeningUpdate
from backend.app.schemas.delivery import FeedbackCreate, FeedbackPhase, TaskCreate
from backend.app.services.auth_constants import COACH_ROLE
from backend.app.services.camp_access import (
    apply_for_camp,
    assign_coach,
    decide_camp,
    submit_screening,
)
from backend.app.services.delivery import assign_delivery_task, save_delivery_feedback
from backend.app.services.passwords import hash_password


def main() -> None:
    prefix = "sqlite:///"
    url = os.environ.get("DATABASE_URL", "")
    database = Path(url.removeprefix(prefix)).resolve()
    if (
        not url.startswith(prefix)
        or database.name != "demo.db"
        or not database.parent.name.startswith("deestride-demo.")
        or database.parent.parent != Path(gettempdir()).resolve()
        or not database.is_file()
    ):
        raise SystemExit("Use scripts/demo.sh to initialize a fresh temporary demo database.")

    learner_password = token_urlsafe(18)
    coach_password = token_urlsafe(18)
    learner = User(nickname="demo-learner", password=hash_password(learner_password))
    coach = User(nickname="demo-coach", password=hash_password(coach_password), role=COACH_ROLE)

    with Session(get_engine()) as session:
        if session.exec(select(User.id).limit(1)).first() is not None:
            raise SystemExit("Demo account setup requires a database with no existing users.")
        lesson = session.exec(select(DeliveryLesson).where(
            DeliveryLesson.code == "demo-rebuild-module-3-calf-observation",
            DeliveryLesson.version == 1,
        )).one()
        session.add_all([learner, coach])
        session.flush()
        learner_id = learner.id
        coach_id = coach.id
        assert learner_id is not None and coach_id is not None
        session.add(CoachApproval(user_id=coach_id, approved_at=int(timestamp())))
        session.commit()

        assign_coach(session, coach_id=coach_id, learner_id=learner_id, operator="demo-bootstrap")
        submit_screening(session, learner, ScreeningUpdate(
            training_clearance=True,
            goal="合成档案，用于体验课程、反馈和教练复核。",
        ))
        grant = DecisionCreate(decision=Decision.GRANT, reason="合成账号的本机演示记录。")
        decide_camp(session, coach, learner_id, Camp.FOUNDATION, grant)
        apply_for_camp(session, learner, Camp.RETURN_TO_SPORT)
        decide_camp(session, coach, learner_id, Camp.RETURN_TO_SPORT, grant)
        delivery = assign_delivery_task(session, coach, learner_id, TaskCreate(
            lesson_id=lesson.id,
            title="提踵观察与训练反馈演示",
            instructions="本任务使用合成数据演示反馈和复核。可填写示例备注及观察时间。",
        ))
        task_id = delivery.tasks[0].id
        yesterday = date.today() - timedelta(days=1)
        for phase, minute in ((FeedbackPhase.T0, 0), (FeedbackPhase.T1, 10), (FeedbackPhase.T2, 20)):
            occurred_at = datetime.combine(yesterday, time(9, minute)).astimezone()
            save_delivery_feedback(session, learner_id, task_id, phase, FeedbackCreate(
                occurred_at=occurred_at,
                notes=f"合成演示记录 {phase.value}",
            ))

    print(f"学员  demo-learner  {learner_password}")
    print(f"教练  demo-coach    {coach_password}")


if __name__ == "__main__":
    main()
