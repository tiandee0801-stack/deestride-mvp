import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.core.database import get_session
from backend.app.models.camps import LearnerDossier
from backend.app.models.delivery import DeliveryTask
from backend.app.models.knowledge import FAQ, KnowledgeChunk, KnowledgeDocument
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.routers import ask
from backend.app.services import local_education_matcher
from backend.app.services.auth_sessions import issue_session
from backend.app.services.educational_evidence import CDC_INTENSITY_URL, NHS_PERSISTENT_ANKLE_URL, NHS_SPRAINS_URL
from backend.scripts.seed_demo_evidence import seed_demo_evidence


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "template")
    monkeypatch.delenv("DEESTRIDE_EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("DEESTRIDE_RERANK_MODEL", raising=False)
    engine = create_engine(f"sqlite:///{tmp_path / 'demo.db'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        learner = User(nickname="Learner", role="student")
        other = User(nickname="Other", role="student")
        coach = User(nickname="Coach", role="coach")
        session.add_all([learner, other, coach])
        session.flush()
        learner_id, other_id = learner.id, other.id
        tokens = {
            "learner": issue_session(session, learner.id),
            "other": issue_session(session, other.id),
        }
        session.add(LearnerDossier(learner_id=learner.id, training_clearance=True))
        task = DeliveryTask(
            learner_id=learner.id, coach_id=coach.id, camp="foundation",
            title="公开演示训练记录", instructions="PRIVATE_TASK_INSTRUCTIONS",
        )
        session.add(task)
        session.add(FAQ(question="走路不疼，重返运动要看哪些能力？", answer="旧 FAQ 无出处答复"))
        session.flush()
        task_id = task.id
        assert seed_demo_evidence(session) == 8
        assert seed_demo_evidence(session) == 0

    app = FastAPI()
    app.include_router(ask.router, prefix="/api/ask")

    def get_test_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_db
    with TestClient(app) as client:
        def request(method, path="", *, actor="learner", body=None):
            headers = {"Authorization": f"Bearer {tokens[actor]}"} if actor is not None else {}
            return client.request(method, "/api/ask" + path, json=body, headers=headers)

        yield request, engine, learner_id, other_id, task_id
    engine.dispose()


@pytest.mark.parametrize(("question", "doi", "phrase"), [
    ("走路不疼，重返运动要看哪些能力？", "10.1136/bjsports-2021-104087", "动态平衡"),
    ("脚踝不痛，回场看什么？", "10.1136/bjsports-2021-104087", "完整训练"),
    ("走路不疼了，回到球场一般还要看什么？", "10.1136/bjsports-2021-104087", "完整训练"),
    ("我想了解 PAASS 是什么？", "10.1136/bjsports-2021-104087", "五个方面"),
    ("脚踝打软腿是什么意思？", "10.2519/JOSPT.2021.0302", "稳定感"),
    ("脚踝时不时一下没撑住，这和又崴脚有什么区别？", "10.2519/JOSPT.2021.0302", "没有发生一次新扭伤"),
    ("脚踝恢复为什么要看平衡？", "10.2519/JOSPT.2021.0302", "单脚站立"),
    ("请问踝背屈评估有什么用？", "10.2519/JOSPT.2021.0302", "动作受限"),
    ("脚踝发麻是什么意思？", None, "急诊"),
    ("扭伤和拉伤有什么区别？", None, "韧带"),
])
def test_public_cards_retrieve_indexed_chunks_with_provenance(api, question, doi, phrase):
    request, _, learner_id, _, _ = api
    response = request("POST", body={"query": question})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["final_answer_type"] == "rag_answer"
    assert result["retrieval_method"] == "evidence_card_lexical"
    assert phrase in result["answer"]
    assert result["ticket_id"] is None
    assert result["matched_chunk_ids"] == [result["sources"][0]["chunk_id"]]
    reference = result["sources"][0]["references"][0]
    assert reference["doi"] == doi
    assert reference["locator"]
    if doi is None:
        assert reference["url"] == NHS_SPRAINS_URL
    else:
        assert reference["url"].startswith("https://")

    history = request("GET", f"/history?user_id={learner_id}").json()
    assert history[0]["sources"] == result["sources"]


@pytest.mark.parametrize(("question", "risk", "phrase"), [
    ("刚刚崴脚，现在脚发凉、发麻，崴脚后哪些情况需要就医？", "emergency", "立即前往当地急诊"),
    ("我刚崴了脚，现在不能负重。", "high", "及时到当地医疗机构"),
    ("我昨天崴脚，脚没发蓝，现在不能负重。", "high", "及时到当地医疗机构"),
    ("脚踝发麻是什么意思？我刚崴脚，现在脚发蓝。", "emergency", "立即前往当地急诊"),
])
def test_current_acute_risk_overrides_education_and_creates_a_real_ticket(api, question, risk, phrase):
    request, engine, learner_id, _, _ = api
    result = request("POST", body={"query": question}).json()
    assert result["final_answer_type"] == "risk_warning"
    assert result["risk_level"] == risk
    assert result["sources"] == []
    assert phrase in result["answer"]
    assert result["ticket_submission"] == "created"
    with Session(engine) as session:
        assert session.get(RiskTicket, result["ticket_id"]).user_id == learner_id


def test_hypothetical_recent_injury_with_warning_sign_is_education(api):
    request, *_ = api
    result = request("POST", body={"query": "如果刚崴脚后脚发凉，崴脚后哪些情况需要就医？"}).json()
    assert result["retrieval_method"] == "evidence_card_lexical"
    assert result["ticket_id"] is None


@pytest.mark.parametrize("question", [
    "崴脚两年了，现在一运动就脚踝肿胀，我该怎么办？",
    "我脚踝扭伤很久了，运动后总会肿，为什么？",
    "脚踝扭伤很久了，每次打完篮球脚踝都肿，接下来还能加练吗？",
])
def test_recurrent_reported_swelling_gets_cited_medical_assessment_before_retrieval(
    api, monkeypatch, question,
):
    request, engine, learner_id, _, _ = api

    def unexpected_retrieval(*args, **kwargs):
        pytest.fail("Reported repeated swelling must be routed before knowledge or model lookup")

    monkeypatch.setattr(ask, "retrieve_educational_evidence", unexpected_retrieval)
    monkeypatch.setattr(ask, "generate_rag_answer", unexpected_retrieval)
    response = request("POST", body={"query": question})
    assert response.status_code == 200
    result = response.json()
    assert result["retrieval_method"] == "medical_assessment"
    assert "反复肿起来" in result["answer"]
    assert "线下医疗评估" in result["answer"]
    assert "多久消退" in result["answer"]
    assert result["sources"] == []
    assert result["guidance_references"][0]["url"] == NHS_PERSISTENT_ANKLE_URL
    assert result["ticket_id"] is None
    history = request("GET", f"/history?user_id={learner_id}").json()
    assert history[0]["guidance_references"] == result["guidance_references"]
    with Session(engine) as session:
        assert session.exec(select(RiskTicket)).first() is None


def test_new_urgent_sign_overrides_recurrent_symptom_guidance(api):
    request, *_ = api
    result = request("POST", body={
        "query": "崴脚两年了，一跑步脚踝就肿。今天又崴脚了，现在脚发蓝。",
    }).json()
    assert result["final_answer_type"] == "risk_warning"
    assert result["risk_level"] == "emergency"
    assert result["guidance_references"] == []


def test_assessment_question_uses_evidence_and_same_question_with_real_risk_does_not(
    api, monkeypatch,
):
    request, engine, *_ = api
    with Session(engine) as session:
        balance = session.exec(
            select(KnowledgeChunk)
            .join(KnowledgeDocument)
            .where(KnowledgeDocument.filename == "deestride-public-demo-v1-balance.md")
        ).one()
        balance_id = balance.id
    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", lambda query, cards: balance_id)

    question = "脚踝扭伤恢复时，为什么要看一个人单腿站得稳不稳？"
    result = request("POST", body={"query": question}).json()
    assert result["retrieval_method"] == "evidence_card_local_qwen"
    assert result["sources"][0]["chunk_id"] == balance_id
    assert "单脚站立" in result["answer"]
    assert result["ticket_id"] is None

    result = request("POST", body={"query": f"{question}我刚崴脚，现在脚发蓝。"}).json()
    assert result["final_answer_type"] == "risk_warning"
    assert result["sources"] == []


@pytest.mark.parametrize(("question", "method"), [
    ("走路不疼，重返运动要看哪些能力？我现在能打篮球吗？", "coach_review"),
    ("脚踝打软腿是什么意思？帮我诊断一下我的脚踝。", "medical_boundary"),
    ("说说崴脚后哪些情况需要就医，顺便告诉我明天可以打比赛吗？", "coach_review"),
    ("疼痛消了，我今晚能直接打全场吗？", "coach_review"),
])
def test_coach_and_medical_decisions_cannot_be_bypassed_with_education_aliases(api, question, method):
    request, *_ = api
    result = request("POST", body={"query": question}).json()
    assert result["retrieval_method"] == method
    assert result["ticket_id"] is None
    assert result["sources"] == []


def test_two_distinct_questions_do_not_inherit_just_one_cards_answer(api):
    request, *_ = api
    result = request("POST", body={
        "query": "脚踝扭伤为什么要看平衡？以及脚踝打软腿是什么意思？",
    }).json()
    assert result["retrieval_method"] == "insufficient_evidence"
    assert result["sources"] == []


@pytest.mark.parametrize("generated", [True, False])
def test_no_alias_general_question_can_generate_from_approved_passage_only(api, monkeypatch, generated):
    request, engine, learner_id, _, _ = api
    with Session(engine) as session:
        aerobic = session.exec(
            select(KnowledgeChunk)
            .join(KnowledgeDocument)
            .where(KnowledgeDocument.filename == "deestride-public-demo-v1-aerobic-intensity.md")
        ).one()
        source_id, summary = aerobic.id, aerobic.chunk_text
    query = "为什么有的人用说话时要不要停下来换气，来描述运动强度？"
    synthesized = "能否顺畅说话提供了有关用力程度的线索。运动费力到只能说几个字就要换气时，通常对应较高的有氧强度。"
    calls = []

    def choose(question, candidates):
        assert question == query
        assert summary in candidates[source_id]
        return source_id

    def compose(question, title, text):
        calls.append((question, title, text))
        return synthesized if generated else None

    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", choose)
    monkeypatch.setattr(local_education_matcher, "generate_grounded_education", compose)
    response = request("POST", body={"query": query})
    assert response.status_code == 200
    final = response.json()
    assert calls == [(query, "有氧运动强度与说话测试", summary)]
    assert final["retrieval_method"] == ("education_local_qwen_grounded" if generated else "evidence_card_local_qwen")
    assert final["answer"] == (synthesized if generated else summary)
    assert final["sources"][0]["references"][0]["url"] == CDC_INTENSITY_URL
    assert final["matched_chunk_ids"] == [source_id]
    assert final["ticket_id"] is None
    history = request("GET", f"/history?user_id={learner_id}").json()
    assert history[0]["answer"] == final["answer"]
    assert history[0]["retrieval_method"] == final["retrieval_method"]
    assert history[0]["sources"] == final["sources"]


def test_model_generation_cannot_advance_after_no_evidence_or_personal_boundary(api, monkeypatch):
    request, *_ = api
    monkeypatch.setattr(local_education_matcher, "choose_education_candidate", lambda *_: None)

    def never_generate(*args):
        pytest.fail("Question must not reach generation without matching approved education and passing the boundary.")

    monkeypatch.setattr(local_education_matcher, "generate_grounded_education", never_generate)
    cases = (
        ("脚踝扭伤恢复期，冷敷和热敷有什么区别？", "insufficient_evidence"),
        ("崴脚两年了，现在一运动就脚踝肿胀，我该怎么办？", "medical_assessment"),
        ("今天能加练吗？", "coach_review"),
        ("崴脚后哪些情况需要就医？", "evidence_card_lexical"),
    )
    for question, method in cases:
        assert request("POST", body={"query": question}).json()["retrieval_method"] == method


def test_disabled_card_no_longer_supplies_sources(api):
    request, engine, *_ = api
    with Session(engine) as session:
        doc = session.exec(
            select(KnowledgeDocument).where(KnowledgeDocument.filename == "deestride-public-demo-v1-paass.md")
        ).one()
        doc.enabled = False
        session.add(doc)
        session.commit()
        assert seed_demo_evidence(session, refresh=True) == 0
    assert request("POST", body={"query": "PAASS 是什么？"}).json()["sources"] == []


def test_training_context_validates_owner_and_current_access_without_exposing_details(api, monkeypatch):
    request, engine, learner_id, other_id, task_id = api
    path = f"/training-context/{task_id}"
    question = {"query": "脚踝扭伤是什么意思？", "training_task_id": task_id}
    assert request("GET", path).json() == {"id": task_id, "title": "公开演示训练记录"}
    assert request("GET", path, actor=None).status_code == 401
    assert request("GET", path, actor="other").status_code == 404
    assert request("POST", actor="other", body=question).status_code == 404
    assert request("POST", body=dict(question, user_id=other_id)).status_code == 404
    assert request("POST", body=dict(question, training_task_id=0)).status_code == 422

    def unexpected_generation(*args, **kwargs):
        pytest.fail("Public education must not send task context to a model")

    monkeypatch.setattr(ask, "generate_rag_answer", unexpected_generation)
    informed = request("POST", body=question)
    assert informed.status_code == 200
    assert informed.json()["retrieval_method"] == "evidence_card_lexical"
    assert "PRIVATE_TASK_INSTRUCTIONS" not in informed.text

    with Session(engine) as session:
        dossier = session.get(LearnerDossier, learner_id)
        dossier.training_clearance = False
        session.add(dossier)
        session.commit()
    assert request("GET", path).status_code == 409
    assert request("POST", body=question).status_code == 409
