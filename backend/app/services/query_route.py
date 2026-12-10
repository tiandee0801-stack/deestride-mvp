"""V1 intent routing for /api/ask — classify query type before rule execution."""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

from sqlmodel import Session

from backend.app.services.llm_provider import (
    INTENT_EXERCISE_HOWTO,
    INTENT_RETURN_TO_SPORT,
    INTENT_TODAY_TRAINING_CHECK,
    classify_answer_intent,
    classify_safe_fallback_topic,
)
from backend.app.services.risk_detector import RiskDetectionResult, detect_reported_risk

ROUTE_RISK_SYMPTOM = "risk_symptom"
ROUTE_NUTRITION = "nutrition"
ROUTE_PSYCHOLOGICAL = "psychological"
ROUTE_TRAINING = "training"
ROUTE_GENERAL_REHAB = "general_rehab"
ROUTE_SLEEP_RECOVERY = "sleep_recovery"
ROUTE_UNKNOWN = "unknown"

SUBROUTE_CURRENT_TRAINING_CHECK = "current_training_check"
SUBROUTE_EXERCISE_HOWTO = "exercise_howto"
SUBROUTE_RETURN_TO_SPORT = "return_to_sport"
SUBROUTE_FAQ_LIKE = "faq_like"
SUBROUTE_GENERAL_TRAINING = "general_training"

_INTERCEPT_ACTIONS = frozenset({"urgent_medical", "create_ticket", "reduce_training"})
_FORCE_INTERCEPT_LEVELS = frozenset({"high", "emergency"})

AskBoundary = Literal["medical_boundary", "coach_review", "posted_schedule"]

