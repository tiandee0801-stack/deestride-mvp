import json
from pathlib import Path
import subprocess
import sys

from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.models.delivery import DeliveryLesson, DeliveryLessonPublication


def sample_lesson(**changes):
    return {
        "code": "example-foundation",
        "version": 1,
        "camp": "foundation",
        "title": "Synthetic recording guide",
        "body": "Demonstration data explaining where to find the feedback form.",
        "source_reference": "synthetic-training-notes.md",
        "source_version": "2026-11-01",
        "author": "Synthetic Author",
        "reviewed_by": "Synthetic Reviewer",
        "reviewed_at": "2026-11-02T10:30:00+08:00",
        "approval_reference": "synthetic-review-001",
        "approved": True,
        **changes,
    }


def test_local_publication_is_explicit_approved_immutable_and_atomic(tmp_path):
    db = tmp_path / "catalog.db"
    path = tmp_path / "reviewed.json"
    engine = create_engine(f"sqlite:///{db}")
    SQLModel.metadata.create_all(engine)
    root = Path(__file__).resolve().parents[2]

    def run(*rows, apply=False):
        path.write_text(json.dumps({"schema_version": 1, "lessons": rows}), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable, "-m", "backend.scripts.publish_delivery_catalog",
                str(path), "--database", str(db), *(["--apply"] if apply else []),
            ],
            cwd=root, capture_output=True, text=True, timeout=15,
        )

    original = sample_lesson()
    preview = run(original)
    assert preview.returncode == 0, preview.stderr
    with Session(engine) as session:
        assert session.exec(select(DeliveryLesson)).all() == []

    for row in (
        {**original, "approved": False},
        {**original, "reviewed_by": ""},
        {**original, "allows_limited_calf": True},
        {**original, "camp": "return_to_sport"},
    ):
        refused = run(row, apply=True)
        assert refused.returncode != 0
        assert original["body"] not in refused.stderr

    imported = run(original, apply=True)
    assert imported.returncode == 0, imported.stderr
    repeated = run(original, apply=True)
    assert repeated.returncode == 0, repeated.stderr
    assert "Preserved 1 existing versions" in repeated.stdout

    conflict = run(
        {**original, "body": "Must not replace a reviewed version"},
        sample_lesson(code="example-extra"), apply=True,
    )
    assert conflict.returncode != 0
    replacement = run(sample_lesson(version=3, title="Revised synthetic guide"), apply=True)
    assert replacement.returncode == 0, replacement.stderr
    assert run(sample_lesson(version=2), apply=True).returncode != 0

    with Session(engine) as session:
        rows = session.exec(select(DeliveryLesson).order_by(DeliveryLesson.version)).all()
        assert [(row.code, row.version) for row in rows] == [
            ("example-foundation", 1), ("example-foundation", 3),
        ]
        assert rows[0].body == original["body"]
        review = session.get(DeliveryLessonPublication, rows[0].id)
        assert review is not None and review.reviewed_by == original["reviewed_by"]
    engine.dispose()
