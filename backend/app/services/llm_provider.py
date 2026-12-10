"""LLM provider abstraction for AnkleTraining /api/ask.

DeepSeek has two distinct use cases (architecture boundaries):

1. rag_bounded_generation — RAG hit (eligible chunks present).
   Entry: generate_rag_answer() → _generate_rag_bounded_with_deepseek().
   Wired in ask.py today when retrieval passes min score.

2. safe_llm_fallback — RAG miss, nutrition/diet topics, or low-relevance general_rag.
   Entry: generate_safe_llm_fallback() → _generate_safe_fallback_with_deepseek().
   Available to evaluation tooling. Learner Ask uses deterministic fallback text on misses.

Default LLM_PROVIDER=template: both paths return template answers, no external calls.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional

_TEMPLATE_PROVIDER = "template"
_DEEPSEEK_PROVIDER = "deepseek"
_RESERVED_PROVIDERS = frozenset({"xunfei_medical", "aliyun"})

_DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
_DEFAULT_DEEPSEEK_MODEL = "deepseek-v4-pro"
_DEFAULT_TIMEOUT_SECONDS = 30
_DISCLAIMER = "以上建议仅供参考，不构成医学诊断。"

_META_LINE_PATTERNS: tuple[str, ...] = (
    r"用途[：:].*测试",
    r"本文档内容仅用于系统测试",
    r"RAG 命中与下架效果",
    r"恢复前删除后不应被 RAG 命中",
    r"恢复后应重新被 RAG 命中",
    r"不替代医生、康复师或线下检查",
)

_FORBIDDEN_ANSWER_PATTERNS: tuple[str, ...] = (
    r"^根据训练营知识库[，,].*$",
    r"^根据资料[，,].*$",
    r"^以下是和(?:你|您)问题最相关的内容[：:].*$",
    r"^#\d+\s+.*$",
    r"^>\s*用途[：:].*$",
    r"^>\s*注意：本文档内容仅用于系统测试.*$",
    r"^用途[：:].*测试.*$",
    r"^本文档内容仅用于系统测试.*$",
    r"^RAG 命中与下架效果.*$",
)

_INTERNAL_LEAK_PATTERNS: tuple[str, ...] = (
    r"chunk[_\s-]?id[：:\s=]*\d+",
    r"doc[_\s-]?id[：:\s=]*\d+",
    r"ticket[_\s-]?id[：:\s=]*\d+",
    r"log[_\s-]?id[：:\s=]*\d+",
    r"matched_chunk_ids?[：:\s=]*\[?\d+",
    r"工单编号[：:\s]*\d+",
    r"根据\s*chunk\s*#?\d+",
    r"根据\s*文档\s*#?\d+",
    r'"chunk_id"\s*:\s*\d+',
    r'"doc_id"\s*:\s*\d+',
    r'"ticket_id"\s*:\s*\d+',
    r'"log_id"\s*:\s*\d+',
    r"chunk\s*#\d+",
)

_MIN_LEARNER_ANSWER_CHARS = 24

_DEFAULT_SAFETY_LINE = (
    "训练时如果出现疼痛明显、肿胀加重、站立不稳或无法负重，应立即停止，并反馈教练。"
)

INTENT_EXERCISE_HOWTO = "exercise_howto"
INTENT_RETURN_TO_SPORT = "return_to_sport"
INTENT_TODAY_TRAINING_CHECK = "today_training_check"
INTENT_GENERAL_RAG = "general_rag"

GENERAL_RAG_MIN_SCORE = 0.65

_NUTRITION_TOPIC_TOKENS: tuple[str, ...] = (
    "吃什么",
    "饮食",
    "营养",
    "蛋白",
    "补剂",
    "维生素",
    "钙",
    "胶原蛋白",
    "消炎食物",
    "恢复吃",
    "忌口",
    "喝什么",
)

_OBJECTIVE_RETURN_TO_SPORT_GUARD: tuple[str, ...] = (
    "恢复跑跳",
    "恢复跑步",
    "恢复跑",
    "恢复跳",
    "什么时候可以跑",
    "什么时候可以跳",
    "跑跳",
)

_PSYCHOLOGICAL_TOPIC_PATTERNS: tuple[str, ...] = (
    "什么时候可以好",
    "什么时候能好",
    "什么时候会好",
    "怎么还不好",
    "怎么一直不好",
    "为什么还不好",
    "为什么恢复这么慢",
    "为什么我还在这个阶段",
    "为什么还在基础恢复期",
    "一直在这个阶段",
    "恢复太慢",
    "恢复好慢",
    "我是不是恢复得太慢",
    "什么时候能重返赛场",
    "什么时候能回赛场",
    "什么时候能上场",
    "什么时候可以重返赛场",
    "能不能回到以前",
    "还能回到以前",
    "还能不能比赛",
    "回到以前的水平",
    "回到以前水平",
    "焦虑",
    "着急",
    "沮丧",
    "崩溃",
    "害怕恢复不好",
)

_PSYCHOLOGICAL_TOPIC_TOKENS: tuple[str, ...] = (
    "重返赛场",
    "回赛场",
    "重返球场",
    "回到赛场",
)

_DISPLAY_MARKER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"__verify_[a-z_]+__", re.IGNORECASE),
    re.compile(r"__eval_[a-z_]+__", re.IGNORECASE),
    re.compile(r"\beval_seed\b", re.IGNORECASE),
    re.compile(r"\btest_seed\b", re.IGNORECASE),
    re.compile(r"\bdebug\b", re.IGNORECASE),
)

_FALLBACK_ANSWER_TEMPLATE = (
    "抱歉，我暂时无法从训练营知识库中找到与你问题直接相关的内容。"
    "你可以换一种说法提问，或联系教练获取帮助。"
    f"\n\n{_DISCLAIMER}"
)

_NUTRITION_FALLBACK_ANSWER = (
    "可以从这几类入手：\n\n"
    "1. 优质蛋白\n"
    "鸡蛋、鱼、瘦肉、豆制品等，帮助训练后的组织修复与训练适应。\n\n"
    "2. 蔬菜水果\n"
    "补充维生素、矿物质和抗氧化营养，但不要迷信单一「消炎食物」。\n\n"
    "3. 全谷物和充足水分\n"
    "保证恢复期能量供应，避免因为节食影响训练恢复。\n\n"
    "注意：\n"
    "- 不建议靠补剂替代正常饮食。\n"
    "- 不给具体补剂剂量。\n"
    "- 不承诺某种食物具有治疗效果。\n"
    "- 如有基础疾病、过敏或特殊饮食限制，请咨询医生或营养师。"
    f"\n\n{_DISCLAIMER}"
)

_PSYCHOLOGICAL_FALLBACK_ANSWER = (
    "先别急着给自己贴「恢复失败」的标签。康复过程中出现焦虑、着急或挫败感很常见。\n\n"
    "你可以先看 3 个短周期指标：\n\n"
    "1. 疼痛\n"
    "是否比上周更可控，训练后有没有明显上升。\n\n"
    "2. 肿胀\n"
    "是否反复加重，是否影响日常走路。\n\n"
    "3. 稳定性和完成度\n"
    "站立、行走和训练完成度是否比之前更稳定。\n\n"
    "接下来建议：\n"
    "- 和教练确认当前阶段是否需要调整。\n"
    "- 先盯住本周目标，不要只盯最终回归时间。\n"
    "- 重返赛场通常需要循序渐进，不能一步到位。\n"
    "- 如果焦虑、沮丧持续影响睡眠、生活或训练配合，可以考虑寻求专业心理支持。\n"
    "以上是一般性心理支持建议，不能替代医生、康复师或心理咨询师的评估。"
    f"\n\n{_DISCLAIMER}"
)

_TRAINING_FALLBACK_ANSWER = (
    "基于一般康复原则，保护期与恢复期的训练安排可以遵循「循序渐进、低强度优先」：\n\n"
    "1. 活动度与基础稳定性\n"
    "先做无痛范围内的踝关节活动度练习，再配合短时间的单脚站立或平衡控制，"
    "每次 10～15 分钟，避免突然增加跑跳负荷。\n\n"
    "2. 疼痛与肿胀观察\n"
    "训练后疼痛不应明显上升，肿胀不应持续加重；若出现上述情况，应减少训练量并主动联系教练。\n\n"
    "3. 与教练确认阶段\n"
    "具体动作、组数和频率需要结合你当前阶段、最近打卡和训练反馈，由教练评估后再调整。\n\n"
    "注意：以上为一般训练安排原则，不能替代教练的个体化方案。"
    f"\n\n{_DISCLAIMER}"
)

_UNKNOWN_RELATED_FALLBACK_ANSWER = (
    "睡眠不好确实可能影响脚踝训练后的恢复状态。睡眠不足时，身体修复效率、"
    "疼痛耐受、训练专注度和动作控制都可能下降。\n\n"
    "今天可以把训练强度适当放低，优先完成轻量活动度、温和拉伸或教练安排的基础动作，"
    "不建议硬扛高强度训练。同时注意补水、规律饮食，今晚尽量提前休息。\n\n"
    "如果同时出现疼痛明显加重、肿胀加重或无法负重，请主动联系教练或及时就医。"
    f"\n\n{_DISCLAIMER}"
)

_UNKNOWN_OUT_OF_SCOPE_FALLBACK_ANSWER = (
    "抱歉，我是踝关节康复训练营的AI助手，主要围绕脚踝损伤后的恢复、训练安排、"
    "运动恢复、体能训练等常见疑虑提供问答支持。\n\n"
    "英语学习计划更适合用通用 AI 助手来做，比如 DeepSeek、豆包、通义千问这类工具，"
    "你可以告诉它你的英语基础、目标和每天可用时间，让它帮你生成计划。\n\n"
    "如果你在脚踝训练恢复期间需要了解休息、营养、训练节奏或疼痛肿胀变化，"
    "我可以继续帮你一起梳理。"
    f"\n\n{_DISCLAIMER}"
)

_SLEEP_RECOVERY_FALLBACK_ANSWER = _UNKNOWN_RELATED_FALLBACK_ANSWER

_EXERCISE_NAME_HINTS: tuple[str, ...] = (
    "Zug Trunk 核心稳定训练",
    "Zug Trunk 进阶抗旋训练",
    "核心稳定训练",
    "核心抗旋训练",
    "单脚平衡训练",
    "单脚站立",
    "弹力带外翻训练",
    "紫色弹力带训练",
    "台阶下放控制训练",
    "Zug Trunk",
)

_HOWTO_TOKENS: tuple[str, ...] = ("怎么练", "该如何练", "如何练", "怎么做", "该如何做", "做法")

_TODAY_TRAINING_PATTERNS: tuple[str, ...] = (
    "今天可以训练吗",
    "今天能练吗",
    "今天还能练吗",
    "今天适合训练吗",
    "我可以训练吗",
    "能不能训练",
    "能否训练",
    "还能训练吗",
)

_RETURN_TO_SPORT_TOKENS: tuple[str, ...] = (
    "恢复跑跳",
    "什么时候可以跑",
    "什么时候可以跳",
    "恢复跑步",
    "恢复跑",
    "恢复跳",
    "跑跳",
    "跑步",
    "重返",
    "打篮球",
    "打球",
)

# --- rag_bounded_generation: RAG hit, bounded by selected chunks + intent policy ---
_RAG_BOUNDED_SYSTEM_PROMPT = (
    "【模式：rag_bounded_generation】"
    "你是踝关节康复训练营的问答助手，面向学员解释资料中与问题直接相关的一般知识。"
    "只基于下方提供的已筛选知识片段回答。禁止推断个人诊断、解释个人医疗报告、给出用药或术后安排。"
    "不得为个人开训练计划、给训练许可或从阶段和既往反馈推断用户可以开始、加量或恢复运动。"
    "你不能判断风险等级；风险等级已由后端 risk_rules 决定，本模式不能绕过 risk_rules。"
    "本模式不能替代 FAQ direct；若问题应由 FAQ 回答，你不应在此生成。"
    "若你的输入已进入 RAG 生成阶段，说明未被 high/emergency 风险规则拦截；"
    "你只能在安全边界内给出一般训练建议，不要声称已创建工单或已触发紧急风险。"
    "不要输出、引用、编造 chunk id、doc id、ticket id、log id、工单编号或任何内部数据库编号。"
    "不要说「根据 chunk 56」「根据文档 3」「工单已创建，编号是」等内部引用。"
    "不要复述或堆砌原文，不要输出 Markdown 标题（如 #1、##）。"
    "不要输出「根据训练营知识库」「根据资料」「相关内容如下」等套话，也不要输出测试元信息"
    "（用途/系统测试/RAG 命中等）。来源由前端单独展示，正文不要重复说明来源。"
    "不要混入未选中的其它知识片段内容。"
    "不要输出「阶段1：基础恢复期」等从知识片段生硬照搬的孤立阶段标题，除非用户明确询问阶段说明。"
    "对「怎么练」类问题，优先使用：适合阶段/目的说明 →「你可以这样练：」→ 3～5 条步骤 → 安全提醒；"
    "只回答用户问到的那个训练，不要混入不相关训练。"
    "对跑跳或重返运动的通用问题，仅解释资料中的评估维度与适用范围，并提醒个人情况由专业人员复核。"
    "对「今天可以训练吗」类问题，若缺少学员当前阶段/今日计划/最近反馈，"
    "必须先说明需要结合这些信息判断，再给自查清单，不要假装知道今日训练安排。"
    "回答 2～6 句或 3～5 条步骤即可。"
    f"回答末尾须包含：{_DISCLAIMER}"
)

# --- safe_llm_fallback: RAG miss / nutrition / low-relevance general questions ---
_SAFE_FALLBACK_SYSTEM_PROMPT = (
    "【模式：safe_llm_fallback】"
    "你是踝关节康复训练营的问答助手。"
    "当前问题未命中训练营知识库，你只能基于一般康复原则回答，不能引用或编造知识库内容。"
    "不要说「根据训练营知识库」「根据资料」或暗示答案来自知识库检索。"
    "你不能判断风险等级；风险等级已由后端 risk_rules 决定，本模式不能绕过 risk_rules。"
    "你不能假装知道学员当前康复阶段、今日训练安排、最近打卡反馈或个人病史。"
    "不能做医学诊断，不能给出确定性康复承诺（如「你一定会好」「现在可以跑跳」）。"
    "对营养/饮食/补剂类问题：只能给一般恢复饮食原则（优质蛋白、蔬果、全谷物、水分、规律进餐），"
    "不能给药物建议、补剂剂量处方，不能承诺某食物能治疗韧带损伤，不能替代医生或营养师建议。"
    "对康复心理/焦虑/恢复进度类问题：可以认可焦虑与挫败感，说明恢复节奏因人而异、会有波动，"
    "建议关注疼痛、肿胀、稳定性、训练完成度等短周期目标，并与教练确认是否调整训练；"
    "不能承诺具体恢复日期，不能说「一定会好」「一定能重返赛场」，不能做心理疾病诊断，"
    "不能因焦虑建议加量训练，不能替代医生、康复师或心理咨询师。"
    "回答须表达为「基于一般康复原则」的谨慎建议，并提醒结合教练评估。"
    "若问题中出现疼痛加重、明显肿胀、麻木、无法负重等风险表达，"
    "只能建议立即停止训练并联系教练或就医，不能继续给训练建议。"
    "回答 2～6 句即可，简洁自然。"
    f"回答末尾须包含：{_DISCLAIMER}"
)


@dataclass
class LLMGenerationResult:
    answer: str
    provider: str
    used_llm: bool
    fallback_used: bool
    error_message: Optional[str] = None


def _read_provider_name() -> str:
    raw = os.getenv("LLM_PROVIDER", "template")
    if raw is None or not str(raw).strip():
        return _TEMPLATE_PROVIDER
    return str(raw).strip().lower()


def _read_env_str(name: str, default: str = "") -> str:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = str(raw).strip()
    return value if value else default


def _read_timeout_seconds() -> float:
    raw = os.getenv("LLM_TIMEOUT_SECONDS", str(_DEFAULT_TIMEOUT_SECONDS))
    try:
        timeout = float(raw)
    except (TypeError, ValueError):
        return float(_DEFAULT_TIMEOUT_SECONDS)
    return timeout if timeout > 0 else float(_DEFAULT_TIMEOUT_SECONDS)


def _template_result(fallback_answer: str) -> LLMGenerationResult:
    return LLMGenerationResult(
        answer=sanitize_rag_answer(fallback_answer),
        provider=_TEMPLATE_PROVIDER,
        used_llm=False,
        fallback_used=True,
        error_message=None,
    )


def _fallback_result(
    fallback_answer: str,
    *,
    provider: str,
    error_message: str,
) -> LLMGenerationResult:
    return LLMGenerationResult(
        answer=sanitize_rag_answer(fallback_answer),
        provider=provider,
        used_llm=False,
        fallback_used=True,
        error_message=error_message,
    )


def _chunk_topic(item: Any) -> str:
    section = str(getattr(item, "section_title", None) or "").strip()
    title = str(getattr(item, "title", None) or "").strip()
    if section and section not in {"知识片段", "未命名文档"}:
        return section
    return title or "该训练"


def _is_meta_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith(">"):
        return True
    return any(re.search(pattern, stripped) for pattern in _META_LINE_PATTERNS)


def clean_chunk_text(text: str) -> str:
    """Remove markdown headings, blockquotes, and test metadata from chunk text."""
    cleaned_lines: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line or _is_meta_line(line):
            continue
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = line.replace("**", "")
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^#\d+\s*", "", line)
        line = re.sub(r"^chunk\s*#\s*\d+\s*", "", line, flags=re.IGNORECASE)
        if line:
            cleaned_lines.append(line)

    collapsed = "\n".join(cleaned_lines)
    collapsed = re.sub(r"\n{3,}", "\n\n", collapsed).strip()
    return collapsed


def sanitize_assistant_answer_text(answer: str) -> str:
    """Strip raw Markdown symbols for learner-facing assistant text."""
    text = (answer or "").strip()
    if not text:
        return ""

    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = text.replace("**", "")
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)

    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        bullet = re.match(r"^[*•]\s+(.+)", stripped)
        if bullet:
            cleaned_lines.append(f"- {bullet.group(1).strip()}")
            continue
        cleaned_lines.append(stripped)

    text = "\n".join(cleaned_lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def sanitize_rag_answer(answer: str) -> str:
    text = sanitize_assistant_answer_text(answer)
    for pattern in _FORBIDDEN_ANSWER_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.MULTILINE)
    for pattern in _INTERNAL_LEAK_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def _finalize_learner_answer(answer: str, fallback_answer: str) -> str:
    """Sanitize LLM output; fall back to template if too short or empty after cleaning."""
    cleaned = sanitize_rag_answer(answer)
    body = cleaned.replace(_DISCLAIMER, "").strip()
    if len(body) < _MIN_LEARNER_ANSWER_CHARS:
        return sanitize_rag_answer(fallback_answer)
    return cleaned


def _parse_training_sections(text: str) -> tuple[str, list[str], str]:
    intro = ""
    steps: list[str] = []
    notes = ""
    steps_block = ""

    if re.search(r"推荐做法[：:]", text):
        before, after = re.split(r"推荐做法[：:]\s*", text, maxsplit=1)
        intro = before.strip()
        remainder = after
    else:
        remainder = text

    if re.search(r"注意事项[：:]", remainder):
        steps_block, notes = re.split(r"注意事项[：:]\s*", remainder, maxsplit=1)
        notes = notes.strip()
    else:
        steps_block = remainder

    for line in steps_block.splitlines():
        match = re.match(r"^\s*\d+[.、．)\)]\s*(.+)", line.strip())
        if match:
            step = match.group(1).strip()
            if step:
                steps.append(step)

    if intro:
        intro = intro.split("\n\n")[0].strip()
    return intro, steps, notes


def sanitize_learner_display_text(text: str) -> str:
    """Remove verify/eval/debug markers from learner-facing context snippets."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    for pattern in _DISPLAY_MARKER_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _is_objective_return_to_sport_query(query: str) -> bool:
    """Objective return-to-sport conditions; keep on return_to_sport / RAG path."""
    q = query.strip()
    if not q:
        return False
    return any(token in q for token in _OBJECTIVE_RETURN_TO_SPORT_GUARD)