_ACTIVITY = (
    r"(?:训练|复训|锻炼|运动|跑步|跑跳|慢跑|起跳|落地|跳(?:绳|跃)?|打(?:篮球|球|比赛|全场)|参加比赛|"
    r"踢球|上场|重返|回场|负重|提踵|踩地|走路|骑车|加量|加练|进阶|练|"
    r"(?:多做|多加|少做|少练|加到|减到|改成|加|减)[0-9零一二两三四五六七八九十百]+(?:组|次|分钟))"
)
_READINESS_REQUEST = re.compile(
    rf"(?:能不能|能否|可不可以|是否可以|还能|可否).{{0,8}}{_ACTIVITY}|"
    rf"(?:能|可以|适合|要不要|该不该).{{0,8}}{_ACTIVITY}.{{0,8}}(?:吗|么|了[？?])"
)
_SHORT_READINESS_REQUEST = re.compile(
    rf"^(?:(?:我|现在|今天|目前))*.{{0,2}}(?:能|可以|适合).{{0,5}}{_ACTIVITY}了?[？?]?$"
)
_PERSONAL_ACTIVITY_REQUEST = re.compile(
    rf"(?:我|今天|现在|目前|这次|我的情况|按我的伤情).{{0,12}}"
    rf"(?:多久|什么时候|接下来|应该|该|要不要|怎么|如何|几组|几次|多少|能.{0,4}).{{0,10}}{_ACTIVITY}|"
    rf"(?:我|现在|今天).{{0,14}}{_ACTIVITY}.{{0,6}}(?:行不行|可以吗|可以么|合适吗|几组|几次|多少|怎么安排)|"
    r"(?:我|现在|今天).{0,8}(?:该)?(?:练|训练做)(?:什么|哪些)"
)
_PLAN_REQUEST = re.compile(
    r"(?:写|制定|制订|设计|生成|拟|定制|排|安排|给我|做).{0,12}"
    r"(?:训练|复训|康复|跑步|运动).{0,4}(?:计划|方案|课表|菜单|处方|安排)"
    r"|(?:按我|针对我|根据我|适合我).{0,14}(?:练什么|怎么练|训练|复训|康复)"
)
_POSTED_SCHEDULE_QUESTION = re.compile(
    r"(?:今天|今日).{0,8}(?:的?训练(?:计划|安排)|课表).{0,6}(?:是什么|有哪些|是什么内容|在哪|怎么看)|"
    r"(?:查看|查一下|看一下|看看).{0,6}(?:今天|今日).{0,5}(?:的?训练(?:计划|安排)|课表)|"
    r"(?:今天|今日).{0,6}(?:任务|课程|教练|营里|系统)?.{0,4}(?:已?安排|已?发布|已?布置)(?:了)?(?:什么|哪些|的训练)"
)
_NO_CLEARANCE = re.compile(
    r"(?:没|没有|尚未|未|还没)(?:有|获|取得|得到|拿到)?(?:医生|医师|主刀|医疗团队|医嘱)"
    r".{0,4}(?:同意|允许|许可|放行|批准|确认)|"
    r"(?:医生|医师|主刀|医疗团队|医嘱).{0,12}(?:不让|不许|禁止|暂缓|未允许|没说能|"
    r"没(?:有)?(?:同意|允许|批准|许可|放行|确认|说可以))|"
    rf"(?:医生|医师|主刀|医疗团队|医嘱).{{0,8}}(?:不能|不建议).{{0,6}}{_ACTIVITY}|"
    r"(?:没|还没|尚未|未)(?:有)?问过?(?:医生|医师|主刀)"
)
_POSTOPERATIVE = re.compile(r"术后|做完.{0,8}手术|手术.{0,6}(?:后|结束|做完)|刚做了.{0,8}手术")
_POSTOPERATIVE_PLAN = re.compile(
    rf"(?:怎么|如何|什么时候|多久|第几天|哪些|能不能|可以|能否|可以不可以).{{0,9}}{_ACTIVITY}|"
    rf"{_ACTIVITY}.{{0,8}}(?:安排|计划|方案|该怎么|怎么做|多久|几组|几次|多少)|"
    r"(?:康复|复训)(?:方案|计划|处方|该怎么做|怎么做)|怎么(?:康复|复健|恢复)|术后.{0,8}怎么办|"
    r"(?:穿|戴|用)(?:护踝|支具)"
)
_DIAGNOSIS_REQUEST = re.compile(
    r"(?:帮(?:助)?我|替我|给我|能(?:不能|否)?).{0,8}(?:确诊|诊断|鉴别诊断)|"
    r"(?:确诊|诊断).{0,6}(?:我的|我这|我[的这]?(?:脚|踝|小腿))|"
    r"(?:帮我|替我|给我).{0,6}(?:判断伤情|判断.{0,6}几级|看看.{0,6}是什么伤)|"
    r"(?:我的|我这|我[的这]?(?:脚|踝|脚踝|小腿)|我这样|这种情况|这[是个]).{0,10}"
    r"(?:诊断|什么伤|是怎么回事|伤了哪里|扭伤.{0,3}几级)|"
    r"(?:是不是|有没有|会不会|是否|算不算|像不像|可能是|能排除).{0,9}"
    r"(?:骨折|撕裂|脱位|断裂|断了|撞击|慢性.{0,2}不稳|韧带损伤|肌腱损伤|感染)|"
    r"(?:骨折|撕裂|脱位|断裂|韧带.{0,3}断了|慢性.{0,2}不稳)了?(?:吗|么)|"
    r"(?:我|这是).{0,8}(?:是不是|算不算|是不是有).{0,5}(?:扭伤|崴脚)"
)
_IMAGING = re.compile(r"核磁|磁共振|mri|x光|x线|ct(?:报告|片|检查)|影像|超声|b超|化验单|检查报告|片子")
_IMAGING_REQUEST = re.compile(
    r"解读|读(?:一下|下|报告|片)|(?:帮我|能不能|可以).{0,7}(?:看|判断)|"
    r"怎么看|看一下|看看|(?:报告|片子|影像).{0,8}(?:写|显示|提示|正常吗|有问题)|"
    r"我(?:的|做的|拍的).{0,8}(?:报告|核磁|磁共振|mri|x光|影像|ct|超声)"
)
_MEDICATION = re.compile(
    r"用药|药物|吃药|服药|止痛药|消炎药|布洛芬|双氯芬酸|对乙酰氨基酚|扶他林|药膏|膏药|处方药|这药|药片"
)
_MEDICATION_REQUEST = re.compile(
    r"怎么|如何|多久|多少|什么时候|剂量|可(?:以|不可以)|能不能|能否|该|要不要|几次|几片|"
    r"推荐|联合|一起|副作用|开点|开些|买点|买些|(?:能|可|该|要).{0,4}(?:吃|服|涂|用|贴)|"
    r"(?:开|吃|服|涂|擦|用|贴)(?:什么|哪种|哪款)药|(?:加|减|停|换)药"
)


