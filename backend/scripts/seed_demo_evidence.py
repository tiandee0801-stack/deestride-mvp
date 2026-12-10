"""Install public education summaries in an explicitly selected local demonstration."""

import argparse
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import URL, inspect
from sqlmodel import Session, create_engine, select

from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.services.educational_evidence import CDC_INTENSITY_URL, NHS_SPRAINS_URL, PUBLIC_EDUCATION_TYPE

_CREATOR = "deestride-public-demo-v1"
_NHS = {
    "title": "NHS · Sprains and strains",
    "locator": "Urgent advice / Immediate action required",
    "url": NHS_SPRAINS_URL,
}
_JOSPT = {
    "title": "JOSPT · 外侧踝韧带扭伤临床指南（2021）",
    "locator": "Summary of Recommendations, CPG2–CPG4",
    "doi": "10.2519/JOSPT.2021.0302",
    "url": "https://www.orthopt.org/uploads/content_files/files/jospt.2021.0302.pdf",
}
_PAASS = {
    "title": "BJSM · PAASS 重返运动专家共识（2021）",
    "locator": "Abstract · Results and Conclusion",
    "doi": "10.1136/bjsports-2021-104087",
    "url": "https://pubmed.ncbi.nlm.nih.gov/34158354/",
}
_CDC_INTENSITY = {
    "title": "CDC · 如何衡量身体活动强度",
    "locator": "Relative intensity / Talk Test",
    "url": CDC_INTENSITY_URL,
}


@dataclass(frozen=True)
class _Card:
    key: str
    title: str
    aliases: tuple[str, ...]
    summary: str
    sources: tuple[dict[str, str], ...]
    allow_education_generation: bool = False


