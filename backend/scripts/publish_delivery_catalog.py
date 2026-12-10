"""Validate or publish reviewed training lessons from a local JSON manifest."""

import json
import sqlite3
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StringConstraints,
    ValidationError, field_validator, model_validator,
)
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, create_engine, select

from backend.app.models.camps import utc_now
from backend.app.models.delivery import DeliveryLesson, DeliveryLessonPublication

MAX_MANIFEST_BYTES = 3 * 1024 * 1024
CALF_LESSON_CODE = "rebuild-module-3-calf-observation"
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ReviewedLesson(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    version: int = Field(strict=True, gt=0, le=2_147_483_647)
    camp: Literal["foundation", "rebuild"]
    title: ShortText
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24000)]
    shared_with_return: StrictBool = False
    allows_limited_calf: StrictBool = False
    source_reference: Reference
    source_version: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    author: ShortText
    reviewed_by: ShortText
    reviewed_at: AwareDatetime
    approval_reference: Reference
    approved: StrictBool

    @field_validator("reviewed_at")
    @classmethod
    def review_in_utc(cls, reviewed_at: datetime) -> datetime:
        if reviewed_at > utc_now():
            raise ValueError("review time must not be in the future")
        return reviewed_at.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_publication(self) -> "ReviewedLesson":
        if not self.approved:
            raise ValueError("publication requires explicit approval of this lesson version")
        if self.allows_limited_calf and (
            self.camp != "rebuild" or self.code != CALF_LESSON_CODE
        ):
            raise ValueError("automatic observation is reserved for the reviewed rebuild module 3 lesson")
        return self


class CatalogManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    lessons: list[ReviewedLesson] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_versions(self) -> "CatalogManifest":
        keys = [(row.code, row.version) for row in self.lessons]
        if len(set(keys)) != len(keys):
            raise ValueError("the same lesson version appears more than once")
        return self


_LESSON_FIELDS = {
    "code", "version", "camp", "title", "body", "shared_with_return", "allows_limited_calf",
}
_PROVENANCE_FIELDS = {
    "source_reference", "source_version", "author", "reviewed_by", "reviewed_at",
    "approval_reference",
}


def _manifest_digest(row: ReviewedLesson) -> str:
    payload = json.dumps(
        row.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return sha256(payload.encode("utf-8")).hexdigest()


def _publication_plan(
    session: Session, manifest: CatalogManifest
) -> list[tuple[ReviewedLesson, str]]:
    codes = {row.code for row in manifest.lessons}
    existing = {
        (row.code, row.version): row for row in session.exec(
            select(DeliveryLesson).where(DeliveryLesson.code.in_(codes))
        )
    }
    last: dict[str, tuple[int, str]] = {}
    for (code, version), row in existing.items():
        if version > last.get(code, (0, ""))[0]:
            last[code] = (version, row.camp)

    pending = []
    for row in sorted(manifest.lessons, key=lambda lesson: (lesson.code, lesson.version)):
        existing_lesson = existing.get((row.code, row.version))
        digest = _manifest_digest(row)
        if existing_lesson is not None:
            publication = session.get(DeliveryLessonPublication, existing_lesson.id)
            if (
                publication is None or publication.manifest_digest != digest
                or any(
                    getattr(existing_lesson, key) != value
                    for key, value in row.model_dump(include=_LESSON_FIELDS).items()
                )
            ):
                raise ValueError(f"{row.code} v{row.version} already exists as a different immutable version")
            continue
        previous_version, previous_camp = last.get(row.code, (0, row.camp))
        if previous_camp != row.camp or row.version <= previous_version:
            raise ValueError(f"{row.code} v{row.version} must increase the version within the existing camp")
        pending.append((row, digest))
        last[row.code] = (row.version, row.camp)
    return pending


def publish_manifest(
    session: Session, manifest: CatalogManifest, *, apply: bool = False
) -> tuple[int, int]:
    if apply:
        # The operator entry uses SQLite only. Lock before validating version history.
        session.exec(text("BEGIN IMMEDIATE"))
    pending = _publication_plan(session, manifest)
    if apply:
        for row, digest in pending:
            lesson = DeliveryLesson(**row.model_dump(include=_LESSON_FIELDS))
            session.add(lesson)
            session.flush()
            assert lesson.id is not None
            session.add(DeliveryLessonPublication(
                lesson_id=lesson.id,
                manifest_digest=digest,
                **row.model_dump(include=_PROVENANCE_FIELDS),
            ))
        session.commit()
    return len(pending), len(manifest.lessons) - len(pending)


def _read_manifest(path: Path) -> CatalogManifest:
    if path.suffix.lower() != ".json" or not path.is_file():
        raise ValueError("select a regular local .json manifest")
    with path.open("rb") as stream:
        content = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(content) > MAX_MANIFEST_BYTES:
        raise ValueError("manifest exceeds 3 MiB")
    return CatalogManifest.model_validate(json.loads(content, object_pairs_hook=_unique_fields))


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("manifest contains duplicate JSON keys")
    return fields


def _database_path(value: Path) -> Path:
    path = value.expanduser().resolve()
    if not path.is_file() or path.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
        raise ValueError("select an existing local SQLite database file")
    return path


def main() -> None:
    parser = ArgumentParser(
        description=__doc__,
        epilog="Use --schema for manifest fields. Preview is read-only. --apply writes to the selected local file.",
    )
    parser.add_argument("manifest", type=Path, nargs="?")
    parser.add_argument("--database", type=Path, help="Explicit isolated local SQLite file")
    parser.add_argument("--apply", action="store_true", help="Persist the validated catalog")
    parser.add_argument("--schema", action="store_true", help="Print the accepted JSON schema")
    args = parser.parse_args()
    if args.schema:
        print(json.dumps(CatalogManifest.model_json_schema(), ensure_ascii=False, indent=2))
        return
    if args.manifest is None or args.database is None:
        parser.error("provide a reviewed JSON manifest and --database")

    try:
        manifest = _read_manifest(args.manifest)
        database = _database_path(args.database)
        mode = "rw" if args.apply else "ro"
        engine = create_engine(
            "sqlite://", creator=lambda: sqlite3.connect(f"{database.as_uri()}?mode={mode}", uri=True)
        )
        try:
            with Session(engine) as session:
                schema = inspect(session.connection())
                if not all(schema.has_table(model.__tablename__) for model in (
                    DeliveryLesson, DeliveryLessonPublication,
                )):
                    raise ValueError("apply the additive delivery schema before publishing")
                added, unchanged = publish_manifest(session, manifest, apply=args.apply)
        finally:
            engine.dispose()
    except ValidationError as error:
        issues = "\n".join(
            f"{'.'.join(map(str, issue['loc']))}: {issue['msg']}"
            for issue in error.errors(include_input=False, include_url=False)
        )
        parser.error(issues)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    except SQLAlchemyError:
        parser.error("could not read or write the selected SQLite catalog")
    action = "Published" if args.apply else "Ready to publish"
    print(f"{action} {added} reviewed versions. Preserved {unchanged} existing versions.")


if __name__ == "__main__":
    main()