def classify_ask_boundary(query: str) -> AskBoundary | None:
    """Identify individual decisions before any FAQ, retrieval, or generation."""
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", query).lower())
    readiness = bool(
        _READINESS_REQUEST.search(text)
        or _SHORT_READINESS_REQUEST.search(text)
        or _PERSONAL_ACTIVITY_REQUEST.search(text)
    )
    plan = bool(_PLAN_REQUEST.search(text))

    if (
        _NO_CLEARANCE.search(text)
        or _DIAGNOSIS_REQUEST.search(text)
        or (_IMAGING.search(text) and _IMAGING_REQUEST.search(text))
        or (_POSTOPERATIVE.search(text) and (readiness or plan or _POSTOPERATIVE_PLAN.search(text)))
        or (_MEDICATION.search(text) and _MEDICATION_REQUEST.search(text))
        or re.search(r"(?:开|吃|服|涂|擦|用|贴)(?:什么|哪种|哪款)药|(?:加|减|停|换)药", text)
    ):
        return "medical_boundary"
    if _POSTED_SCHEDULE_QUESTION.search(text) and not (readiness or plan):
        return "posted_schedule"
    if readiness or plan:
        return "coach_review"
    return None


_TRAINING_TOPIC_TOKENS: tuple[str, ...] = (
    "训练",
    "练",
    "锻炼",
    "动作",
    "怎么练",
    "如何练",
    "怎么做",
    "保护期",
    "灵活性",
    "活动度",
    "怎么安排",
    "肿胀正常",
    "能跑",
    "能跳",
    "打卡",
    "自测",
)

_CURRENT_TRAINING_CHECK_PATTERNS: tuple[str, ...] = (
    "今天可以训练吗",
    "今天能练吗",
    "今天还能练吗",
    "今天适合训练吗",
    "今天还要继续练",
    "我可以训练吗",
    "能不能训练",
    "能否训练",
    "还能训练吗",
    "现在疼还能练",
    "还能继续练",
    "还能继续吗",
    "当前这种情况还能",
    "训练后疼痛明显",
    "还能做训练",
    "还能练吗",
)

_FAQ_LIKE_PATTERNS: tuple[str, ...] = (
    "崴脚多久",
    "多久能走路",
    "多久能跑步",
    "多久能打球",
)

_IMPROVEMENT_SEMANTICS_PATTERNS: tuple[str, ...] = (
    "那是之前",
    "是之前",
    "以前那样",
    "现在好了",
    "恢复好了很多",
    "恢复得好了很多",
    "好多了",
    "现在不疼",
    "现在不肿",
    "已经改善",
    "已经恢复",
    "现在基本好了",
    "现在没事",
    "现在恢复得",
)


def should_intercept_risk(risk: RiskDetectionResult) -> bool:
    if not risk.matched:
        return False
    level = (risk.risk_level or "").lower()
    if level in _FORCE_INTERCEPT_LEVELS:
        return True
    return (risk.action or "") in _INTERCEPT_ACTIONS


def is_risk_symptom_query(query: str, session: Session) -> bool:
    """True when the query itself expresses an interceptable risk symptom."""
    return should_intercept_risk(detect_reported_risk(query, session))


def query_has_improvement_semantics(query: str) -> bool:
    """True when the learner indicates past symptoms have improved."""
    q = query.strip()
    if not q:
        return False
    return any(pattern in q for pattern in _IMPROVEMENT_SEMANTICS_PATTERNS)