_CARDS = (
    _Card(
        "return-to-sport", "走路不疼后，重返运动评估什么？",
        (
            "走路不疼重返运动要看哪些能力", "走路不疼重返运动看什么", "脚踝不痛回场看什么",
            "走路不痛回场看什么", "走路不疼想回场要评估什么", "重返运动评估哪些能力",
            "走路不疼就等于恢复了吗", "走路不疼就算好了吗", "脚踝不疼为什么还要评估",
            "重返篮球评估什么", "脚踝回场看哪些能力",
            "走路不疼了回到球场一般还要看什么", "回到球场一般还要看什么", "走路不疼了想回球场还要看什么",
        ),
        "走路不疼只说明当前日常负荷下的疼痛反应。外侧踝扭伤后评估重返运动，还要结合踝关节活动与力量、"
        "动态平衡、对脚踝的信心，以及跑跳、变向和完整训练的表现。"
        "信心和准备感由运动者报告。专项表现则通过观察跑跳、变向等动作和完成一整次训练的表现来评估。"
        "这些是供专业人员综合判断的维度，个人回场安排需要结合实际评估。",
        (_PAASS,),
        allow_education_generation=True,
    ),
    _Card(
        "paass", "什么是 PAASS？",
        (
            "paass是什么", "什么是paass", "paass包括什么", "paass看哪五项",
            "paass有哪五项", "paass五个维度", "paass框架包括哪五个方面", "paass是什么框架",
        ),
        "PAASS 是外侧踝扭伤后重返运动的专家共识框架。它看五个方面：疼痛，踝关节活动与肌肉功能，"
        "运动者的信心和准备感，平衡与动作控制，以及专项动作和完整训练的表现。"
        "疼痛维度区分运动时的疼痛和过去 24 小时内的疼痛，两项提供不同时间范围的信息。"
        "对脚踝的信心、稳定感和心理准备来自运动者自述，专项表现可观察跑跳、变向和完成完整训练的情况。"
        "框架供专业人员结合伤情和运动要求综合评估，原研究未给出统一放行分数。",
        (_PAASS,),
        allow_education_generation=True,
    ),
    _Card(
        "ankle-instability", "什么是慢性踝关节不稳？",
        (
            "什么是慢性踝关节不稳", "慢性踝关节不稳是什么意思", "脚踝打软腿是什么意思",
            "打软腿是什么意思", "什么叫脚踝打软腿", "脚踝发软是指什么", "反复崴脚和脚踝不稳有什么关系",
            "为什么脚踝扭伤后会反复不稳",
            "脚踝时不时一下没撑住这和又崴脚有什么区别", "一下没撑住和又崴脚有什么区别",
        ),
        "外侧踝扭伤之后，有些人的疼痛逐渐缓解，但仍反复有脚踝撑不住或要崴的感觉。"
        "这种感觉可以在没有发生一次新扭伤时出现。临床评估会结合是否有新的扭伤事件、既往扭伤、功能受限、"
        "稳定感和平衡控制。单凭一次打软或一句描述，无法判断个人是否又扭伤或属于慢性踝关节不稳。",
        (_JOSPT,),
    ),
    _Card(
        "balance", "踝扭伤恢复为什么会关注平衡？",
        (
            "踝扭伤恢复为什么会关注平衡", "崴脚后为什么要练平衡", "脚踝恢复为什么要看平衡",
            "脚踝练平衡有什么用", "平衡评估有什么用", "脚踝扭伤后为什么会测单脚平衡",
            "踝关节平衡和动作控制有什么关系", "为什么踝关节康复要关注动作控制",
        ),
        "判断脚踝功能时，专业人员可以观察单脚站立与动态平衡。单脚站立用来观察相对固定支撑下的姿势控制，"
        "动态平衡则观察身体在移动或完成活动任务时如何维持控制。两种观察覆盖不同的任务要求。"
        "外侧踝扭伤和反复不稳的人可在合适的阶段由专业人员评估，具体动作和训练量按个人安排。",
        (_JOSPT,),
        allow_education_generation=True,
    ),
    _Card(
        "clinical-assessment", "踝扭伤功能评估一般看什么？",
        (
            "踝扭伤功能评估一般看什么", "脚踝扭伤一般怎么评估恢复", "踝扭伤评估通常看哪些指标",
            "为什么会评估踝背屈", "踝背屈评估有什么用", "脚踝活动度评估一般看什么",
        ),
        "临床人员会结合肿胀、活动范围、平衡和任务表现观察踝关节功能。"
        "踝背屈描述脚背向小腿方向靠近的活动，观察它可以帮助理解动作受限的情况。"
        "这些是专业检查的例子，可用于追踪变化，具体结果仍须结合伤情解释。",
        (_JOSPT,),
    ),
    _Card(
        "acute-warning-signs", "崴脚后哪些情况需要就医？",
        (
            "崴脚后哪些情况需要就医", "脚踝扭伤哪些信号需要就医", "脚踝扭伤出现什么信号需要就医",
            "脚踝发麻是什么意思", "脚踝麻木是什么意思", "什么是脚踝扭伤的危险信号",
            "崴脚后不能走路代表什么", "脚踝扭伤后什么症状需要急诊", "崴脚后就医的危险信号有哪些",
        ),
        "新伤后，如果足部明显变形、麻木、颜色异常或摸起来异常冷，应立即到当地急诊评估。"
        "如果无法负重、只能走几步，或疼痛、肿胀及瘀青明显或加重，应及时接受医疗评估。"
        "这些是就医信号，适用于近期扭伤后判断求助的紧迫程度。",
        (_NHS,),
    ),
    _Card(
        "sprain-definition", "扭伤和拉伤有什么区别？",
        (
            "扭伤和拉伤有什么区别", "扭伤和拉伤的区别是什么", "崴脚扭伤和肌肉拉伤有什么区别",
            "什么是脚踝扭伤", "脚踝扭伤是什么意思", "什么叫崴脚",
        ),
        "扭伤主要涉及连接骨骼、稳定关节的韧带，拉伤主要涉及肌肉。"
        "脚踝扭伤可能伴有疼痛、肿胀或使用受限。类似表现可能来自其他损伤，个人伤情需要专业判断。",
        (dict(_NHS, locator="Symptoms of a sprain or strain"),),
    ),
    _Card(
        "aerobic-intensity", "有氧运动强度与说话测试",
        (),
        "相对强度描述个人完成活动所付出的努力。同一种有氧活动，对不同体能的人可能是不同的强度。"
        "说话测试通过活动时能否连贯说话粗略描述强度：中等强度时一般能交谈、唱歌较困难；"
        "高强度时通常说几个词就要停下来换气。"
        "说话测试只描述有氧活动的相对强度，个人脚踝训练许可由专业人员结合伤情和功能评估决定。",
        (_CDC_INTENSITY,),
        allow_education_generation=True,
    ),
)


