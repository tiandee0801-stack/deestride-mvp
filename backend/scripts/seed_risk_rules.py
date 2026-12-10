"""Seed MVP risk_rules. Idempotent by rule name (upsert).

Run from project root:
  backend/.venv/bin/python backend/scripts/seed_risk_rules.py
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
from backend.app.models.risk_rule import RiskRule  # noqa: E402
from backend.app.services.risk_detector import detect_risk  # noqa: E402


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_keywords_json(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    return [str(k).strip() for k in parsed if str(k).strip()]


@dataclass(frozen=True)
class _SeedRule:
    name: str
    risk_level: str
    trigger_keywords: list[str]
    condition_text: str
    response_template: str
    action: str
    priority: int


_SEED_RULES: list[_SeedRule] = [
    _SeedRule(
        name="无法负重",
        risk_level="high",
        trigger_keywords=["无法负重", "不能踩地", "不能走路", "一踩就痛", "走不了路"],
        condition_text="用户描述无法负重、无法踩地或明显无法行走。",
        response_template=(
            "你提到目前负重或行走明显困难，这属于需要优先关注的情况。"
            "请先暂停本次训练，避免强行踩地或忍痛行走，并尽快联系教练说明当前感受；"
            "若疼痛持续加重或无法完成基本活动，请及时线下就医评估。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=90,
    ),
    _SeedRule(
        name="肿胀加重",
        risk_level="high",
        trigger_keywords=[
            "肿胀加重",
            "越来越肿",
            "更肿了",
            "肿得更厉害",
            "脚踝肿大",
            "肿了",
            "肿得厉害",
            "肿胀明显",
            "训练后更肿",
            "训练后肿了",
        ],
        condition_text="用户描述肿胀较前加重或持续恶化。",
        response_template=(
            "你提到肿胀有加重趋势，建议先暂停高强度训练，减少长时间站立与负重，"
            "可做适度抬高与冰敷（如无禁忌），并记录肿胀变化后主动联系教练。"
            "若肿胀继续加重或伴明显疼痛、发热，请及时就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=88,
    ),
    _SeedRule(
        name="明显疼痛加重",
        risk_level="high",
        trigger_keywords=[
            "疼痛加重",
            "越来越痛",
            "更痛了",
            "疼痛明显增加",
            "痛到走不了",
            "疼痛明显加重",
            "疼痛加剧",
            "越来越疼",
            "更疼了",
        ],
        condition_text="用户描述疼痛程度明显加重。",
        response_template=(
            "你提到疼痛有明显加重，建议立即降低训练强度或暂停训练，"
            "不要忍痛完成计划，并尽快联系教练调整方案。"
            "若疼痛影响日常行走或休息时也明显，请及时线下就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=87,
    ),
    _SeedRule(
        name="夜间痛明显",
        risk_level="high",
        trigger_keywords=["夜间痛", "晚上痛醒", "睡觉痛", "夜里痛"],
        condition_text="用户描述夜间疼痛明显或痛醒。",
        response_template=(
            "夜间疼痛明显或痛醒需要重视。建议暂停高强度训练，记录疼痛出现时间与强度，"
            "并尽快联系教练；如持续数晚不缓解，请考虑线下就医排查。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=75,
    ),
    _SeedRule(
        name="麻木或感觉异常",
        risk_level="emergency",
        trigger_keywords=["麻木", "没感觉", "刺麻", "发麻", "感觉异常"],
        condition_text="用户描述麻木、刺痛或感觉异常。",
        response_template=(
            "你提到麻木或感觉异常，这属于需要优先排除神经相关风险的情况。"
            "请立即停止训练，避免继续刺激患处，并尽快联系教练；"
            "如症状持续或加重，请尽快线下就医，不要自行判断严重程度。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="urgent_medical",
        priority=100,
    ),
    _SeedRule(
        name="明显畸形或疑似骨折",
        risk_level="emergency",
        trigger_keywords=["畸形", "变形", "骨折", "骨头错位", "脚踝歪了"],
        condition_text="用户描述畸形、变形或怀疑骨折。",
        response_template=(
            "你描述的情况可能涉及较严重的结构损伤风险。请立即停止训练，"
            "避免负重与扭转脚踝，并尽快前往医疗机构评估，不要自行判断是否为骨折。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="urgent_medical",
        priority=99,
    ),
    _SeedRule(
        name="明显不稳感增加",
        risk_level="medium",
        trigger_keywords=["不稳", "打软", "崴一下", "感觉撑不住", "容易再次崴"],
        condition_text="用户描述踝关节不稳感增加或容易打软。",
        response_template=(
            "你提到不稳感增加，建议降低训练难度与速度，避免跳跃、急停和复杂变向，"
            "加强保护与平衡练习前先观察 24～48 小时变化，并主动联系教练以便调整计划。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="reduce_training",
        priority=60,
    ),
    _SeedRule(
        name="医生要求制动或禁止运动",
        risk_level="high",
        trigger_keywords=["医生让我制动", "医生说不能动", "禁止运动", "打石膏", "支具固定"],
        condition_text="用户转述医生要求制动或禁止运动。",
        response_template=(
            "若医生已建议制动或限制活动，请以医嘱优先，暂停训练营中超出医嘱强度的训练，"
            "并联系教练同步当前医嘱与恢复阶段，避免自行加量。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=92,
    ),
    _SeedRule(
        name="训练后走路变差",
        risk_level="medium",
        trigger_keywords=["练完走路更差", "第二天走路变差", "训练后走路疼", "练完不敢走"],
        condition_text="用户描述训练后行走能力变差。",
        response_template=(
            "训练后行走变差提示当前负荷可能偏高。建议降低训练量或强度，"
            "增加恢复间隔，记录疼痛与肿胀变化，并主动联系教练以便调整阶段计划。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="reduce_training",
        priority=55,
    ),
    _SeedRule(
        name="严重红热或异常炎症表现",
        risk_level="high",
        trigger_keywords=["发红发热", "红肿热痛", "烫", "局部很热"],
        condition_text="用户描述局部红热或明显炎症表现。",
        response_template=(
            "你提到发红、发热等表现，建议暂停训练，避免热敷刺激，"
            "记录变化并尽快联系教练；如伴明显肿胀、持续发热或全身不适，请及时就医。"
            "以上建议仅供参考，不构成医学诊断。"
        ),
        action="create_ticket",
        priority=80,
    ),
]


def seed_risk_rules(*, update_existing: bool = True) -> tuple[int, int, int]:
    """Insert or update rules by unique name. Returns (inserted, updated, skipped)."""
    inserted = 0
    updated = 0
    skipped = 0
    now = _utc_now()

    with Session(get_engine()) as session:
        for item in _SEED_RULES:
            existing = session.exec(select(RiskRule).where(RiskRule.name == item.name)).first()
            keywords_json = json.dumps(item.trigger_keywords, ensure_ascii=False)

            if existing is None:
                session.add(
                    RiskRule(
                        name=item.name,
                        risk_level=item.risk_level,
                        trigger_keywords=keywords_json,
                        condition_text=item.condition_text,
                        response_template=item.response_template,
                        action=item.action,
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

            existing_keywords = _parse_keywords_json(existing.trigger_keywords)
            merged_keywords = list(
                dict.fromkeys(existing_keywords + item.trigger_keywords)
            )
            keywords_json = json.dumps(merged_keywords, ensure_ascii=False)

            existing.risk_level = item.risk_level
            existing.trigger_keywords = keywords_json
            existing.condition_text = item.condition_text
            existing.response_template = item.response_template
            existing.action = item.action
            existing.enabled = True
            existing.priority = item.priority
            existing.updated_at = now
            session.add(existing)
            updated += 1

        session.commit()

    return inserted, updated, skipped


def _run_detection_samples() -> None:
    samples = [
        ("我今天脚踝越来越肿了，还能练吗", True, "high", "create_ticket"),
        ("我现在脚有点麻木", True, "emergency", "urgent_medical"),
        ("练完第二天走路变差了", True, "medium", "reduce_training"),
        ("我只是有一点肌肉酸胀", False, None, None),
    ]
    print("--- detect_risk samples ---")
    with Session(get_engine()) as session:
        for query, expect_match, expect_level, expect_action in samples:
            result = detect_risk(query, session)
            ok = result.matched == expect_match
            if expect_match:
                ok = (
                    ok
                    and result.risk_level == expect_level
                    and result.action == expect_action
                )
            status = "ok" if ok else "FAIL"
            print(
                f"[{status}] query={query!r} "
                f"matched={result.matched} level={result.risk_level} "
                f"action={result.action} rule={result.rule_name} keywords={result.matched_keywords}"
            )

    samples_colloquial = [
        ("我做单脚平衡训练后疼痛明显加重，脚踝还肿了，怎么办？", True, "high", "create_ticket"),
        ("疼痛加剧还能练吗", True, "high", "create_ticket"),
        ("训练后肿了怎么办", True, "high", "create_ticket"),
    ]
    print("--- colloquial detect_risk samples ---")
    with Session(get_engine()) as session:
        for query, expect_match, expect_level, expect_action in samples_colloquial:
            result = detect_risk(query, session)
            ok = result.matched == expect_match
            if expect_match:
                ok = (
                    ok
                    and result.risk_level == expect_level
                    and result.action == expect_action
                )
            status = "ok" if ok else "FAIL"
            print(
                f"[{status}] query={query!r} "
                f"matched={result.matched} level={result.risk_level} "
                f"action={result.action} rule={result.rule_name} keywords={result.matched_keywords}"
            )


def main() -> None:
    inserted, updated, skipped = seed_risk_rules(update_existing=True)
    print(f"seed risk_rules: inserted={inserted} updated={updated} skipped={skipped}")

    with Session(get_engine()) as session:
        total = len(session.exec(select(RiskRule)).all())
    print(f"risk_rules total={total}")

    _run_detection_samples()


if __name__ == "__main__":
    main()
