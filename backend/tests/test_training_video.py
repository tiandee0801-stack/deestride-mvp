import os
import shutil
import subprocess
from time import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.core.database import get_session
from backend.app.models.auth_session import CoachApproval
from backend.app.models.camps import CampEnrollment, LearnerDossier
from backend.app.models.delivery import DeliveryTask
from backend.app.models.training_video import TrainingVideo
from backend.app.models.user import User
from backend.app.routers import camps, training_video
from backend.app.services.auth_sessions import issue_session
from backend.app.services.camp_access import assign_coach
from backend.app.services.training_video import PoseObservation


@pytest.fixture
def synthetic_mp4(tmp_path, monkeypatch):
    ffmpeg = os.environ.get("ANKLE_FFMPEG") or shutil.which("ffmpeg")
    ffprobe = os.environ.get("ANKLE_FFPROBE") or shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("Set ANKLE_FFMPEG and ANKLE_FFPROBE for the real-media regression.")
    monkeypatch.setenv("ANKLE_FFPROBE", ffprobe)
    path = tmp_path / "synthetic.mp4"
    subprocess.run(
        [
            ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x120:r=4:d=1",
            "-an", "-c:v", "mpeg4", "-movflags", "+faststart", str(path),
        ],
        capture_output=True,
        check=True,
        timeout=10,
    )
    return path.read_bytes()


@pytest.fixture
def video_api(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'video.db'}")
    SQLModel.metadata.create_all(engine)
    media_root = tmp_path / "private-media"
    monkeypatch.setenv("DEESTRIDE_MEDIA_ROOT", str(media_root))
    with Session(engine) as session:
        accounts = {
            name: User(nickname=name, role=role)
            for name, role in {
                "learner": "student", "other_learner": "student",
                "coach": "coach", "other_coach": "coach",
            }.items()
        }
        session.add_all(accounts.values())
        session.flush()
        ids = {name: row.id for name, row in accounts.items()}
        session.add_all([
            CoachApproval(user_id=ids[name], approved_at=int(time()))
            for name in ("coach", "other_coach")
        ])
        session.add_all([
            LearnerDossier(learner_id=ids["learner"], training_clearance=True),
            CampEnrollment(learner_id=ids["learner"], camp="foundation", state="passed"),
        ])
        tasks = [
            DeliveryTask(
                learner_id=ids["learner"], coach_id=ids["coach"], camp="foundation",
                title=title, instructions="Synthetic recording",
            )
            for title in ("Review sample", "Second sample")
        ]
        session.add_all(tasks)
        tokens = {name: issue_session(session, member_id) for name, member_id in ids.items()}
        session.commit()
        ids["task"], ids["task_without_video"] = [task.id for task in tasks]
        assign_coach(session, coach_id=ids["coach"], learner_id=ids["learner"])

    app = FastAPI()
    app.include_router(training_video.router, prefix="/api/training-videos")
    app.include_router(camps.router, prefix="/api/camps")

    def get_isolated_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_isolated_session
    with TestClient(app) as client:
        def request(actor, method, path, **kwargs):
            headers = {"Authorization": f"Bearer {tokens[actor]}"} if actor else {}
            return client.request(method, path, headers=headers, **kwargs)

        yield request, ids, engine, media_root
    engine.dispose()


def upload(request, actor, path, contents, *, mime="video/mp4", **fields):
    return request(
        actor, "POST", path,
        files={"file": ("synthetic.mp4", contents, mime)},
        data=fields,
    )


def test_upload_requires_scope_consent_matching_media_and_playable_file(video_api, synthetic_mp4):
    request, ids, engine, media_root = video_api
    path = f"/api/training-videos/tasks/{ids['task']}"
    assert upload(request, "learner", path, synthetic_mp4).status_code == 422
    assert upload(request, "learner", path, synthetic_mp4, mime="text/plain", coach_consent="true").status_code == 415
    assert upload(request, "learner", path, b"not a media container", coach_consent="true").status_code == 422
    assert upload(request, "learner", path, synthetic_mp4, coach_consent="true", side="left").status_code == 422
    assert upload(request, "other_learner", path, synthetic_mp4, coach_consent="true").status_code == 404
    assert upload(request, "coach", path, synthetic_mp4, coach_consent="true").status_code == 403
    with Session(engine) as session:
        assert session.exec(select(TrainingVideo)).all() == []
    assert list(media_root.iterdir()) == []