def _is_psychological_topic_query(query: str) -> bool:
    q = query.strip()
    if not q or _is_objective_return_to_sport_query(q):
        return False
    if any(pattern in q for pattern in _PSYCHOLOGICAL_TOPIC_PATTERNS):
        return True
    return any(token in q for token in _PSYCHOLOGICAL_TOPIC_TOKENS)


def classify_safe_fallback_topic(query: str) -> str | None:
    """Return nutrition / psychological when query should bypass sparse RAG."""
    q = query.strip()
    if not q or _is_objective_return_to_sport_query(q):
        return None
    if any(token in q for token in _NUTRITION_TOPIC_TOKENS):
        return "nutrition"
    if _is_psychological_topic_query(q):
        return "psychological"
    return None


def is_safe_fallback_preferred_query(query: str) -> bool:
    """True when nutrition/diet or psychological topics should use safe_llm_fallback."""
    return classify_safe_fallback_topic(query) is not None


def _is_unknown_out_of_scope_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    out_of_scope_tokens = (
        "英语",
        "曼联",
        "比赛几点",
        "学习计划",
        "股票",
        "编程",
        "天气",
    )
    return any(token in q for token in out_of_scope_tokens)


def build_safe_fallback_template_answer(query: str, *, route: str | None = None) -> str:
    """Template answer for safe_llm_fallback; topic-specific safe copy when applicable."""
    topic = classify_safe_fallback_topic(query)
    if topic == "nutrition":
        return sanitize_rag_answer(_NUTRITION_FALLBACK_ANSWER)
    if topic == "psychological":
        return sanitize_rag_answer(_PSYCHOLOGICAL_FALLBACK_ANSWER)
    if route == "training":
        return sanitize_rag_answer(_TRAINING_FALLBACK_ANSWER)
    if route == "sleep_recovery":
        return sanitize_rag_answer(_SLEEP_RECOVERY_FALLBACK_ANSWER)
    if route == "unknown":
        if _is_unknown_out_of_scope_query(query):
            return sanitize_rag_answer(_UNKNOWN_OUT_OF_SCOPE_FALLBACK_ANSWER)
        return sanitize_rag_answer(_UNKNOWN_OUT_OF_SCOPE_FALLBACK_ANSWER)
    return sanitize_rag_answer(_FALLBACK_ANSWER_TEMPLATE)


