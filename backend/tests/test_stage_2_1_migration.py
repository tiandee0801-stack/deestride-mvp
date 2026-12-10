from sqlalchemy import inspect
from sqlmodel import Session, create_engine

from backend.app.models import TrainingLog, User
from backend.scripts import migrate_stage_2_1


def test_additive_access_schema_keeps_legacy_references(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.sqlite3'}")
    User.__table__.create(engine)
    TrainingLog.__table__.create(engine)
    with Session(engine) as session:
        session.add(User(id=417, nickname="QA legacy learner", role="student"))
        session.add(TrainingLog(id=509, user_id=417, title="QA historical training"))
        session.commit()
    monkeypatch.setattr(migrate_stage_2_1, "get_engine", lambda: engine)
    migrate_stage_2_1.create_stage_tables()
    migrate_stage_2_1.create_stage_tables()
    assert {model.__tablename__ for model in migrate_stage_2_1.STAGE_TABLES}.issubset(
        inspect(engine).get_table_names()
    )
    with Session(engine) as session:
        assert session.get(TrainingLog, 509).user_id == 417
        assert session.get(User, 417).nickname == "QA legacy learner"
    engine.dispose()
