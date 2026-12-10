"""Retrieve reviewed public education summaries without expanding their scope."""

import json
import re
import unicodedata
from urllib.parse import urlsplit

from sqlmodel import Session

from backend.app.models.knowledge import KnowledgeDocument
from backend.app.services import local_education_matcher
from backend.app.services.chunk_retriever import ChunkRetrievalItem, retrieval_candidate_rows_stmt
from backend.app.services.risk_detector import RiskDetectionResult, _reported_clauses

PUBLIC_EDUCATION_TYPE = "public_ankle_education"
NHS_SPRAINS_URL = "https://www.nhs.uk/conditions/sprains-and-strains/"
NHS_PERSISTENT_ANKLE_URL = (
    "https://www.cuh.nhs.uk/patient-information/discharge-advice-following-attendance-with-ankle-sprain/"
)
CDC_INTENSITY_URL = "https://www.cdc.gov/physical-activity-basics/measuring/index.html"
PUBLIC_REFERENCE_URLS = frozenset({NHS_SPRAINS_URL, NHS_PERSISTENT_ANKLE_URL, CDC_INTENSITY_URL})
_DOI = re.compile(r"^10\.\d{4,9}/\S+$")
_RECENT_ANKLE = re.compile(
    r"(?:刚|今[天早]|昨[天晚]|前天|这次|新伤).{0,12}(?:崴|扭|伤到).{0,7}(?:脚|踝)"
    r"|(?:脚踝|踝关节|脚).{0,5}(?:刚|今天|昨天).{0,6}(?:扭|崴)"
    r"|(?:刚|今天|昨天|前天).{0,7}(?:脚踝|踝关节|脚).{0,8}(?:扭|崴)"
)
_EMERGENCY_SIGNS = re.compile(
    r"发蓝|发灰|变蓝|变灰|发凉|摸起来.{0,4}(?:凉|冷)|冰凉|变形|畸形|麻木|发麻|没感觉"
)
_URGENT_SIGNS = re.compile(
    r"(?:无法|没法|不能|难以)(?:正常)?(?:负重|走路|行走|站立|踩地)"
    r"|走不了路|只(?:能|走了?)(?:走)?(?:几|两|三)步|(?:剧痛|肿得很厉害)"
)
_NEGATED_SIGNAL_PREFIX = re.compile(r"(?:没有(?:出现)?|没|不|未出现)(?:再|明显|觉得|感觉|很)*$")
_ANKLE_SITE = re.compile(r"脚踝|踝部|足踝|踝关节|崴[了过]?脚|扭[了过]?脚|扭伤.{0,3}踝|踝.{0,4}扭伤")
_OTHER_LIMB_SITE = re.compile(r"膝盖|膝关节|手腕|肘关节|脚趾|小腿|脚背|足底")
_EXERTION = (
    r"(?:运动|训练|锻炼|活动|跑(?:步|完|后)|走(?:路|多|久|一会)|久站|"
    r"打(?:完)?(?:篮球|羽毛球|网球|乒乓球|排球|球)|踢(?:完)?球|跳跃|提踵|练完)"
)
_EXERTION_NEARBY = re.compile(_EXERTION)
_REPEATED = re.compile(
    rf"每(?:次|回|当)|经常|反复|总(?:是|会|在)|总.{0,3}肿|老是|时不时|动不动|持续|一直|又.{0,6}肿"
    rf"|一(?:做|去)?{_EXERTION}.{{0,13}}(?:就|都|会)"
    r"|(?:这|近|过去)(?:几|[两三四五六七八九十\d]+)(?:天|周|个月|月).{0,14}都"
)
_SWELLING = re.compile(r"肿胀|浮肿|肿(?!瘤|块|物|脓)")
_RESOLVED_SWELLING = re.compile(
    r"^[，、]?(?:现在|目前|最近)?(?:已经|完全)?"
    r"(?:消退|消失|好了|没有了|不见了|不会了|不(?:再|怎么)?肿|没(?:再|有再)?肿)"
)
_NON_REPORT_SWELLING = re.compile(
    r"^(?:请问)?(?:我想(?:了解|知道)|想(?:了解|知道)|问个科普|科普|一般(?:来说)?|"
    r"假如|假设|如果|为(?:什么|啥|何)(?!我|本人|现在|最近|今天)|有的人|有人|什么(?:是|叫))"
)
_NEGATED_SWELLING = re.compile(
    r"(?:不(?:再|会|怎么|太|容易)?|没(?:有)?(?:再|出现|怎么)?|未(?:曾|出现)?)(?:明显|感觉|觉得)?$"
)
_EDUCATIONAL_INTENT = re.compile(
    r"什么(?:是|叫|意思|信号|征兆|(?:有氧|运动|训练)?强度)|何为|是指什么|指的是什么|怎样理解|"
    r"为(?:什么|啥|何)|有(?:哪些|什么)|"
    r"哪些(?:能力|方面|因素|迹象|信号|征兆|表现|项目|条件)|哪几(?:项|类|方面)|"
    r"有啥区别|有何不同|有何意义|(?:分别|各自?)说明什么|是同一回事|是一回事|一般(?:看|怎么|要)|"
    r"看(?:啥|什么|哪些)|怎么评估|评估(?:维度|什么)|包括(?:什么|哪些)|科普"
)
_EDUCATION_SCOPE = re.compile(
    r"踝|崴|扭伤|拉伤|回场|重新上场|重返运动|球场|平衡|PAASS|有氧|运动强度|训练强度|谈话测试|说话测试",
    re.IGNORECASE,
)
_ADDITIONAL_REQUEST = re.compile(
    r"(?:顺便|另外|也想|还想|再问|[！？!?。；;]\s*(?:以及|同时|还有))"
    r".{0,18}(?:怎么|怎样|能否|能不能|可以|有何|什么|多少)"
)
_PERSONAL_ACTION = re.compile(
    r"我(?:该|应该|要|怎么|如何|现在怎么办)|帮我.{0,5}(?:判断|评估|诊断|决定|练)|"
    r"怎么办|怎么处理|该怎么做|能继续(?:训练|运动|跑)|还能(?:训练|运动|跑)"
)
_CURRENT_SYMPTOM = re.compile(
    r"(?:我(?!想(?:了解|知道)|好奇|听说)|今天|最近|现在|目前|刚(?:刚|才|才又)?|本人)"
    r".{0,16}(?:肿|疼|痛|麻|发凉|撑不住|崴|扭|不稳|不能负重|走不了|喘不过气|呼吸困难|憋气)"
)