_FAQ_RICH_ANSWER_MIN_CHARS = 180

_BASKETBALL_FAQ_ENRICHED_ANSWER = (
    "能不能打篮球不能只看过去了多久，更要看脚踝现在是否具备回到对抗运动的条件。"
    "一般来说，需要先满足几个标准：日常走路基本无痛，肿胀基本稳定或明显减轻，"
    "踝关节活动度接近正常，能完成基础力量和平衡训练，"
    "并且跑、跳、急停、变向时没有明显疼痛或不稳感。\n\n"
    "篮球属于对脚踝要求比较高的运动，不建议在还疼、还肿或稳定性不足时直接回场。"
    "可以先从走路、慢跑、低强度跳跃、变向练习逐步过渡，"
    "再由教练根据你的训练表现确认是否适合恢复篮球。\n\n"
    "如果训练后出现疼痛明显加重、肿胀加重或不敢落地，"
    "就先暂停高强度运动，并主动联系教练或及时就医。"
    f"\n\n{_DISCLAIMER}"
)


def _is_basketball_return_faq_query(
    query: str,
    *,
    category: str | None = None,
    tags: list[str] | None = None,
) -> bool:
    q = query.strip()
    tag_list = tags or []
    if category == "return_to_sport":
        return True
    if any(token in q for token in ("打篮球", "打球", "篮球")):
        return True
    return any(token in tag_list for token in ("篮球", "重返运动", "跑跳"))


