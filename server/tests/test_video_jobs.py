"""Whole video files: processed at the detector's speed, results reused, upload and REST routes."""
import time
from types import SimpleNamespace

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.api import rest
from app.core.detector import Detection
from app.core.video_jobs import VideoJobs, clock, make_summary
from app.main import create_app
from app.models.schemas import Settings
from tests.test_warnings import box_for


def write_video(path, seconds=2.0, fps=30, size=(320, 180)):
    """A small MJPG video: frame i has the number i painted in its red channel (to check timing)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for i in range(int(seconds * fps)):
        img = np.zeros((size[1], size[0], 3), np.uint8)
        img[:, :, 2] = i
        out.write(img)
    out.release()
    return path


class FakeDetector:
    """A car that comes closer: 30 m at the start, 4 m at the end (2 s of video)."""

    extra = None

    def __init__(self):
        self.calls = 0

    def predict(self, images):
        self.calls += 1
        d = max(4.0, 30.0 - self.calls * 1.5)
        return [[Detection("car", 0.9, box_for(d, 1.5))] for _ in images]


def run_all(jobs, rt):
    for _ in range(1000):
        if not jobs.step(rt):
            return
    raise AssertionError("the job never finished")


def make_jobs(tmp_path, settings=None):
    s = settings or Settings()
    (tmp_path / "videos").mkdir(exist_ok=True)
    return VideoJobs(lambda: s, tmp_path, tmp_path / "results"), s


def test_a_video_is_checked_at_video_job_fps_and_warns_in_english(tmp_path):
    write_video(tmp_path / "videos" / "road.avi")
    jobs, s = make_jobs(tmp_path)
    rt = SimpleNamespace(detector=FakeDetector(), road_segmenter=None)
    job = jobs.add("videos/road.avi")
    assert job.status == "queued"
    run_all(jobs, rt)
    job = jobs.get(job.id)
    assert job.status == "done" and job.progress == 1.0
    result = jobs.result(job.id)
    # 2 s of 30 fps video at 10 checks per second of video: every 3rd picture, about 20 checks
    assert 19 <= len(result["frames"]) <= 21 and rt.detector.calls == len(result["frames"])
    times = [f["t"] for f in result["frames"]]
    assert times[0] == 0 and abs(times[1] - 0.1) < 1e-6
    assert result["width"] == 320 and result["height"] == 180
    last = result["frames"][-1]
    assert last["objects"][0]["cls"] == "car" and last["warning"]["level"] == "danger"
    assert result["events"] and result["events"][-1]["level"] == "danger"
    lines = result["summary"]["lines"]
    assert lines[1] == "Seen: 1 car." and "URGENT" in "\n".join(lines)
    assert result["summary"]["counts"] == {"car": 1}


def test_the_same_video_is_not_checked_twice(tmp_path):
    write_video(tmp_path / "videos" / "road.avi", seconds=0.5)
    jobs, s = make_jobs(tmp_path)
    rt = SimpleNamespace(detector=FakeDetector(), road_segmenter=None)
    first = jobs.add("videos/road.avi")
    assert jobs.add("videos/road.avi") is first  # asked twice while waiting: one job
    run_all(jobs, rt)
    again, _ = make_jobs(tmp_path, s)  # e.g. after a server restart
    job = again.add("videos/road.avi")
    assert job.status == "done" and again.result(job.id)["frames"]
    assert not again.step(rt)  # nothing to do


def test_bad_files_fail_without_stopping_anything(tmp_path):
    jobs, _ = make_jobs(tmp_path)
    (tmp_path / "videos" / "broken.mp4").write_bytes(b"not a video")
    rt = SimpleNamespace(detector=FakeDetector(), road_segmenter=None)
    job = jobs.add("videos/broken.mp4")
    run_all(jobs, rt)
    assert jobs.get(job.id).status == "failed" and jobs.get(job.id).error
    for bad in ("videos/missing.mp4", "../secret.mp4", "server/app/main.py"):
        try:
            jobs.add(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad} was accepted")


def test_long_videos_are_cut_at_video_job_max_s(tmp_path):
    write_video(tmp_path / "videos" / "long.avi", seconds=3)
    s = Settings(video_job_max_s=1, video_job_fps=5)
    jobs, _ = make_jobs(tmp_path, s)
    job = jobs.add("videos/long.avi")
    run_all(jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None))
    result = jobs.result(job.id)
    assert result["duration_s"] == 1 and max(f["t"] for f in result["frames"]) <= 1


def test_summary_text():
    assert clock(75.4) == "1:15"
    s = make_summary("a.mp4", 60, 12, {"car": {1, 2}, "person": {3}}, [], 10)
    assert s["lines"][1] == "Seen: 2 cars, 1 person." and s["lines"][2] == "Warnings: no warnings."
    s = make_summary("a.mp4", 60, 12, {}, [{"t": 12, "level": "danger", "text": "Car ahead, 5 m"},
                                          {"t": 20, "level": "caution", "text": "Car ahead, 15 m"}], 10)
    assert s["lines"][1] == "Seen: nothing on the road."
    assert s["lines"][2] == "Warnings: 2 warnings (1 urgent, 1 early)."
    assert s["lines"][3] == "0:12  URGENT: Car ahead, 5 m"


def test_rest_upload_job_result_and_file(tmp_path, monkeypatch):
    app = create_app(enable_detector=False)
    rt = app.state.runtime
    (tmp_path / "videos").mkdir()
    rt.video_jobs.repo_dir = tmp_path
    rt.video_jobs.results_dir = tmp_path / "results"
    monkeypatch.setattr("app.config.UPLOADS_DIR", tmp_path / "videos" / "uploads")
    monkeypatch.setattr(rest, "REPO_DIR", tmp_path)
    data = write_video(tmp_path / "clip.avi", seconds=0.5).read_bytes()
    with TestClient(app) as c:
        assert c.put("/api/videos/upload?name=notes.txt", content=b"x").status_code == 400
        r = c.put("/api/videos/upload?name=My clip (1).avi", content=data)
        assert r.status_code == 201, r.text
        up = r.json()
        assert up["path"].startswith("videos/uploads/") and up["path"].endswith("_My_clip__1_.avi")
        r = c.post("/api/videos/jobs", json={"path": up["path"]})
        assert r.status_code == 202 and r.json()["status"] == "queued"
        job_id = r.json()["id"]
        assert c.get(f"/api/videos/jobs/{job_id}/result").status_code == 404  # not processed yet
        run_all(rt.video_jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None))
        listed = c.get("/api/videos/jobs").json()
        assert listed["detector"] == "disabled" and listed["jobs"][0]["status"] == "done"
        res = c.get(f"/api/videos/jobs/{job_id}/result").json()
        assert res["frames"] and res["summary"]["lines"][0].startswith("Video: ")
        f = c.get("/api/videos/file", params={"path": up["path"]}, headers={"Range": "bytes=0-9"})
        assert f.status_code == 206 and len(f.content) == 10  # phones can seek in the video
        assert c.get("/api/videos/file", params={"path": "../x.mp4"}).status_code == 404
        assert c.post("/api/videos/jobs", json={"path": "videos/none.mp4"}).status_code == 404
        big = Settings(video_upload_max_mb=0.00001)
        rt.settings = big
        assert c.put("/api/videos/upload?name=b.avi", content=data).status_code == 413


def _chosen_video_app(tmp_path, monkeypatch):
    from app.sources import file_source

    app = create_app(enable_detector=False)
    rt = app.state.runtime
    (tmp_path / "videos").mkdir()
    rt.video_jobs.repo_dir = tmp_path
    rt.video_jobs.results_dir = tmp_path / "results"
    rt.processed.out_dir = tmp_path / "processed"
    monkeypatch.setattr("app.config.UPLOADS_DIR", tmp_path / "videos" / "uploads")
    monkeypatch.setattr(rest, "REPO_DIR", tmp_path)
    monkeypatch.setattr(file_source, "REPO_DIR", tmp_path)
    monkeypatch.setattr("app.core.processed_video.speak_to_wav", lambda *a, **k: False)  # no Windows voice in tests
    return app, rt, write_video(tmp_path / "clip.avi", seconds=0.5).read_bytes()


def _wait(pred, s=20.0):
    end = time.time() + s
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


def test_chosen_video_is_processed_as_its_camera_then_its_finished_file_plays(tmp_path, monkeypatch):
    """2026-12-13: the camera is kept in the upload's name; a video chosen for a camera on /camera
    (PUT /api/playlist) is checked as that camera, then made into one finished video file (boxes
    and sound burned in) that the apps download and play; no pictures are sent for it."""
    import shutil

    import pytest

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    app, rt, data = _chosen_video_app(tmp_path, monkeypatch)
    with TestClient(app) as c:
        assert c.put("/api/videos/upload?name=a.avi&camera=roof", content=data).status_code == 400
        up = c.put("/api/videos/upload?name=clip.avi&camera=back", content=data).json()
        assert "_back_clip" in up["name"] and up["camera"] == "back"
        job = c.post("/api/videos/jobs", json={"path": up["path"]}).json()
        assert job["camera"] == "back"  # read from the file name
        assert c.post("/api/videos/jobs", json={"path": up["path"], "camera": "roof"}).status_code == 400
        assert c.get("/api/playlist").json()["cameras"]["back"]["state"] == "off"  # no backup videos here
        assert c.put("/api/playlist", json={"back": "videos/none.mp4"}).status_code == 404
        st = c.put("/api/playlist", json={"back": up["path"]}).json()
        assert st["cameras"]["back"]["state"] in ("queued", "running", "waiting")
        run_all(rt.video_jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None))
        res = c.get(f"/api/videos/jobs/{job['id']}/result").json()
        assert res["camera"] == "back" and "(back camera)" in res["summary"]["lines"][0]
        assert _wait(lambda: c.get("/api/playlist").json()["cameras"]["back"]["state"] == "ready")
        url = c.get("/api/playlist").json()["cameras"]["back"]["video_url"]
        f = c.get(url)
        assert f.status_code == 200 and f.headers["content-type"] == "video/mp4" and len(f.content) > 1000
        assert rt.playlist_brief()["back"]["video_url"] == url  # also in welcome and `playlist` messages
        assert "back" not in rt.replays and c.get("/api/sources/files").json()["running"] == {}
        assert c.get("/api/status").json()["cameras"]["back"]["status"] == "online"  # the setup check finds it
        assert c.get("/api/processed/../x.mp4").status_code == 404
        c.put("/api/playlist", json={"back": None})
        assert c.get("/api/playlist").json()["cameras"]["back"]["state"] == "off"
        assert c.get("/api/status").json()["cameras"]["back"]["status"] == "offline"


def test_without_ffmpeg_the_chosen_video_is_sent_as_pictures(tmp_path, monkeypatch):
    """No ffmpeg: the processed video plays as its camera by sending its pictures with the saved boxes."""
    from app.core.processed_video import ProcessedVideos

    monkeypatch.setattr(ProcessedVideos, "available", staticmethod(lambda: False))
    app, rt, data = _chosen_video_app(tmp_path, monkeypatch)
    with TestClient(app) as c:
        up = c.put("/api/videos/upload?name=clip.avi&camera=back", content=data).json()
        c.put("/api/playlist", json={"back": up["path"]})
        run_all(rt.video_jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None))
        assert _wait(lambda: "back" in rt.replays, 2)
        assert c.get("/api/sources/files").json()["running"] == {"back": up["name"]}
        assert c.get("/api/playlist").json()["cameras"]["back"]["state"] == "playing"
        # live server videos with backup=true: not on the camera that has a chosen video
        write_video(tmp_path / "videos" / "demo.avi", seconds=0.5)
        r = c.post("/api/sources/files?backup=true", json={"back": "videos/demo.avi", "left": "videos/demo.avi"}).json()
        assert r == {"started": ["left"], "uploaded": ["back"]}
        c.put("/api/playlist", json={"back": None})  # no video for a camera: it stops
        assert "back" not in rt.replays and "back" not in c.get("/api/sources/files").json()["running"]


class FakeBoardReader:
    """The live board reader's model, faked: a board high up in every picture."""

    ready, failed = True, False

    def __init__(self):
        self.reads = 0

    def read_lines(self, img):
        self.reads += 1
        h, w = img.shape[:2]
        return [([(0.1 * w, 0.1 * h), (0.6 * w, 0.1 * h), (0.6 * w, 0.2 * h), (0.1 * w, 0.2 * h)], "9th Avenue", 0.9),
                ([(0.1 * w, 0.22 * h), (0.6 * w, 0.22 * h), (0.6 * w, 0.3 * h), (0.1 * w, 0.3 * h)], "|-10,/-11", 0.9)]


