"""Populate an explicitly selected local SQLite demo with synthetic lesson content."""

import os

from sqlmodel import Session, select

from backend.app.core.database import get_engine
from backend.app.models.delivery import DeliveryLesson
from backend.app.schemas.camps import Camp

DEMO_LESSONS = (
    {
        "code": "demo-foundation-orientation",
        "camp": Camp.FOUNDATION.value,
        "title": "基础营 · 记录流程演示",
        "body": "本单元使用合成资料演示如何查收训练卡、记录反馈和查看教练报告。",
    },
    {
        "code": "demo-rebuild-training-record",
        "camp": Camp.REBUILD.value,
        "title": "能力重建营 · 训练卡演示",
        "body": "本单元展示训练卡和四时点记录如何关联在同一次任务内。",
        "shared_with_return": True,
    },
    {
        "code": "demo-rebuild-module-3-calf-observation",
        "camp": Camp.REBUILD.value,
        "title": "能力重建营 · 模块 3 提踵观察演示",
        "body": "本单元仅用于使用合成资料核对提踵视频的提交、观察状态与人工复核场景。",
        "shared_with_return": True,
        "allows_limited_calf": True,
    },
)


def seed_delivery_demo(session: Session) -> None:
    for row in DEMO_LESSONS:
        if session.exec(
            select(DeliveryLesson.id).where(
                DeliveryLesson.code == row["code"], DeliveryLesson.version == 1
            )
        ).first() is None:
            session.add(DeliveryLesson(**row))
    session.commit()


if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL", "").startswith("sqlite:///"):
        raise SystemExit("Set DATABASE_URL explicitly to an isolated local SQLite database.")
    with Session(get_engine()) as session:
        seed_delivery_demo(session)
    print("Synthetic delivery lessons ready in the selected SQLite database.")