def enrich_faq_direct_answer(
    query: str,
    faq_answer: str,
    *,
    category: str | None = None,
    tags: list[str] | None = None,
) -> str:
    """Expand short FAQ hits into richer assistant-style answers."""
    body = faq_answer.replace(_DISCLAIMER, "").strip()
    if _is_basketball_return_faq_query(query, category=category, tags=tags):
        if len(body) < _FAQ_RICH_ANSWER_MIN_CHARS:
            return sanitize_rag_answer(_BASKETBALL_FAQ_ENRICHED_ANSWER)
    if len(body) < 120:
        expanded = (
            f"{body}\n\n"
            "建议结合当前疼痛、肿胀、力量、平衡和训练表现观察变化，"
            "并由教练确认后再调整训练安排或恢复运动强度。"
            f"\n\n{_DISCLAIMER}"
        )
        return sanitize_rag_answer(expanded)
    return sanitize_rag_answer(faq_answer)


def classify_answer_intent(query: str) -> str:
    """Lightweight intent routing for learner-facing RAG answers."""
    q = query.strip()
    if not q:
        return INTENT_GENERAL_RAG

    if any(pattern in q for pattern in _TODAY_TRAINING_PATTERNS) or (
        ("今天" in q or "今日" in q) and any(token in q for token in ("训练", "练", "锻炼"))
    ):
        return INTENT_TODAY_TRAINING_CHECK

    if any(token in q for token in _RETURN_TO_SPORT_TOKENS):
        return INTENT_RETURN_TO_SPORT

    if any(token in q for token in _HOWTO_TOKENS):
        return INTENT_EXERCISE_HOWTO

    if any(name in q for name in _EXERCISE_NAME_HINTS):
        return INTENT_EXERCISE_HOWTO

    return INTENT_GENERAL_RAG


def _extract_exercise_terms(query: str) -> list[str]:
    terms: list[str] = []
    for name in sorted(_EXERCISE_NAME_HINTS, key=len, reverse=True):
        if name in query and name not in terms:
            terms.append(name)
    return terms


def _exercise_term_score(item: Any, term: str) -> int:
    topic = _chunk_topic(item)
    text = clean_chunk_text(str(getattr(item, "chunk_text", "") or ""))
    score = 0
    if term in topic:
        score += 100
    if term in text:
        score += 40
    if term.endswith("训练") and term[:-2] in topic:
        score += 20
    for other in _EXERCISE_NAME_HINTS:
        if other == term or term in other or other in term:
            continue
        if other in topic and other not in term:
            score -= 60
    return score


