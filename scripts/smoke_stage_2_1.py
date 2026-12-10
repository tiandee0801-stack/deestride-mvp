"""Verify a sourced answer from a real loopback Qwen model on synthetic data."""

import argparse
import json
import os
import sys
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.app.core.database import get_session
from backend.app.routers import ask, users
from backend.app.services.educational_evidence import CDC_INTENSITY_URL
from backend.app.services.local_education_matcher import _loopback_endpoint
from backend.scripts.seed_demo_evidence import seed_demo_evidence

_QUERY = "做有氧时还能聊天但唱歌有点费劲，这种说话表现一般对应什么强度？"
_GENERATED = "education_local_qwen_grounded"


def _register_synthetic_learner(client: TestClient, label: str) -> tuple[int, dict[str, str]]:
    response = client.post("/api/users/register", json={
        "nickname": f"Qwen smoke learner {label}",
        "password": token_urlsafe(18),
        "session_transport": "bearer",
    })
    response.raise_for_status()
    payload = response.json()
    return payload["user"]["id"], {"Authorization": f"Bearer {payload['token']}"}


def smoke() -> dict[str, object]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    app = FastAPI()
    app.include_router(users.router, prefix="/api/users")
    app.include_router(ask.router, prefix="/api/ask")

    def isolated_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = isolated_session
    try:
        SQLModel.metadata.create_all(engine)
        with Session(engine) as session:
            seed_demo_evidence(session)
        with TestClient(app) as client:
            learner_id, auth = _register_synthetic_learner(client, "A")
            started = monotonic()
            response = client.post("/api/ask", headers=auth, json={"query": _QUERY})
            elapsed = monotonic() - started
            response.raise_for_status()
            answer = response.json()
            method = answer["retrieval_method"]
            if method != _GENERATED:
                raise RuntimeError(f"Expected real Qwen generation, received {method}.")
            if "中等" not in answer["answer"] or not answer["log_id"]:
                raise RuntimeError("Generated answer or persisted log is missing the expected result.")
            if not any(
                reference.get("url") == CDC_INTENSITY_URL
                for source in answer["sources"] for reference in source["references"]
            ):
                raise RuntimeError("The generated answer did not include the CDC source.")

            params = {"user_id": learner_id}
            history = client.get("/api/ask/history", headers=auth, params=params)
            history.raise_for_status()
            item = next((item for item in history.json() if item["id"] == answer["log_id"]), None)
            if item is None or any(item[key] != answer[key] for key in ("retrieval_method", "answer", "sources")):
                raise RuntimeError("The learner did not recover the answer and source from history.")

            _, other_auth = _register_synthetic_learner(client, "B")
            unauthorized = client.get("/api/ask/history", headers=other_auth, params=params)
            if unauthorized.status_code != 404:
                raise RuntimeError("The other learner could access the history.")
    finally:
        engine.dispose()
    return {
        "result": "passed",
        "retrieval_method": method,
        "source": "CDC",
        "history_readback": True,
        "other_learner_http_status": unauthorized.status_code,
        "answer_elapsed_seconds": round(elapsed, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    if _loopback_endpoint(os.getenv("DEESTRIDE_QWEN_URL", "")) is None:
        parser.error("Set DEESTRIDE_QWEN_URL to a running loopback /v1/chat/completions endpoint.")
    os.environ["LLM_PROVIDER"] = "template"
    print(json.dumps(smoke(), ensure_ascii=False))


if __name__ == "__main__":
    main()
