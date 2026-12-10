"""Authenticated uploads and replay for assigned training tasks."""
import json
import shutil
from datetime import timezone
from pathlib import Path
from time import time
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.training_video import TrainingVideo, utc_now
from backend.app.models.user import User
from backend.app.services.access import CurrentUser, LearnerUser
from backend.app.services.auth_constants import COACH_ROLE
from backend.app.services.camp_access import _lock_learner, require_service_coach_access
from backend.app.services.delivery import authorize_delivery_task, delivery_task_is_active
from backend.app.services.training_video import (
    LEASE_SECONDS,
    MAX_BYTES,
    displayed_status,
    pose_available,
    probe_video,
    run_pose,
    video_folder,
)

router = APIRouter(tags=["training videos"])
Database = Annotated[Session, Depends(get_session)]
PRIVATE_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
MEDIA_TYPES = {"video/mp4", "video/quicktime"}


def _task(session: Session, actor: User, task_id: int, learner_id: int | None, *, write: bool = False):
    coach = actor if actor.role == COACH_ROLE else None
    if actor.id is None or (coach and learner_id is None) or (not coach and learner_id not in (None, actor.id)):
        raise HTTPException(status_code=404, detail="找不到这条训练任务")
    assert actor.id is not None
    task = authorize_delivery_task(
        session, learner_id=learner_id if coach else actor.id, task_id=task_id, coach=coach, write=write
    )
    if coach:
        require_service_coach_access(session, coach, task.learner_id)
        if not delivery_task_is_active(session, task):
            raise HTTPException(status_code=404, detail="这段视频当前无法授权查看")
    return task


def _video(session: Session, task_id: int, video_id: str) -> TrainingVideo:
    row = session.get(TrainingVideo, video_id)
    if row is None or row.task_id != task_id or row.deleted_at is not None:
        raise HTTPException(status_code=404, detail="视频不存在或已撤回")
    return row


def _public_view(row: TrainingVideo) -> dict:
    overlay = False
    if row.result_json and row.run_id:
        overlay = (video_folder(row.id) / ("run-" + row.run_id) / "overlay.mp4").is_file()
    return {
        "id": row.id, "status": displayed_status(row), "side": row.side,
        "duration_seconds": row.duration_seconds,
        "uploaded_at": row.uploaded_at.replace(tzinfo=timezone.utc) if row.uploaded_at.tzinfo is None else row.uploaded_at,
        "result": json.loads(row.result_json) if row.result_json else None, "has_overlay": overlay,
    }


@router.get("/tasks/{task_id}")
def list_videos(
    task_id: int, actor: CurrentUser, session: Database, response: Response, learner_id: int | None = None,
):
    response.headers.update(PRIVATE_HEADERS)
    task = _task(session, actor, task_id, learner_id)
    rows = session.exec(select(TrainingVideo).where(
        TrainingVideo.task_id == task.id, TrainingVideo.deleted_at.is_(None),
    ).order_by(TrainingVideo.uploaded_at)).all()
    return {"pose_available": task.allows_limited_calf and pose_available(), "videos": [_public_view(row) for row in rows]}


def _save_upload(file: UploadFile, destination: Path) -> None:
    total = 0
    with destination.open("xb") as stream:
        while data := file.file.read(256 * 1024):
            total += len(data)
            if total > MAX_BYTES:
                raise HTTPException(status_code=413, detail="视频请控制在 32MB 内")
            stream.write(data)