def select_chunks_for_intent(query: str, intent: str, chunks: list[Any]) -> list[Any]:
    if not chunks:
        return []

    if intent == INTENT_TODAY_TRAINING_CHECK:
        return []

    if intent == INTENT_RETURN_TO_SPORT:
        ranked: list[tuple[float, Any]] = []
        for item in chunks:
            topic = _chunk_topic(item)
            text = clean_chunk_text(str(getattr(item, "chunk_text", "") or ""))
            bonus = float(getattr(item, "score", 0) or 0)
            if any(token in text or token in topic for token in ("跑跳", "慢跑", "恢复", "重返", "阶段3")):
                bonus += 1.5
            if re.search(r"阶段1[：:]", text) and "跑跳" not in text:
                bonus -= 2.0
            ranked.append((bonus, item))
        ranked.sort(key=lambda row: row[0], reverse=True)
        return [ranked[0][1]] if ranked and ranked[0][0] > 0 else []

    if intent == INTENT_EXERCISE_HOWTO:
        terms = _extract_exercise_terms(query)
        if terms:
            best_item: Any | None = None
            best_score = -10_000
            for item in chunks:
                item_score = max(_exercise_term_score(item, term) for term in terms)
                item_score += float(getattr(item, "score", 0) or 0) * 0.1
                if item_score > best_score:
                    best_score = item_score
                    best_item = item
            if best_item is not None and best_score > 0:
                return [best_item]
        return [chunks[0]]

    return [chunks[0]]


def _build_exercise_howto_answer(item: Any, cleaned: str) -> str:
    topic = _chunk_topic(item)
    intro, steps, notes = _parse_training_sections(cleaned)
    parts: list[str] = []

    if intro:
        parts.append(intro)
    else:
        parts.append(
            f"{topic}适合在教练评估后的对应康复阶段进行，主要帮助你提升动作控制能力和训练安全性。"
        )

    if steps:
        parts.append("")
        parts.append("你可以这样练：")
        for index, step in enumerate(steps[:5], start=1):
            parts.append(f"{index}. {step}")

    if notes:
        parts.append("")
        parts.append(f"注意事项：\n{notes}")
    else:
        parts.append("")
        parts.append(f"注意事项：\n{_DEFAULT_SAFETY_LINE}")

    parts.append("")
    parts.append(_DISCLAIMER)
    return sanitize_rag_answer("\n".join(parts))


def _is_early_recovery_stage(stage: str | None) -> bool:
    if not stage:
        return False
    normalized = stage.strip().lower()
    return any(marker in stage or marker in normalized for marker in _EARLY_STAGE_MARKERS)


_EARLY_STAGE_MARKERS: tuple[str, ...] = (
    "基础恢复",
    "早期",
    "阶段1",
    "recover",
    "恢复初期",
)


def _swelling_is_worsening(value: str | None) -> bool:
    if not value:
        return False
    normalized = str(value).strip().lower()
    return normalized in {"worse", "increased", "加重", "恶化", "更明显"}


def _instability_is_concerning(value: str | None) -> bool:
    if not value:
        return False
    normalized = str(value).strip().lower()
    if normalized in {"", "none", "无", "稳定", "stable", "稳定性尚可"}:
        return False
    if "稳定" in normalized and "尚可" in normalized:
        return False
    return True


def _format_learner_context_summary(learner_context: dict[str, Any] | None) -> str:
    """Sanitized learner context summary for prompts; no user_id or internal ids."""
    if not learner_context or not learner_context.get("context_available"):
        return "（学员上下文不可用）"

    lines: list[str] = []
    dossier = learner_context.get("dossier_summary")
    if isinstance(dossier, dict):
        clearance = {True: "已记录许可", False: "已记录暂缓", None: "待确认"}
        lines.append(f"训练许可记录：{clearance[dossier.get('training_clearance')]}")
        if dossier.get("has_recorded_restrictions"):
            lines.append("学员档案有训练限制；仅使用教练已确认的适用任务信息。")
    stage = learner_context.get("current_stage")
    if stage:
        lines.append(f"当前康复阶段：{stage}")
    training_day = learner_context.get("training_day")
    if training_day is not None:
        lines.append(f"训练日：第 {training_day} 天")

    checkin = learner_context.get("latest_checkin") or {}
    if checkin:
        pain = checkin.get("pain_score")
        if pain is not None:
            lines.append(f"最近打卡疼痛评分：{pain}")
        note = sanitize_learner_display_text(str(checkin.get("note") or ""))
        if note:
            lines.append(f"最近打卡备注：{note}")

    training_log = learner_context.get("latest_training_log") or {}
    if training_log:
        pain_before = training_log.get("pain_before")
        pain_after = training_log.get("pain_after")
        if pain_before is not None or pain_after is not None:
            lines.append(f"最近训练疼痛变化：{pain_before} -> {pain_after}")
        swelling = training_log.get("swelling_change")
        if swelling:
            lines.append(f"最近训练肿胀变化：{swelling}")
        instability = training_log.get("instability_status")
        if instability:
            lines.append(f"最近训练稳定性：{instability}")

    coach = learner_context.get("latest_coach_reply") or {}
    if coach:
        content = sanitize_learner_display_text(str(coach.get("content") or ""))
        if content:
            lines.append(f"最近教练反馈：{content}")

    if not learner_context.get("today_plan_available"):
        lines.append(str(learner_context.get("today_plan_summary") or _TODAY_PLAN_UNAVAILABLE_SUMMARY))

    stage_content = learner_context.get("stage_training_content") or []
    if stage_content:
        titles = [str(item.get("title") or "").strip() for item in stage_content[:3]]
        titles = [title for title in titles if title]
        if titles:
            lines.append(
                "当前阶段训练内容参考（不是今日计划）：" + "、".join(titles)
            )

    return "\n".join(lines) if lines else "（学员上下文信息不足）"


_TODAY_PLAN_UNAVAILABLE_SUMMARY = "当前系统没有找到明确的今日训练安排。"


def _today_training_conclusion(learner_context: dict[str, Any] | None) -> tuple[str, str]:
    if not learner_context or not learner_context.get("context_available"):
        return (
            "insufficient",
            "当前信息不足，不能直接判断今天是否适合训练。",
        )

    training_log = learner_context.get("latest_training_log") or {}
    pain_after = training_log.get("pain_after")
    swelling = training_log.get("swelling_change")
    instability = training_log.get("instability_status")

    if _swelling_is_worsening(str(swelling or "")) or (
        isinstance(pain_after, int) and pain_after >= 6
    ):
        return (
            "pause",
            "今天建议暂停训练并联系教练或就医。",
        )

    if _instability_is_concerning(str(instability or "")) or (
        isinstance(pain_after, int) and pain_after >= 4
    ):
        return (
            "downgrade",
            "今天建议降级训练，以低强度活动度和稳定性练习为主。",
        )

    return (
        "low_intensity",
        "今天可以按低强度完成当前阶段训练，但要密切留意疼痛和肿胀变化。",
    )


