"""Private filesystem storage and a bounded local pose runner."""
import json
import logging
import math
import os
import shutil
import signal
import subprocess
from pathlib import Path
from time import time

from pydantic import BaseModel, Field
from sqlalchemy import update
from sqlmodel import Session

from backend.app.core.database import get_engine
from backend.app.models.delivery import DeliveryTask
from backend.app.models.training_video import TrainingVideo
from backend.app.services.camp_access import _lock_learner
from backend.app.services.delivery import delivery_task_is_active

logger = logging.getLogger(__name__)
_BACKEND = Path(__file__).resolve().parents[2]
MAX_BYTES = 32 * 1024 * 1024
MAX_SECONDS = 30
MAX_RUN_SECONDS = 240
LEASE_SECONDS = MAX_RUN_SECONDS + 30


class PoseObservation(BaseModel):
    quality: str = Field(pattern=r"^(usable|limited|unusable)$")
    repCount: int | None = Field(default=None, ge=0, le=240)
    analyzedFrames: int = Field(ge=0, le=240)
    validFrames: int = Field(ge=0, le=240)
    coverage: float = Field(ge=0, le=1)
    warnings: list[str] = Field(default_factory=list, max_length=20)
    overlayVideo: str | None = None

    def for_display(self) -> dict:
        payload = self.model_dump(exclude={"overlayVideo"})
        if self.quality != "usable":
            payload["repCount"] = None
        return payload


def video_root() -> Path:
    root = Path(os.environ.get("DEESTRIDE_MEDIA_ROOT", str(_BACKEND / "data" / "private_training_media")))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def video_folder(video_id: str) -> Path:
    return video_root() / video_id


def pose_available() -> bool:
    return all(os.environ.get(key) for key in ("DEESTRIDE_POSE_PYTHON", "ANKLE_MMPOSE_ROOT", "ANKLE_FFMPEG"))


def probe_video(path: Path) -> float:
    ffprobe = os.environ.get("ANKLE_FFPROBE") or shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("本机视频校验暂不可用")
    try:
        probe = subprocess.run([
            ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
            "-select_streams", "v:0", "-show_entries",
            "stream=width,height:format=format_name,duration", "-of", "json", str(path)
        ], capture_output=True, timeout=15, check=True)
        data = json.loads(probe.stdout)
        meta = data["format"]
        image = data["streams"][0]
        if "mp4" not in meta["format_name"].split(","):
            raise ValueError
        width, height = int(image["width"]), int(image["height"])
        duration = float(meta["duration"])
        if not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
            raise ValueError
        if not 120 <= min(width, height) <= max(width, height) <= 4096:
            raise ValueError
        return duration
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("请上传可播放的 MP4 或 MOV，时长不超过 30 秒，分辨率不超过 4K。") from exc


def _run_worker(source: Path, output: Path, side: str) -> PoseObservation:
    python = os.environ["DEESTRIDE_POSE_PYTHON"]
    command = [
        python, str(_BACKEND / "pose_engine" / "analyze_video.py"), "--input", str(source),
        "--output", str(output), "--side", side
    ]
    with subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    ) as worker:
        try:
            if worker.wait(timeout=MAX_RUN_SECONDS) != 0:
                raise ValueError("姿态分析未完成")
        except subprocess.TimeoutExpired:
            try:
                os.killpg(worker.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            worker.wait()
            raise
    result = output / "result.json"
    if result.stat().st_size > 256 * 1024:
        raise ValueError("姿态结果格式无效")
    return PoseObservation.model_validate_json(result.read_bytes())


def _normalize_original(video: TrainingVideo) -> Path:
    return video_folder(video.id) / ("original.mov" if video.media_type == "video/quicktime" else "original.mp4")


def run_pose(video_id: str, run_id: str) -> None:
    output = video_folder(video_id) / ("run-" + run_id)
    accepted = False
    try:
        with Session(get_engine()) as session:
            video = session.get(TrainingVideo, video_id)
            if video is None or video.deleted_at or video.run_id != run_id or not video.side:
                return
            task = session.get(DeliveryTask, video.task_id)
            if task is None or not delivery_task_is_active(session, task):
                video.status = "interrupted"
                video.lease_until = None
                session.add(video)
                session.commit()
                return
            source, side, learner_id, task_id = _normalize_original(video), video.side, video.learner_id, video.task_id
        try:
            observation = _run_worker(source, output, side)
            serialized = json.dumps(observation.for_display(), ensure_ascii=False, allow_nan=False)
            status = "observed" if observation.quality == "usable" else "manual_review"
            if observation.overlayVideo != "overlay.mp4":
                (output / "overlay.mp4").unlink(missing_ok=True)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError):
            status, serialized = "failed", None

        with Session(get_engine()) as session:
            _lock_learner(session, learner_id)
            task = session.get(DeliveryTask, task_id)
            if task is None or not delivery_task_is_active(session, task):
                status, serialized = "interrupted", None
            change = session.exec(
                update(TrainingVideo).where(
                    TrainingVideo.id == video_id, TrainingVideo.run_id == run_id,
                    TrainingVideo.deleted_at.is_(None),
                ).values(status=status, result_json=serialized, lease_until=None)
            )
            session.commit()
            accepted = bool(change.rowcount) and status in ("observed", "manual_review")
    except Exception:
        logger.warning("Unable to store the local pose result")
    finally:
        if accepted:
            # The application only serves the protected overlay, not worker intermediates.
            for name in ("result.json", "observations.json", "poster.jpg", "progress.json"):
                (output / name).unlink(missing_ok=True)
            shutil.rmtree(output / "_frames", ignore_errors=True)
        else:
            shutil.rmtree(output, ignore_errors=True)
            try:
                output.parent.rmdir()
            except OSError:
                pass


def displayed_status(video: TrainingVideo) -> str:
    if video.status == "running" and (video.lease_until or 0) <= int(time()):
        return "interrupted"
    return video.status
