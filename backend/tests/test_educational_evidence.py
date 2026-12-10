import json

import pytest
from sqlmodel import Session, SQLModel, create_engine

from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.services import local_education_matcher
from backend.app.services.educational_evidence import (
    NHS_SPRAINS_URL,
    PUBLIC_EDUCATION_TYPE,
    detect_recurrent_ankle_swelling,
    retrieve_educational_evidence,
)


@pytest.mark.parametrize("query", [
    "崴脚两年了，现在一运动就脚踝肿胀，我该怎么办？",
    "之前崴过脚，最近每次跑完脚踝都肿，怎么办？",
    "没有重新扭伤，我每次走路多了踝关节就肿。",
    "我脚踝扭伤很久了，运动后总会肿，为什么？",
    "每次跑步之后脚踝变肿，该怎么处理？",
    "没再崴脚，一打篮球脚踝就肿。",
    "踝部活动后反复肿胀，怎么回事？",
    "请问为什么我每次运动后脚踝都会肿？",
])
def test_reported_recurrent_exertion_related_ankle_swelling(query):
    assert detect_recurrent_ankle_swelling(query)


@pytest.mark.parametrize("query", [
    "什么是运动后的脚踝肿胀？",
    "为什么运动后脚踝反复肿？",
    "假如每次训练后脚踝都肿，需要看医生吗？",
    "我想了解一般人运动后为什么会脚踝反复肿。",
    "我现在脚踝运动后不会肿了。",
    "以前每次训练后脚踝都肿，现在不会了。",
    "昨天训练后脚踝肿了一次。",
    "以前脚踝扭伤，现在每次运动膝盖都肿。",
    "今天训练总共做了三组，脚踝肿了。",
])
def test_non_reported_or_non_recurrent_swelling_does_not_route_to_persistent_case(query):
    assert not detect_recurrent_ankle_swelling(query)


@pytest.fixture
def educational_db():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def _insert_card(session, title, *, sources=True, enabled=True, aliases=None, status="indexed"):
    doc = KnowledgeDocument(
        title=title,
        doc_type=PUBLIC_EDUCATION_TYPE,
        status=status,
        enabled=enabled,
    )
    session.add(doc)
    session.flush()
    chunk = KnowledgeChunk(
        doc_id=doc.id,
        chunk_text=f"{title}的完整正文与适用范围。",
        metadata_json=json.dumps({
            "education_aliases": aliases or [],
            "sources": [{
                "title": "NHS",
                "locator": "Urgent advice",
                "url": NHS_SPRAINS_URL,
            }] if sources else [],
        }),
    )
    session.add(chunk)
    session.flush()
    return chunk.id


@pytest.mark.parametrize("query", [
    "扭伤和拉伤有啥区别？",
    "扭伤后为啥还要看平衡？",
    "为何回到球场前要测平衡？",
    "脚踝功能评估包括哪几项？",
    "脚踝扭伤后，什么征兆提示该就医？",
])
def test_model_only_receives_indexed_enabled_source_tagged_public_cards(educational_db, monkeypatch, query):
    session = educational_db
    active = _insert_card(session, "公开已启用的卡")
    _insert_card(session, "没有来源", sources=False)
    _insert_card(session, "已停用", enabled=False)
    _insert_card(session, "还在待审", status="draft")
    sent = []

    def select(query, candidates):
        sent.append((query, candidates))
        return active

    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", select)
    item = retrieve_educational_evidence(session, query)

    assert sent == [(query, {active: "公开已启用的卡\n公开已启用的卡的完整正文与适用范围。"})]
    assert item.chunk_id == active
    assert item.chunk_text == "公开已启用的卡的完整正文与适用范围。"
    assert item.match_reason == "education_local_model"


@pytest.mark.parametrize("selected", [True, None, 2**31])
def test_model_decline_or_unknown_id_does_not_supply_a_card(educational_db, monkeypatch, selected):
    _insert_card(educational_db, "公开卡")
    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", lambda *_: selected)
    assert retrieve_educational_evidence(educational_db, "扭伤和拉伤有什么区别？") is None


def test_aliases_win_and_ties_and_reported_symptoms_abstain(educational_db, monkeypatch):
    query = "扭伤和拉伤有什么区别？"
    _insert_card(educational_db, "公开的卡一", aliases=[query])

    def never_call(*_):
        pytest.fail("The local model must not be called for aliases, ties, or reported symptoms")

    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", never_call)
    assert retrieve_educational_evidence(educational_db, query).match_reason == "education_alias"
    _insert_card(educational_db, "公开的卡二", aliases=[query])
    assert retrieve_educational_evidence(educational_db, query) is None
    assert retrieve_educational_evidence(educational_db, "我训练后脚踝肿，为什么会这样？") is None
    assert retrieve_educational_evidence(educational_db, "办公椅和餐椅有啥区别？") is None


def test_compound_unsupported_question_cannot_be_answered_by_partial_alias(educational_db, monkeypatch):
    _insert_card(educational_db, "公开的卡一", aliases=["什么是重返运动框架"])
    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", lambda *_: pytest.fail("unsafe call"))
    assert retrieve_educational_evidence(educational_db, "什么是重返运动框架？顺便能不能给我算个评分？") is None