def _build_today_training_check_answer(
    learner_context: dict[str, Any] | None = None,
) -> str:
    if not learner_context or not learner_context.get("context_available"):
        parts = [
            "我还需要结合你的当前康复阶段、今日训练安排和最近一次反馈来判断今天是否适合训练。",
            "",
            "你可以先自查：",
            "1. 今天走路是否比昨天更疼？",
            "2. 脚踝是否明显更肿？",
            "3. 是否能正常负重？",
            "4. 上一次训练后有没有不适加重？",
            "",
            _TODAY_PLAN_UNAVAILABLE_SUMMARY,
            "",
            "如果没有疼痛明显加重、肿胀加重、无法负重或麻木等情况，可以先做低强度训练；如果出现异常，应暂停训练并反馈教练。",
            "",
            _DISCLAIMER,
        ]
        return sanitize_rag_answer("\n".join(parts))

    _, conclusion = _today_training_conclusion(learner_context)
    parts: list[str] = [conclusion, "", "判断依据："]

    stage = learner_context.get("current_stage")
    if stage:
        parts.append(f"- 当前康复阶段：{stage}")
    training_day = learner_context.get("training_day")
    if training_day is not None:
        parts.append(f"- 当前训练日：第 {training_day} 天")

    checkin = learner_context.get("latest_checkin") or {}
    if checkin:
        pain = checkin.get("pain_score")
        if pain is not None:
            parts.append(f"- 最近一次打卡疼痛评分：{pain}")
        note = sanitize_learner_display_text(str(checkin.get("note") or ""))
        if note:
            parts.append(f"- 最近一次打卡备注：{note}")

    training_log = learner_context.get("latest_training_log") or {}
    if training_log:
        pain_before = training_log.get("pain_before")
        pain_after = training_log.get("pain_after")
        if pain_before is not None or pain_after is not None:
            parts.append(f"- 最近一次训练疼痛变化：{pain_before} -> {pain_after}")
        swelling = training_log.get("swelling_change")
        if swelling:
            parts.append(f"- 最近一次训练肿胀变化：{swelling}")
        instability = training_log.get("instability_status")
        if instability:
            parts.append(f"- 最近一次训练稳定性：{instability}")

    coach = learner_context.get("latest_coach_reply") or {}
    coach_content = sanitize_learner_display_text(str(coach.get("content") or ""))
    if coach_content:
        parts.append(f"- 最近教练反馈：{coach_content}")

    parts.append("")
    parts.append(str(learner_context.get("today_plan_summary") or _TODAY_PLAN_UNAVAILABLE_SUMMARY))
    parts.append("我只能参考你当前阶段的训练内容和最近反馈，不能把阶段训练内容当作今日计划。")

    stage_content = learner_context.get("stage_training_content") or []
    if stage_content:
        parts.append("")
        parts.append("当前阶段训练内容参考（不是今日计划）：")
        for index, item in enumerate(stage_content[:3], start=1):
            title = str(item.get("title") or "训练内容").strip()
            parts.append(f"{index}. {title}")

    parts.extend(
        [
            "",
            "下一步建议：",
            "- 如果状态平稳，可以低强度完成当前阶段训练。",
            "- 如果状态一般，降级为活动度或轻量恢复训练。",
            "- 如果出现疼痛明显增加、肿胀加重、无法负重、麻木或明显不稳，应停止训练并联系教练或就医。",
            "",
            _DISCLAIMER,
        ]
    )
    return sanitize_rag_answer("\n".join(parts))


def _build_return_to_sport_answer(
    learner_context: dict[str, Any] | None = None,
) -> str:
    if not learner_context or not learner_context.get("context_available"):
        parts = [
            "你目前是否可以恢复跑跳，需要结合当前康复阶段、疼痛肿胀情况和教练评估判断。",
            "",
            "一般建议先满足：",
            "1. 日常走路基本无明显疼痛。",
            "2. 单脚站立能保持稳定。",
            "3. 基础力量训练后没有明显疼痛或肿胀加重。",
            "4. 教练评估通过后，再从快走、慢速小步跑、低强度跳跃逐步过渡。",
            "",
            "注意事项：",
            "如果跑跳后出现疼痛明显加重、脚踝越来越肿、落地不稳或无法负重，应停止跑跳训练，并反馈教练。",
            "",
            _DISCLAIMER,
        ]
        return sanitize_rag_answer("\n".join(parts))

    stage = learner_context.get("current_stage")
    parts: list[str] = []

    if _is_early_recovery_stage(stage):
        parts.append(
            f"结合你当前处于{stage or '早期康复阶段'}，暂不建议直接恢复跑跳。"
        )
    elif stage:
        parts.append(
            f"结合你当前处于{stage}，是否恢复跑跳仍需教练确认，不能一步到位。"
        )
    else:
        parts.append("当前缺少明确的康复阶段信息，暂不能直接判断是否适合恢复跑跳。")

    parts.extend(["", "判断依据："])
    if stage:
        parts.append(f"- 当前康复阶段：{stage}")
    training_day = learner_context.get("training_day")
    if training_day is not None:
        parts.append(f"- 当前训练日：第 {training_day} 天")

    checkin = learner_context.get("latest_checkin") or {}
    if checkin.get("pain_score") is not None:
        parts.append(f"- 最近打卡疼痛评分：{checkin['pain_score']}")

    training_log = learner_context.get("latest_training_log") or {}
    if training_log:
        pain_before = training_log.get("pain_before")
        pain_after = training_log.get("pain_after")
        if pain_before is not None or pain_after is not None:
            parts.append(f"- 最近训练疼痛变化：{pain_before} -> {pain_after}")
        swelling = training_log.get("swelling_change")
        if swelling:
            parts.append(f"- 最近训练肿胀变化：{swelling}")
        instability = training_log.get("instability_status")
        if instability:
            parts.append(f"- 最近训练稳定性：{instability}")

    coach = learner_context.get("latest_coach_reply") or {}
    coach_content = sanitize_learner_display_text(str(coach.get("content") or ""))
    if coach_content:
        parts.append(f"- 最近教练反馈：{coach_content}")

    parts.extend(
        [
            "",
            "恢复跑跳前建议先满足：",
            "1. 日常走路基本无明显疼痛。",
            "2. 没有明显肿胀反复。",
            "3. 单脚站立能保持稳定。",
            "4. 训练后疼痛没有明显上升。",
            "5. 教练评估确认后可以逐步过渡。",
            "",
            "渐进建议：先快走，再小幅弹跳，再慢跑，最后再尝试变向或急停，不能一步到位。",
            "",
            "注意事项：",
            "如果出现疼痛明显加重、肿胀加重、无法负重、麻木或明显不稳，应停止跑跳训练并联系教练或就医。",
            "",
            _DISCLAIMER,
        ]
    )
    return sanitize_rag_answer("\n".join(parts))


def _select_primary_chunk(chunks: list[Any]) -> tuple[Any, str]:
    for item in chunks:
        cleaned = clean_chunk_text(str(getattr(item, "chunk_text", "") or ""))
        if cleaned:
            return item, cleaned
    item = chunks[0]
    return item, clean_chunk_text(str(getattr(item, "chunk_text", "") or ""))