def test_processing_reads_sign_boards_on_the_front_camera(tmp_path):
    """2026-12-13: boards are read during video processing (front camera), shown as an object
    and a frame `board`, and listed once as an event (to show and say)."""
    from app.core.video_jobs import VideoJobs

    (tmp_path / "videos").mkdir()
    write_video(tmp_path / "videos" / "front.avi", seconds=2.0)
    s = Settings(ocr_fps=2)
    jobs = VideoJobs(lambda: s, tmp_path, tmp_path / "results")
    reader = FakeBoardReader()
    job = jobs.add("videos/front.avi")
    run_all(jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None, board_reader=reader))
    res = jobs.result(job.id)
    assert reader.reads >= 3  # about 2 per second of video
    boards = [e for e in res["events"] if e.get("kind") == "board"]
    assert len(boards) == 1 and boards[0]["say"] == "9th Avenue, I-10, I-11"  # said once, I-10 fixed
    shown = [f for f in res["frames"] if f.get("board")]
    assert shown and any(o["cls"] == "sign board" and o["text"] == "9th Avenue · I-10, I-11" for o in shown[-1]["objects"])
    # the back camera does not read boards (like live)
    job2 = jobs.add("videos/front.avi", "back")
    run_all(jobs, SimpleNamespace(detector=FakeDetector(), road_segmenter=None, board_reader=reader))
    assert not [e for e in jobs.result(job2.id)["events"] if e.get("kind") == "board"]


def test_jobs_wait_while_the_board_reader_loads(tmp_path):
    from app.core.video_jobs import VideoJobs

    (tmp_path / "videos").mkdir()
    write_video(tmp_path / "videos" / "front.avi", seconds=0.5)
    jobs = VideoJobs(lambda: Settings(), tmp_path, tmp_path / "results")
    job = jobs.add("videos/front.avi")
    loading = SimpleNamespace(detector=FakeDetector(), road_segmenter=None,
                              board_reader=SimpleNamespace(ready=False, failed=False))
    assert jobs.step(loading) is False and job.status == "queued"  # waits: its result would miss boards