@router.post("/tasks/{task_id}", status_code=201)
def upload_video(
    task_id: int, actor: LearnerUser, session: Database,
    file: Annotated[UploadFile, File()],
    coach_consent: Annotated[bool, Form()] = False,
    side: Annotated[Literal["left", "right"] | None, Form()] = None,
):
    task = _task(session, actor, task_id, None)
    if not coach_consent:
        raise HTTPException(status_code=422, detail="请确认仅本人与授权教练可查看本次视频")
    if file.content_type not in MEDIA_TYPES:
        raise HTTPException(status_code=415, detail="请上传 MP4 或 MOV")
    if side and not task.allows_limited_calf:
        raise HTTPException(status_code=422, detail="本训练卡仅支持人工视频观察")
    video_id = uuid4().hex
    folder = video_folder(video_id)
    folder.mkdir(mode=0o700)
    media_type = file.content_type
    destination = folder / ("original.mov" if media_type == "video/quicktime" else "original.mp4")
    committed = False
    try:
        _save_upload(file, destination)
        try:
            duration = probe_video(destination)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        task = _task(session, actor, task_id, None, write=True)
        open_video = session.exec(select(TrainingVideo.id).where(
            TrainingVideo.task_id == task.id, TrainingVideo.deleted_at.is_(None),
        )).first()
        if open_video:
            raise HTTPException(status_code=409, detail="请先撤回这一任务已有的视频再更换")
        row = TrainingVideo(
            id=video_id, task_id=task_id, learner_id=task.learner_id, media_type=media_type,
            side=side, duration_seconds=duration,
        )
        session.add(row)
        session.commit()
        committed = True
        return _public_view(row)
    finally:
        if not committed:
            shutil.rmtree(folder, ignore_errors=True)


@router.post("/tasks/{task_id}/{video_id}/analyze", status_code=202)
def analyze_video(
    task_id: int, video_id: str, background: BackgroundTasks, actor: LearnerUser, session: Database,
):
    task = _task(session, actor, task_id, None, write=True)
    row = _video(session, task_id, video_id)
    if not task.allows_limited_calf or not row.side:
        raise HTTPException(status_code=422, detail="仅指定提踵训练卡可进行自动观察")
    if not pose_available():
        raise HTTPException(status_code=503, detail="本机自动观察暂不可用，视频仍可供授权教练查看")
    if displayed_status(row) == "running":
        return _public_view(row)
    if row.status in ("observed", "manual_review"):
        raise HTTPException(status_code=409, detail="该视频已有观察结果，需要重拍时可先撤回")
    previous_run = row.run_id
    row.run_id = uuid4().hex
    row.lease_until = int(time()) + LEASE_SECONDS
    row.status = "running"
    row.result_json = None
    session.add(row)
    session.commit()
    if previous_run:
        shutil.rmtree(video_folder(row.id) / ("run-" + previous_run), ignore_errors=True)
    background.add_task(run_pose, row.id, row.run_id)
    return _public_view(row)


@router.get("/tasks/{task_id}/{video_id}/media/{variant}")
def get_video(
    task_id: int, video_id: str, variant: Literal["original", "overlay"],
    actor: CurrentUser, session: Database, learner_id: int | None = None,
):
    _task(session, actor, task_id, learner_id)
    row = _video(session, task_id, video_id)
    folder = video_folder(row.id)
    path, content_type = _media_path(folder, row, variant)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="视频暂不可用")
    return FileResponse(path, media_type=content_type, headers=PRIVATE_HEADERS)


def _media_path(folder: Path, row: TrainingVideo, variant: str) -> tuple[Path, str]:
    if variant == "original":
        name = "original.mov" if row.media_type == "video/quicktime" else "original.mp4"
        return folder / name, row.media_type
    if row.run_id and row.result_json:
        return folder / ("run-" + row.run_id) / "overlay.mp4", "video/mp4"
    raise HTTPException(status_code=404, detail="骨骼回放暂不可用")


@router.delete("/tasks/{task_id}/{video_id}", status_code=204)
def withdraw_video(task_id: int, video_id: str, actor: LearnerUser, session: Database):
    _task(session, actor, task_id, None)
    assert actor.id is not None
    _lock_learner(session, actor.id)
    row = session.get(TrainingVideo, video_id)
    if row is None or row.task_id != task_id:
        raise HTTPException(status_code=404, detail="视频不存在")
    if row.deleted_at is None:
        row.deleted_at = utc_now()
        row.result_json = None
        row.lease_until = None
        row.status = "deleted"
        session.add(row)
        session.commit()
    folder = video_folder(row.id)
    try:
        shutil.rmtree(folder)
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise HTTPException(status_code=503, detail="视频访问已撤回，文件清理尚未完成，可以重试。") from exc
