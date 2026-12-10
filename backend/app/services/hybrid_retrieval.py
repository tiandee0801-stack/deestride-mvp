"""Opt-in local semantic recall, rank fusion, and reranking for approved knowledge."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite, sqrt
from pathlib import Path

from sqlmodel import Session

from backend.app.models.knowledge import KnowledgeChunk
from backend.app.services.chunk_retriever import (
    ChunkRetrievalItem,
    _extract_keywords,
    retrieval_candidate_rows_stmt,
    retrieve_chunks,
)

logger = logging.getLogger(__name__)
VECTOR_MIN_SCORE = 0.60
MAX_CANDIDATES = 12
RRF_CONSTANT = 60
STAGE_TERMS = {
    "protection": "基础复训 训练许可",
    "mobility": "基础活动 恢复",
    "strength": "足踝力量 能力重建",
    "balance": "单脚控制 能力重建",
    "return_to_sport": "专项运动 重返运动",
    "foundation": "基础复训 训练记录",
    "rebuild": "运动能力重建 阶段训练",
}


@dataclass
class SearchResult:
    items: list[ChunkRetrievalItem]
    method: str
    rewritten_query: str | None = None
    ranking_scores: dict[int, float] | None = None


def rewrite_query(query: str, context: dict) -> str:
    stage = str(context.get("current_stage") or "").lower().strip()
    terms = STAGE_TERMS.get(stage) or STAGE_TERMS.get(context.get("service_camp"))
    personal = any(word in query for word in ("我", "现在", "当前", "目前", "今天"))
    return f"{query}\n训练阶段：{terms}" if terms and personal else query


@lru_cache(maxsize=2)
def _load_model(path: str, *, rerank: bool = False):
    from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer
    if not Path(path).is_dir():
        raise ValueError("model path must be an existing local directory")
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    model_class = AutoModelForSequenceClassification if rerank else AutoModel
    model = model_class.from_pretrained(path, local_files_only=True)
    return tokenizer, model.eval()


def embedding_model_tag(path: str) -> str:
    model_dir = Path(path).resolve()
    weights = model_dir / "model.safetensors"
    revision = weights.resolve().name if weights.is_file() else model_dir.name
    return f"{model_dir.name}/{revision}"


def embed_texts(texts: list[str], path: str, *, query: bool = False) -> list[list[float]]:
    import torch
    from torch.nn.functional import normalize
    tokenizer, model = _load_model(path)
    if query:
        texts = [f"为这个句子生成表示以用于检索相关文章：{item}" for item in texts]
    tokens = tokenizer(texts, padding=True, truncation=True, max_length=384, return_tensors="pt")
    with torch.inference_mode():
        return normalize(model(**tokens).last_hidden_state[:, 0], dim=1).tolist()


def _read_embedding(chunk: KnowledgeChunk, tag: str, size: int) -> list[float] | None:
    if not chunk.embedding:
        return None
    try:
        data = json.loads(chunk.embedding)
        vector = data["vector"]
        if data["model"] == tag and len(vector) == size and all(isfinite(x) for x in vector):
            return vector
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return None


def _semantic_score(a: list[float], b: list[float]) -> float:
    denominator = sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / denominator if denominator else 0.0


def _rerank(query: str, items: list[ChunkRetrievalItem], fusion_scores: dict[int, float]):
    path = os.environ.get("DEESTRIDE_RERANK_MODEL")
    if path and items:
        try:
            import torch
            tokenizer, model = _load_model(path, rerank=True)
            tokens = tokenizer(
                [query] * len(items),
                [f"{i.section_title or ''}\n{i.chunk_text}" for i in items],
                padding=True, truncation=True, max_length=384, return_tensors="pt",
            )
            with torch.inference_mode():
                scores = model(**tokens).logits.squeeze(-1).tolist()
            if len(scores) == len(items) and all(isinstance(score, (float, int)) and isfinite(score) for score in scores):
                scored = dict(zip((item.chunk_id for item in items), scores, strict=True))
                return sorted(items, key=lambda item: -scored[item.chunk_id]), scored, "model"
        except (ImportError, OSError, RuntimeError, ValueError, TypeError):
            logger.warning("Local reranker unavailable; using deterministic reranking")

    terms = set(_extract_keywords(query))
    ranked = {}
    for item in items:
        title = f"{item.title} {item.section_title or ''}".lower()
        title_overlap = sum(term in title for term in terms) / max(1, len(terms))
        ranked[item.chunk_id] = fusion_scores[item.chunk_id] + title_overlap / (RRF_CONSTANT * 4)
    return sorted(items, key=lambda item: -ranked[item.chunk_id]), ranked, "rules"


def retrieve_for_learner(session: Session, query: str, context: dict) -> SearchResult:
    rewritten = rewrite_query(query, context)
    model_path = os.environ.get("DEESTRIDE_EMBEDDING_MODEL")
    if not model_path:
        return SearchResult(retrieve_chunks(query, session, top_k=3).results, "lexical_chunk")
    lexical = retrieve_chunks(query, session, top_k=MAX_CANDIDATES).results
    tag = embedding_model_tag(model_path)
    try:
        vector = embed_texts([rewritten], model_path, query=True)[0]
    except (ImportError, OSError, RuntimeError, ValueError, IndexError):
        logger.warning("Local embeddings unavailable; using lexical recall")
        return SearchResult(lexical[:3], "lexical_chunk")

    semantic: list[ChunkRetrievalItem] = []
    for chunk, document in session.exec(retrieval_candidate_rows_stmt()):
        chunk_vector = _read_embedding(chunk, tag, len(vector))
        if chunk_vector is None:
            continue
        confidence = _semantic_score(vector, chunk_vector)
        if confidence < VECTOR_MIN_SCORE:
            continue
        semantic.append(ChunkRetrievalItem(
            chunk_id=chunk.id, doc_id=document.id, title=document.title, filename=document.filename,
            doc_type=document.doc_type, section_title=chunk.section_title, chunk_text=chunk.chunk_text,
            score=confidence, match_reason="local_semantic", metadata_json=chunk.metadata_json,
        ))
    if not semantic:
        return SearchResult(lexical[:3], "lexical_chunk", rewritten if rewritten != query else None)

    semantic.sort(key=lambda item: (-item.score, item.chunk_id))
    candidates = {}
    fusion: dict[int, float] = {}
    for listing in (lexical, semantic[:MAX_CANDIDATES]):
        for rank, item in enumerate(listing, start=1):
            key = item.chunk_id
            fusion[key] = fusion.get(key, 0.0) + 1 / (RRF_CONSTANT + rank)
            best = candidates.get(key)
            if best is None or item.score > best.score:
                candidates[key] = item
    fused = [candidates[key] for key in sorted(fusion, key=lambda key: (-fusion[key], key))[:MAX_CANDIDATES]]
    ranked, scores, mode = _rerank(query, fused, fusion)
    return SearchResult(ranked[:3], f"hybrid_rrf_{mode}", rewritten if rewritten != query else None, scores)
