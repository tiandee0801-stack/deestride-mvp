"""Index local vectors for reviewed/enabled documents using an on-disk model."""
import json
import os

from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.services.chunk_retriever import retrieval_candidate_rows_stmt
from backend.app.services.hybrid_retrieval import embed_texts, embedding_model_tag


def main() -> None:
    path = os.environ["DEESTRIDE_EMBEDDING_MODEL"]
    model = embedding_model_tag(path)
    with Session(get_engine()) as session:
        rows = [chunk for chunk, _ in session.exec(retrieval_candidate_rows_stmt())]
        for start in range(0, len(rows), 16):
            batch = rows[start:start + 16]
            vectors = embed_texts([chunk.chunk_text for chunk in batch], path)
            for chunk, vector in zip(batch, vectors, strict=True):
                chunk.embedding = json.dumps({"model": model, "vector": vector}, allow_nan=False)
                session.add(chunk)
            session.commit()
    print(f"Indexed {len(rows)} approved chunks with the local embedding model.")


if __name__ == "__main__":
    main()