def _is_current_training_check_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    intent = classify_answer_intent(q)
    if intent == INTENT_TODAY_TRAINING_CHECK:
        return True
    if any(pattern in q for pattern in _CURRENT_TRAINING_CHECK_PATTERNS):
        return True
    if ("今天" in q or "今日" in q or "现在" in q or "当前" in q) and any(
        token in q for token in ("训练", "练", "锻炼")
    ):
        if any(token in q for token in ("还能", "可以", "能否", "能不能", "适合")):
            return True
    return False


def classify_training_subroute(query: str) -> str:
    """Finer-grained training-route subtype for context-risk and answer policy."""
    q = query.strip()
    if not q:
        return SUBROUTE_GENERAL_TRAINING

    if _is_current_training_check_query(q):
        return SUBROUTE_CURRENT_TRAINING_CHECK

    if any(pattern in q for pattern in _FAQ_LIKE_PATTERNS):
        return SUBROUTE_FAQ_LIKE

    intent = classify_answer_intent(q)
    if intent == INTENT_RETURN_TO_SPORT:
        return SUBROUTE_RETURN_TO_SPORT
    if intent == INTENT_EXERCISE_HOWTO:
        return SUBROUTE_EXERCISE_HOWTO

    return SUBROUTE_GENERAL_TRAINING


def should_apply_context_risk(route: str, query: str) -> bool:
    """Context risk only for current training-safety checks without improvement semantics."""
    if route != ROUTE_TRAINING:
        return False
    if query_has_improvement_semantics(query):
        return False
    return classify_training_subroute(query) == SUBROUTE_CURRENT_TRAINING_CHECK


_GENERAL_REHAB_SCOPE_TOKENS: tuple[str, ...] = (
    "脚踝",
    "踝关节",
    "崴脚",
    "扭伤",
    "韧带",
    "肌腱",
    "骨折",
    "肿胀",
    "疼痛",
    "负重",
    "冰敷",
    "护踝",
    "步态",
    "平衡",
    "单脚",
    "跑跳",
    "篮球",
    "足球",
    "锻炼",
    "训练",
    "打卡",
    "活动度",
    "保护期",
    "康复",
    "跟腱",
    "足底",
    "关节",
    "落地",
    "受伤",
    "崴",
)


def _is_sleep_recovery_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    sleep_tokens = ("睡眠", "作息", "失眠", "睡不着", "熬夜", "没睡好")
    if not any(token in q for token in sleep_tokens):
        return False
    return any(
        token in q
        for token in ("恢复", "训练", "脚踝", "练", "疼痛", "肿胀", "影响")
    )


def _is_general_rehab_scope_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    if any(token in q for token in _GENERAL_REHAB_SCOPE_TOKENS):
        return True
    if any(pattern in q for pattern in ("是不是", "有没有", "能不能")) and any(
        word in q for word in ("韧带", "骨折", "诊断", "受伤", "崴")
    ):
        return True
    return False


def _is_training_topic_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    intent = classify_answer_intent(q)
    if intent in (
        INTENT_TODAY_TRAINING_CHECK,
        INTENT_RETURN_TO_SPORT,
        INTENT_EXERCISE_HOWTO,
    ):
        return True
    return any(token in q for token in _TRAINING_TOPIC_TOKENS)


def classify_query_route(
    query: str, session: Session, *, reported_risk: RiskDetectionResult | None = None
) -> str:
    """Classify learner query, checking current risk before topic routing."""
    q = query.strip()
    if not q:
        return ROUTE_GENERAL_REHAB

    if should_intercept_risk(reported_risk or detect_reported_risk(q, session)):
        return ROUTE_RISK_SYMPTOM

    topic = classify_safe_fallback_topic(q)
    if topic == "nutrition":
        return ROUTE_NUTRITION
    if topic == "psychological":
        return ROUTE_PSYCHOLOGICAL

    if _is_training_topic_query(q):
        return ROUTE_TRAINING

    if _is_sleep_recovery_query(q):
        return ROUTE_SLEEP_RECOVERY

    if _is_general_rehab_scope_query(q):
        return ROUTE_GENERAL_REHAB

    return ROUTE_UNKNOWN