def _reported_signal(pattern: re.Pattern[str], report: str) -> str | None:
    return next((
        match[0] for match in pattern.finditer(report)
        if not _NEGATED_SIGNAL_PREFIX.search(report[max(0, match.start() - 12):match.start()])
    ), None)


def detect_acute_ankle_risk(query: str) -> RiskDetectionResult | None:
    """Recognize reported recent injury with NHS urgent signs before education."""
    report = _reported_clauses(query)
    if not _RECENT_ANKLE.search(report):
        return None
    emergency = _reported_signal(_EMERGENCY_SIGNS, report)
    urgent = _reported_signal(_URGENT_SIGNS, report)
    signal = emergency or urgent
    if not signal:
        return None
    return RiskDetectionResult(
        matched=True,
        risk_level="emergency" if emergency else "high",
        action="urgent_medical",
        rule_name="新伤后需要及时就医",
        matched_keywords=[signal],
        response_template=(
            "你描述了新伤后需要立即评估的信号。请暂停训练，避免继续负重或自行测试，立即前往当地急诊或联系当地急救服务。"
            if emergency
            else "你描述了新伤后的明显异常。请暂停训练，避免强行负重或自行测试，及时到当地医疗机构评估。"
        ),
    )


def detect_recurrent_ankle_swelling(query: str) -> bool:
    """Identify reported, repeated exertion-related ankle swelling for clinical review."""
    report = "，".join(
        clause for clause in _reported_clauses(query).split("，")
        if not _NON_REPORT_SWELLING.search(clause)
    )
    if not _ANKLE_SITE.search(report):
        return False
    for swelling in _SWELLING.finditer(report):
        start, end = swelling.span()
        before = report[:start]
        after = report[end:end + 12]
        if _NEGATED_SWELLING.search(before[-12:]) or _RESOLVED_SWELLING.search(after):
            continue
        vicinity = before[-35:] + swelling[0] + after
        if _OTHER_LIMB_SITE.search(vicinity):
            continue
        if _EXERTION_NEARBY.search(vicinity) and _REPEATED.search(vicinity):
            return True
    return False


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", unicodedata.normalize("NFKC", text).casefold())