def seed_demo_evidence(session: Session, *, refresh: bool = False) -> int:
    created = 0
    for card in _CARDS:
        filename = f"deestride-public-demo-v1-{card.key}.md"
        chunk_values = {
            "section_title": card.title,
            "chunk_text": card.summary,
            "keywords": json.dumps(card.aliases, ensure_ascii=False),
            "metadata_json": json.dumps({
                "education_aliases": card.aliases,
                "allow_education_generation": card.allow_education_generation,
                "sources": card.sources,
            }, ensure_ascii=False),
        }
        existing = session.exec(
            select(KnowledgeDocument).where(KnowledgeDocument.filename == filename)
        ).one_or_none()
        if existing is not None:
            if existing.created_by != _CREATOR or existing.doc_type != PUBLIC_EDUCATION_TYPE:
                raise ValueError("Public demo evidence filename already belongs to another document")
            if refresh:
                chunk = session.exec(
                    select(KnowledgeChunk).where(KnowledgeChunk.doc_id == existing.id)
                ).one_or_none()
                if chunk is None:
                    raise ValueError("Cannot refresh public demo evidence without its original chunk")
                existing.title = card.title
                existing.content = card.summary
                chunk.sqlmodel_update(chunk_values)
                session.add_all([existing, chunk])
            continue
        doc = KnowledgeDocument(
            title=card.title,
            filename=filename,
            file_type="markdown",
            content=card.summary,
            doc_type=PUBLIC_EDUCATION_TYPE,
            status="indexed",
            created_by=_CREATOR,
            enabled=True,
        )
        session.add(doc)
        session.flush()
        session.add(KnowledgeChunk(doc_id=doc.id, **chunk_values))
        created += 1
    session.commit()
    return created


def _demo_db_path(raw: Path) -> Path:
    if not raw.is_absolute() or raw.is_symlink():
        raise ValueError("Provide an absolute, non-symlink path to an existing temporary demo database.")
    path = raw.resolve(strict=True)
    temp_roots = {Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve()}
    if not (
        any(path.is_relative_to(root) for root in temp_roots)
        and path.parent.name.startswith("deestride-")
        and path.is_file()
        and path.suffix in {".db", ".sqlite", ".sqlite3"}
    ):
        raise ValueError("Choose an existing SQLite database in a temporary deestride-* directory.")
    with path.open("rb") as handle:
        if handle.read(16) != b"SQLite format 3\x00":
            raise ValueError("The selected demo database is not initialized SQLite.")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--refresh", action="store_true", help="Refresh owned rows without changing their status")
    args = parser.parse_args()
    try:
        path = _demo_db_path(args.database)
        engine = create_engine(URL.create("sqlite", database=str(path)))
        try:
            if not {"knowledge_document", "knowledge_chunks"}.issubset(inspect(engine).get_table_names()):
                raise ValueError("Initialize the demo application's knowledge tables first.")
            with Session(engine) as session:
                created = seed_demo_evidence(session, refresh=args.refresh)
        finally:
            engine.dispose()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    refresh_note = " Existing demo cards refreshed." if args.refresh else ""
    print(f"Public demo education cards inserted: {created} of {len(_CARDS)}.{refresh_note}")


if __name__ == "__main__":
    main()