def test_manual_video_private_replay_withdrawal_and_camp_revocation(video_api, synthetic_mp4):
    request, ids, engine, media_root = video_api
    path = f"/api/training-videos/tasks/{ids['task']}"
    uploaded = upload(request, "learner", path, synthetic_mp4, coach_consent="true")
    assert uploaded.status_code == 201, uploaded.text
    data = uploaded.json()
    assert data["status"] == "manual" and data["has_overlay"] is False
    assert data["side"] is None and data["result"] is None
    assert request("learner", "GET", path).json() == {"pose_available": False, "videos": [data]}
    resource = f"{path}/{data['id']}"
    replay_path = resource + "/media/original"
    owner_play = request("learner", "GET", replay_path)
    assert owner_play.status_code == 200 and owner_play.content == synthetic_mp4
    assert owner_play.headers["cache-control"] == "private, no-store"
    assert owner_play.headers["x-content-type-options"] == "nosniff"
    learner_param = {"learner_id": ids["learner"]}
    assert request("coach", "GET", replay_path, params=learner_param).content == synthetic_mp4
    assert request("coach", "GET", replay_path).status_code == 404
    assert request("other_coach", "GET", replay_path, params=learner_param).status_code == 403
    assert request("other_learner", "GET", replay_path).status_code == 404
    assert request(None, "GET", replay_path).status_code == 401
    assert request("learner", "GET", resource + "/media/overlay").status_code == 404
    assert request("learner", "POST", resource + "/analyze").status_code == 422
    assert request("other_learner", "DELETE", resource).status_code == 404
    assert request("coach", "DELETE", resource).status_code == 403
    assert upload(request, "learner", path, synthetic_mp4, coach_consent="true").status_code == 409
    assert len(list(media_root.iterdir())) == 1

    revoke = request(
        "coach", "POST", f"/api/camps/learners/{ids['learner']}/foundation/decisions",
        json={"decision": "revoke", "reason": "Synthetic authorization revoked"},
    )
    assert revoke.status_code == 200, revoke.text
    assert request("coach", "GET", replay_path, params=learner_param).status_code == 404
    assert request("learner", "GET", replay_path).content == synthetic_mp4
    assert upload(
        request, "learner", f"/api/training-videos/tasks/{ids['task_without_video']}",
        synthetic_mp4, coach_consent="true",
    ).status_code == 409
    assert request("learner", "DELETE", resource).status_code == 204
    assert request("learner", "DELETE", resource).status_code == 204
    assert request("learner", "GET", replay_path).status_code == 404
    assert request("learner", "GET", path).json()["videos"] == []
    with Session(engine) as session:
        row = session.get(TrainingVideo, data["id"])
        assert row is not None and row.deleted_at is not None
    assert list(media_root.iterdir()) == []


def test_withdrawal_hides_media_even_if_file_cleanup_needs_retry(video_api, synthetic_mp4, monkeypatch):
    request, ids, _, media_root = video_api
    path = f"/api/training-videos/tasks/{ids['task']}"
    response = upload(request, "learner", path, synthetic_mp4, coach_consent="true")
    assert response.status_code == 201, response.text
    video_id = response.json()["id"]
    resource = f"{path}/{video_id}"

    def fail_cleanup(_):
        raise PermissionError("synthetic filesystem failure")

    with monkeypatch.context() as patch:
        patch.setattr(training_video.shutil, "rmtree", fail_cleanup)
        assert request("learner", "DELETE", resource).status_code == 503
    assert (media_root / video_id).is_dir()
    assert request("learner", "GET", resource + "/media/original").status_code == 404
    assert request("learner", "DELETE", resource).status_code == 204
    assert not (media_root / video_id).exists()


def test_insufficient_pose_quality_suppresses_inferred_count():
    observation = PoseObservation(
        quality="unusable", repCount=8, analyzedFrames=32, validFrames=0, coverage=0,
        warnings=["Synthetic insufficient evidence"], overlayVideo="overlay.mp4",
    )
    assert observation.for_display()["repCount"] is None
