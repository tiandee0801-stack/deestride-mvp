"""Seed MVP FAQ entries. Idempotent by question (upsert).

Run from project root:
  backend/.venv/bin/python backend/scripts/seed_faq.py
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlmodel import Session, select  # noqa: E402

from backend.app.core.database import get_engine  # noqa: E402
from backend.app.models.knowledge import FAQ  # noqa: E402
from backend.app.services.faq_matcher import match_faq  # noqa: E402


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _SeedFAQ:
    question: str
    answer: str
    category: str
    tags: list[str]
    priority: int


_SEED_FAQS: list[_SeedFAQ] = [
    _SeedFAQ(
        question="崴脚后多久能打篮球？",
        category="return_to_sport",
        tags=["篮球", "重返运动", "跑跳", "崴脚"],
        priority=90,
        answer=(
            "重返篮球不能只看“崴了多久”，更要看恢复质量。一般需要先满足："
            "日常无痛或接近无痛走路、肿胀可控、单脚站立与平衡较稳定、"
            "能完成低强度慢跑与基础跳跃且反应良好，再逐步增加跑跳与变向。"
            "若仍有明显疼痛、肿胀加重、不稳或不敢落地，应延后回归并联系教练调整阶段。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="练完第二天有点酸正常吗？",
        category="training_response",
        tags=["酸胀", "训练反应", "恢复"],
        priority=85,
        answer=(
            "轻微肌肉酸胀在训练后 24～48 小时内可能出现，若休息后减轻、不影响走路，"
            "通常可先观察并适当降低强度。但若出现关节疼痛（不只是肌肉酸胀）、"
            "肿胀加重、走路变差、不稳感增加，则不属于正常反应，应暂停或降级训练并反馈教练。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="训练时有疼痛还能继续吗？",
        category="pain",
        tags=["疼痛", "训练强度", "停止条件"],
        priority=88,
        answer=(
            "轻微、可控的不适与明显疼痛不同。若疼痛在训练中明显增加、"
            "导致动作变形、练后走路受影响，或伴肿胀加重，应停止或明显降低强度，"
            "不要忍痛完成计划，并联系教练评估。以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="为什么我需要做单脚站立？",
        category="exercise",
        tags=["单脚站立", "平衡", "稳定性"],
        priority=70,
        answer=(
            "单脚站立用于恢复踝关节的稳定性、本体感觉和单脚控制能力，"
            "是重返跑跳与运动的重要基础。练习时可在安全环境下进行，"
            "若晃动大可先扶墙或缩短时间。以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="什么时候可以开始慢跑？",
        category="return_to_run",
        tags=["慢跑", "跑步", "阶段"],
        priority=82,
        answer=(
            "开始慢跑前建议先满足：无痛或接近无痛走路、基本活动度可接受、"
            "力量和单脚平衡较稳定。可从短时间、低速度、平地开始，"
            "练后观察疼痛与肿胀；若反应变差应退回步行与基础力量练习。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="训练后可以冰敷吗？",
        category="recovery",
        tags=["冰敷", "恢复", "肿胀"],
        priority=65,
        answer=(
            "训练后如有轻微不适，可在医生无禁忌的前提下短时间冷敷并观察反应。"
            "若肿胀明显加重、疼痛持续或局部红热，应停止训练并反馈教练，必要时就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="每天都要练吗？",
        category="training_rule",
        tags=["频率", "恢复", "训练安排"],
        priority=60,
        answer=(
            "康复训练不一定需要每天高强度练习。负荷与恢复需要平衡："
            "有些天以激活、步行、拉伸为主，有些天安排力量或平衡训练。"
            "若连续多天反应变差，应减量并联系教练调整安排。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="动作做不稳是不是说明不能进入下一阶段？",
        category="stage",
        tags=["阶段", "稳定性", "进阶"],
        priority=75,
        answer=(
            "明显不稳通常说明当前阶段的控制能力仍不足，应先巩固本阶段"
            "（如降低难度、增加辅助、延长练习时间），不宜急于进阶。"
            "若伴疼痛或肿胀加重，应暂停并反馈。以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="系统能不能判断我是不是韧带断了？",
        category="boundary",
        tags=["医学诊断", "韧带", "边界"],
        priority=95,
        answer=(
            "本系统不能进行医学诊断，也无法替代医生、康复师或影像检查来判断是否韧带损伤。"
            "若你担心韧带问题，或出现明显畸形、无法负重、麻木、剧烈疼痛等，请尽快线下就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="训练营建议能替代医生吗？",
        category="boundary",
        tags=["医生", "边界", "免责声明"],
        priority=94,
        answer=(
            "不能。训练营内容仅用于知识答疑与训练建议参考，"
            "不能替代医生、康复师的专业评估与治疗方案。如有疑问或症状加重，请咨询专业人员。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="肿胀和酸胀是一回事吗？",
        category="swelling",
        tags=["肿胀", "酸胀", "风险"],
        priority=86,
        answer=(
            "不是一回事。肌肉酸胀多见于训练后局部疲劳感，休息后常可减轻；"
            "关节肿胀（尤其持续或加重）更需要重视，可能提示负荷过高或炎症反应，"
            "应降低训练强度并观察，必要时反馈教练或就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
    _SeedFAQ(
        question="单脚站立时晃动很大怎么办？",
        category="exercise",
        tags=["单脚站立", "晃动", "降级"],
        priority=72,
        answer=(
            "可先降级：扶墙或扶椅、缩短单次时间、双脚交替过渡，"
            "待稳定后再减少辅助。若练习后疼痛或肿胀加重，应停止并反馈教练。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
    ),
]


def seed_faqs(*, update_existing: bool = True) -> tuple[int, int, int]:
    inserted = 0
    updated = 0
    skipped = 0
    now = _utc_now()

    with Session(get_engine()) as session:
        for item in _SEED_FAQS:
            existing = session.exec(select(FAQ).where(FAQ.question == item.question)).first()
            tags_json = json.dumps(item.tags, ensure_ascii=False)

            if existing is None:
                session.add(
                    FAQ(
                        question=item.question,
                        answer=item.answer,
                        question_embedding=None,
                        category=item.category,
                        tags=tags_json,
                        enabled=True,
                        priority=item.priority,
                        created_at=now,
                        updated_at=now,
                    )
                )
                inserted += 1
                continue

            if not update_existing:
                skipped += 1
                continue

            existing.answer = item.answer
            existing.category = item.category
            existing.tags = tags_json
            existing.enabled = True
            existing.priority = item.priority
            existing.updated_at = now
            session.add(existing)
            updated += 1

        session.commit()

    return inserted, updated, skipped


def _run_match_samples() -> None:
    samples: list[tuple[str, bool, str | None]] = [
        ("崴脚多久能打篮球？", True, "return_to_sport"),
        ("练完第二天只是有点酸，这正常吗？", True, "training_response"),
        ("肿胀和酸胀一样吗？", True, "swelling"),
        ("我是不是韧带断了？", True, "boundary"),
        ("今天晚上吃什么？", False, None),
    ]
    print("--- match_faq samples (threshold=0.8) ---")
    with Session(get_engine()) as session:
        for query, expect_match, expect_category in samples:
            result = match_faq(query, session, threshold=0.8)
            ok = result.matched == expect_match
            if expect_match:
                ok = ok and result.category == expect_category
            status = "ok" if ok else "FAIL"
            print(
                f"[{status}] query={query!r} matched={result.matched} "
                f"score={result.score:.3f} category={result.category} "
                f"question={result.question!r}"
            )


def main() -> None:
    inserted, updated, skipped = seed_faqs(update_existing=True)
    print(f"seed faq: inserted={inserted} updated={updated} skipped={skipped}")

    with Session(get_engine()) as session:
        total = len(session.exec(select(FAQ)).all())
    print(f"faq total={total}")

    _run_match_samples()


if __name__ == "__main__":
    main()