def build_structured_rag_fallback(
    query: str,
    chunks: list[Any],
    intent: str | None = None,
    learner_context: dict[str, Any] | None = None,
) -> str:
    """Build a learner-facing structured answer from retrieved chunks without raw concatenation."""
    resolved_intent = intent or classify_answer_intent(query)

    if resolved_intent == INTENT_TODAY_TRAINING_CHECK:
        return _build_today_training_check_answer(learner_context)

    if resolved_intent == INTENT_RETURN_TO_SPORT:
        return _build_return_to_sport_answer(learner_context)

    if not chunks:
        return sanitize_rag_answer(
            "抱歉，我暂时无法从训练营知识库中找到与你问题直接相关的内容。"
            "你可以换一种说法提问，或联系教练获取帮助。"
            f"\n\n{_DISCLAIMER}"
        )

    primary, cleaned = _select_primary_chunk(chunks)
    if resolved_intent == INTENT_EXERCISE_HOWTO:
        return _build_exercise_howto_answer(primary, cleaned)

    return _build_exercise_howto_answer(primary, cleaned)


def _intent_prompt_hint(intent: str) -> str:
    if intent == INTENT_EXERCISE_HOWTO:
        return (
            "当前问题类型：具体动作怎么练。只回答用户问的那一个训练动作，不要扩展到其它动作。"
            "必须使用「你可以这样练：」和「注意事项：」分段，保留换行。"
        )
    if intent == INTENT_RETURN_TO_SPORT:
        return (
            "当前问题类型：重返运动的一般知识。只解释所给资料里的评估维度及适用范围，"
            "不提供个人训练顺序、进度、许可或保证。"
        )
    if intent == INTENT_TODAY_TRAINING_CHECK:
        return (
            "当前问题类型：今天是否适合训练。结合学员上下文判断，"
            "必须说明是否有明确今日计划；没有今日计划时不能假装知道今日安排。"
            "只能参考当前阶段训练内容，不能把阶段训练内容说成今日计划。"
        )
    return "当前问题类型：一般知识问答。最多围绕 1 个最相关主题回答，不要堆叠多个动作原文。"


def _format_chunks_context(chunks: list[Any], limit: int = 1) -> str:
    parts: list[str] = []
    for item in chunks[:limit]:
        title = _chunk_topic(item)
        text = clean_chunk_text(str(getattr(item, "chunk_text", "") or ""))
        if not text:
            continue
        score = getattr(item, "score", None)
        score_line = f"相关度: {score:.2f}" if isinstance(score, (int, float)) else ""
        header = f"主题：{title}"
        if score_line:
            header = f"{header}（{score_line}）"
        parts.append(f"{header}\n{text}")
    return "\n\n".join(parts)