def _read_metadata(raw_metadata: str | None) -> dict:
    try:
        metadata = json.loads(raw_metadata or "{}")
    except ValueError:
        return {}
    return metadata if isinstance(metadata, dict) else {}


def _alias_score(query: str, metadata: dict) -> int:
    aliases = metadata.get("education_aliases")
    if not isinstance(aliases, list):
        return 0
    normalized = [_normalize(alias) for alias in aliases if isinstance(alias, str)]
    if query in normalized:
        return 1000 + len(query)
    return max((len(alias) for alias in normalized if len(alias) >= 6 and alias in query), default=0)


def _is_public_reference(reference: object) -> bool:
    if not isinstance(reference, dict):
        return False
    if any(not isinstance(reference.get(key), str) or not reference[key].strip() for key in ("title", "locator")):
        return False
    url = reference.get("url")
    if isinstance(url, str) and url in PUBLIC_REFERENCE_URLS:
        return True
    doi = reference.get("doi")
    if not isinstance(doi, str) or not _DOI.fullmatch(doi) or not isinstance(url, str):
        return False
    try:
        link = urlsplit(url)
    except ValueError:
        return False
    return link.scheme == "https" and bool(link.hostname) and link.username is None and link.password is None


def _has_public_reference(metadata: dict) -> bool:
    references = metadata.get("sources")
    return isinstance(references, list) and any(_is_public_reference(ref) for ref in references)


def _allows_semantic_education(query: str) -> bool:
    if not _EDUCATION_SCOPE.search(query) or not _EDUCATIONAL_INTENT.search(query):
        return False
    if _PERSONAL_ACTION.search(query) or _ADDITIONAL_REQUEST.search(query):
        return False
    return _CURRENT_SYMPTOM.search(_reported_clauses(query)) is None


def generate_educational_response(query: str, source: ChunkRetrievalItem) -> str | None:
    """Allow synthesis only for approved general-education passages."""
    metadata = _read_metadata(source.metadata_json)
    if (
        source.doc_type != PUBLIC_EDUCATION_TYPE
        or metadata.get("allow_education_generation") is not True
        or not _has_public_reference(metadata)
        or not _allows_semantic_education(query)
    ):
        return None
    return local_education_matcher.generate_grounded_education(query, source.title, source.chunk_text)


def retrieve_educational_evidence(session: Session, query: str) -> ChunkRetrievalItem | None:
    """Retrieve an indexed education card by aliases or a bounded local model choice."""
    normalized = _normalize(query)
    if not normalized:
        return None
    statement = retrieval_candidate_rows_stmt().where(
        KnowledgeDocument.doc_type == PUBLIC_EDUCATION_TYPE,
    )
    candidates = []
    for chunk, document in session.exec(statement):
        metadata = _read_metadata(chunk.metadata_json)
        if _has_public_reference(metadata):
            candidates.append((_alias_score(normalized, metadata), chunk, document))

    matched = sorted((row for row in candidates if row[0]), key=lambda row: row[0], reverse=True)
    if matched:
        score, chunk, document = matched[0]
        if len(matched) > 1 and matched[1][0] == score:
            return None
        if score < 1000 and _ADDITIONAL_REQUEST.search(query):
            return None
        match_score = 1.0 if score >= 1000 else 0.9
        match_reason = "education_alias"
    else:
        if not candidates or not _allows_semantic_education(query):
            return None
        candidate_rows = {chunk.id: (chunk, document) for _, chunk, document in candidates if chunk.id is not None}
        snippets = {
            key: f"{document.title}\n{chunk.chunk_text}"
            for key, (chunk, document) in candidate_rows.items()
        }
        # The local matcher bounds the full set. Do not omit options or trim a summary.
        selected = local_education_matcher.choose_education_candidate(query, snippets)
        if type(selected) is not int or selected not in candidate_rows:
            return None
        chunk, document = candidate_rows[selected]
        # Selection marker for the existing retrieval contract; the model did not assign a score.
        match_score = 1.0
        match_reason = "education_local_model"

    assert chunk.id is not None and document.id is not None
    return ChunkRetrievalItem(
        chunk_id=chunk.id,
        doc_id=document.id,
        title=document.title,
        filename=document.filename,
        doc_type=document.doc_type,
        section_title=chunk.section_title,
        chunk_text=chunk.chunk_text,
        score=match_score,
        match_reason=match_reason,
        metadata_json=chunk.metadata_json,
    )