def _build_rag_bounded_messages(
    query: str,
    chunks: list[Any],
    intent: str | None = None,
    learner_context: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Build chat messages for rag_bounded_generation (RAG hit path)."""
    resolved_intent = intent or classify_answer_intent(query)
    context = _format_chunks_context(chunks)
    learner_summary = _format_learner_context_summary(learner_context)
    user_content = (
        f"用户问题：{query.strip()}\n\n"
        f"问题意图：{resolved_intent}\n"
        f"{_intent_prompt_hint(resolved_intent)}\n\n"
        f"学员上下文摘要（不含 user_id 或内部编号）：\n{learner_summary}\n\n"
        f"已筛选知识片段（仅供理解，不要原文复述，不要引用未列出的片段）：\n"
        f"{context if context else '（无可用片段）'}\n\n"
        "请直接给出面向学员的结构化回答，保留换行和编号。\n"
        "本模式为 rag_bounded_generation：只能围绕上述片段与意图策略回答。\n"
        "不要输出 Markdown 标题、#1、测试元信息或「根据训练营知识库」等套话。\n"
        "不要输出 chunk id、doc id、ticket id、log id、工单编号或内部 JSON 字段名。\n"
        "不要判断风险等级，不要声称已创建工单或触发紧急风险，不能绕过 risk_rules。\n"
        "不要编造片段之外的信息，不要输出医学诊断结论。\n"
        "若信息不足，请说明无法确定，并建议反馈教练。"
    )
    return [
        {"role": "system", "content": _RAG_BOUNDED_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]


def _build_safe_fallback_messages(query: str, *, route: str | None = None) -> list[dict[str, str]]:
    """Build chat messages for safe_llm_fallback (RAG miss / nutrition / psych path)."""
    topic_hint = ""
    topic = classify_safe_fallback_topic(query)
    if topic == "nutrition":
        topic_hint = (
            "当前问题属于营养/饮食类：只能给一般恢复饮食原则，"
            "不能给补剂剂量、药物建议或承诺食物能治疗损伤。\n"
        )
    elif topic == "psychological":
        topic_hint = (
            "当前问题属于康复心理/恢复焦虑类：可认可情绪、说明恢复节奏因人而异，"
            "建议关注短周期目标并与教练确认；不能承诺恢复日期或一定能重返赛场，"
            "不能替代心理咨询师，不能因焦虑建议加量训练。\n"
        )
    elif route == "sleep_recovery":
        topic_hint = (
            "当前问题属于睡眠/作息与训练恢复相关：先直接回答睡眠是否会影响恢复，"
            "再解释原因，给 2～4 条可执行建议（降低训练强度、休息、补水、规律饮食等）。"
            "普通回答里优先使用「恢复」「训练」「训练安排」「训练节奏」，"
            "不要反复使用「康复」，不要医学诊断式语气。"
            "可以说「主动联系教练」，不要说「反馈给教练」「已提交」「已通知」。\n"
        )
    elif route == "unknown":
        topic_hint = (
            "当前问题未命中脚踝训练营的核心意图。"
            "你是踝关节康复训练营的AI助手，应礼貌说明服务边界，"
            "不要返回「知识库没有」「无法回答」等生硬拒答。"
            "若明显超出脚踝训练恢复范围，可建议用户使用 DeepSeek、豆包、通义千问等通用 AI 助手，"
            "不要说「咨询语言教育或学习规划的专业人员」这类客服式表述。"
            "最后引导回脚踝训练、休息、营养、训练节奏或疼痛肿胀变化等话题。\n"
        )
    quality_hint = (
        "回答结构：先直接回应用户问题 → 简要解释原因 → 给 2～4 条可执行建议 → 安全边界。"
        "回答应自然完整，至少 3 段或 120 字以上，不要只回复一句话。\n"
    )
    user_content = (
        f"用户问题：{query.strip()}\n\n"
        "本模式为 safe_llm_fallback：知识库未命中或不宜使用稀疏 RAG，只能基于一般训练与恢复原则回答。\n"
        f"{topic_hint}"
        f"{quality_hint}"
        "不要说「根据训练营知识库」或编造知识库内容。\n"
        "不要假装知道学员当前阶段、今日训练安排、最近打卡反馈或个人病史。\n"
        "不要做医学诊断，不要给确定性恢复承诺。\n"
        "若问题含疼痛加重、明显肿胀、麻木、无法负重等风险表达，"
        "只能建议停止训练并主动联系教练或就医，不要继续给训练建议。\n"
        "请直接给出简洁、自然的回答。"
    )
    return [
        {"role": "system", "content": _SAFE_FALLBACK_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]


def _normalize_base_url(base_url: str) -> str:
    return base_url.rstrip("/")


def _chat_completions_url(base_url: str) -> str:
    """Build Chat Completions URL; DeepSeek default is {base}/chat/completions."""
    base = _normalize_base_url(base_url)
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/chat/completions"


def _parse_chat_completion_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("empty choices in chat completion response")

    first = choices[0]
    if not isinstance(first, dict):
        raise ValueError("invalid choice payload")

    message = first.get("message")
    if not isinstance(message, dict):
        raise ValueError("missing message in chat completion response")

    content = message.get("content")
    if content is None or not str(content).strip():
        raise ValueError("empty content in chat completion response")

    return str(content).strip()


def _ensure_disclaimer(answer: str) -> str:
    text = answer.strip()
    if _DISCLAIMER not in text:
        text = f"{text}\n{_DISCLAIMER}"
    return text


def _call_openai_compatible_chat(
    messages: list[dict[str, str]],
    *,
    base_url: str,
    api_key: str,
    model: str,
    timeout_seconds: float,
) -> str:
    url = _chat_completions_url(base_url)
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 800,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"network error: {exc.reason}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("invalid JSON in chat completion response") from exc

    if not isinstance(payload, dict):
        raise ValueError("invalid chat completion response shape")

    if payload.get("error"):
        raise RuntimeError("provider returned error payload")

    return _ensure_disclaimer(_parse_chat_completion_content(payload))


def _generate_rag_bounded_with_deepseek(
    query: str,
    chunks: list[Any],
    fallback_answer: str,
    intent: str | None = None,
    learner_context: dict[str, Any] | None = None,
) -> LLMGenerationResult:
    """DeepSeek adapter for rag_bounded_generation (RAG hit)."""
    api_key = _read_env_str("LLM_API_KEY")
    if not api_key:
        return _fallback_result(
            fallback_answer,
            provider=_DEEPSEEK_PROVIDER,
            error_message="LLM_API_KEY not configured",
        )

    base_url = _read_env_str("LLM_BASE_URL", _DEFAULT_DEEPSEEK_BASE_URL)
    model = _read_env_str("LLM_MODEL", _DEFAULT_DEEPSEEK_MODEL)
    timeout_seconds = _read_timeout_seconds()

    try:
        messages = _build_rag_bounded_messages(
            query, chunks, intent=intent, learner_context=learner_context
        )
        answer = _finalize_learner_answer(
            _call_openai_compatible_chat(
                messages,
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout_seconds=timeout_seconds,
            ),
            fallback_answer,
        )
        return LLMGenerationResult(
            answer=answer,
            provider=_DEEPSEEK_PROVIDER,
            used_llm=True,
            fallback_used=False,
            error_message=None,
        )
    except Exception as exc:
        return _fallback_result(
            sanitize_rag_answer(fallback_answer),
            provider=_DEEPSEEK_PROVIDER,
            error_message=f"DeepSeek rag_bounded_generation failed: {exc.__class__.__name__}",
        )


def _generate_safe_fallback_with_deepseek(
    query: str,
    template_fallback_answer: str,
    *,
    route: str | None = None,
) -> LLMGenerationResult:
    """DeepSeek adapter for safe_llm_fallback (RAG miss). Reserved; ask.py does not call yet."""
    api_key = _read_env_str("LLM_API_KEY")
    if not api_key:
        return _fallback_result(
            template_fallback_answer,
            provider=_DEEPSEEK_PROVIDER,
            error_message="LLM_API_KEY not configured",
        )

    base_url = _read_env_str("LLM_BASE_URL", _DEFAULT_DEEPSEEK_BASE_URL)
    model = _read_env_str("LLM_MODEL", _DEFAULT_DEEPSEEK_MODEL)
    timeout_seconds = _read_timeout_seconds()

    try:
        messages = _build_safe_fallback_messages(query, route=route)
        answer = _finalize_learner_answer(
            _call_openai_compatible_chat(
                messages,
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout_seconds=timeout_seconds,
            ),
            template_fallback_answer,
        )
        return LLMGenerationResult(
            answer=answer,
            provider=_DEEPSEEK_PROVIDER,
            used_llm=True,
            fallback_used=False,
            error_message=None,
        )
    except Exception as exc:
        return _fallback_result(
            sanitize_rag_answer(template_fallback_answer),
            provider=_DEEPSEEK_PROVIDER,
            error_message=f"DeepSeek safe_llm_fallback failed: {exc.__class__.__name__}",
        )


def generate_rag_answer(
    query: str,
    chunks: list[Any],
    fallback_answer: str,
    intent: str | None = None,
    learner_context: dict[str, Any] | None = None,
) -> LLMGenerationResult:
    """rag_bounded_generation entry: RAG hit path; defaults to template (fallback_answer)."""
    try:
        provider = _read_provider_name()

        if provider == _TEMPLATE_PROVIDER:
            return _template_result(fallback_answer)

        if provider == _DEEPSEEK_PROVIDER:
            return _generate_rag_bounded_with_deepseek(
                query,
                chunks,
                fallback_answer,
                intent=intent,
                learner_context=learner_context,
            )

        if provider in _RESERVED_PROVIDERS:
            return _fallback_result(
                fallback_answer,
                provider=provider,
                error_message="Provider is configured but not implemented",
            )

        return _fallback_result(
            fallback_answer,
            provider=provider,
            error_message="Unknown LLM_PROVIDER, fallback to template",
        )
    except Exception:
        return _fallback_result(
            fallback_answer,
            provider=_TEMPLATE_PROVIDER,
            error_message="LLM provider error, fallback to template",
        )


def generate_safe_llm_fallback(
    query: str,
    template_fallback_answer: str,
    *,
    route: str | None = None,
) -> LLMGenerationResult:
    """safe_llm_fallback entry: RAG miss / nutrition / low-relevance general path."""
    try:
        provider = _read_provider_name()

        if provider == _TEMPLATE_PROVIDER:
            return _template_result(template_fallback_answer)

        if provider == _DEEPSEEK_PROVIDER:
            return _generate_safe_fallback_with_deepseek(
                query, template_fallback_answer, route=route
            )

        if provider in _RESERVED_PROVIDERS:
            return _fallback_result(
                template_fallback_answer,
                provider=provider,
                error_message="Provider is configured but not implemented",
            )

        return _fallback_result(
            template_fallback_answer,
            provider=provider,
            error_message="Unknown LLM_PROVIDER, fallback to template",
        )
    except Exception:
        return _fallback_result(
            template_fallback_answer,
            provider=_TEMPLATE_PROVIDER,
            error_message="LLM provider error, fallback to template",
        )
