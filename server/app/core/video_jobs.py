"""Process a whole video file at the detector's own speed, for demos (page /camera/process.html).

Live, every picture has to travel from the phone over Wi-Fi, so a demo can show only a few
results per second. Here the video is already on the server (in videos/, or uploaded from the
phone): the inference thread checks `video_job_fps` pictures per second of video as fast as the
GPU allows, with the same models and warning rules as the camera it was filmed with (front, back,
left or right: chosen when uploading, else read from the file name, else front), and saves the result.
The phone then plays the original video (30 fps) and draws the saved boxes and warnings on it,
so nothing is re-encoded on the server.

Threads: `add`, `list` and `get` run on the event loop; `step` runs ONLY in the inference thread
(it owns the models and does all video decoding), between live frames.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2

from app.core.board_phrases import spoken_phrase
from app.core.incidents import IncidentDetector, MotionEstimator
from app.core.lights import light_colour
from app.core.night import enhance, is_dark
from app.core.ocr import board_from_lines, same_text
from app.core.protocol import POSITIONS, group_of
from app.core.road_objects import ground_distance_m
from app.core.tracker import CameraTracker
from app.core.warnings import ROAD_INFO_GROUPS, ROAD_MODEL_GROUPS, WarningEngine, auto_road, near_flag, on_road

log = logging.getLogger("da.video_jobs")

DEFAULT_CAMERA = "front"  # a video whose camera is not given and not in its name
FRAMES_PER_STEP = 4  # checked pictures per call, so live cameras never wait long
MIN_SHOWN = 3  # an object counts in the summary once it was shown in this many checked pictures
RESULT_VERSION = 9  # 8-9: crash / sudden brake on the front camera, saved as an incident (2026-12-14); 4-6: sign boards are read on the front camera, up to 6 lines (2026-12-13); 7: no road area in the results (2026-12-14). bump when the result format or the processing changes (old results are redone)
CAMERA_IN_NAME = re.compile(r"(?:^|[_\-\s.])(front|back|left|right)(?=[_\-\s.]|$)", re.IGNORECASE)


def camera_from_name(name: str) -> str | None:
    """The camera written in a file name: '2026-12-13_140909_back_clip.mp4' -> 'back'."""
    m = CAMERA_IN_NAME.search(name)
    return m.group(1).lower() if m else None

# Plural names for the English summary.
PLURAL = {"person": "people", "bus": "buses", "traffic light": "traffic lights", "stop sign": "stop signs",
          "road sign": "road signs", "speed breaker": "speed breakers", "pothole": "potholes"}


def plural(cls: str, n: int) -> str:
    """The plural of a class name for the English report."""
    return cls if n == 1 else PLURAL.get(cls, cls + "s")


def clock(t: float) -> str:
    """Seconds as m:ss."""
    t = max(0, int(round(t)))
    return f"{t // 60}:{t % 60:02d}"


@dataclass
class VideoJob:
    """One video to process: file, camera, status, progress and summary."""
    id: str
    path: str  # relative to the repo, e.g. videos/demo/road_1.mp4
    name: str
    key: str  # same file + same processing = same key (results are reused)
    camera: str = DEFAULT_CAMERA  # front, back, left or right: which camera's rules and words
    status: str = "queued"  # queued | running | done | failed
    progress: float = 0.0  # 0..1
    error: str | None = None
    started: float | None = None
    finished: float | None = None
    duration_s: float | None = None
    summary: dict | None = None

    def to_json(self) -> dict:
        """The job for the API."""
        took = self.finished - self.started if self.finished and self.started else None
        return {
            "id": self.id,
            "path": self.path,
            "name": self.name,
            "camera": self.camera,
            "status": self.status,
            "progress": round(self.progress, 3),
            "error": self.error,
            "duration_s": round(self.duration_s, 1) if self.duration_s is not None else None,
            "processing_s": round(took, 1) if took is not None else None,
            "summary": self.summary,
        }


class _Run:
    """What the inference thread keeps while it works on one job."""

    def __init__(self, job: VideoJob, file: Path, settings) -> None:
        """Open the video and prepare its tracker and warning rules."""
        self.cap = cv2.VideoCapture(str(file))
        if not self.cap.isOpened():
            raise ValueError("this video file cannot be opened")
        fps = self.cap.get(cv2.CAP_PROP_FPS) or 0
        self.fps = fps if 1 <= fps <= 240 else 30.0
        n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        length = n / self.fps if n > 0 else settings.video_job_max_s
        self.end_s = min(length, settings.video_job_max_s)
        job.duration_s = self.end_s
        self.every = max(1, round(self.fps / settings.video_job_fps))  # check every n-th picture
        self.index = 0  # next picture number in the file
        self.width = self.height = 0
        self.tracker = CameraTracker(settings)
        self.camera = job.camera
        self.engine = WarningEngine(job.camera, settings)
        self.road = None
        self.road_due = 0.0
        self.frames: list[dict] = []
        self.events: list[dict] = []
        self.shown: Counter = Counter()  # track id -> checked pictures it was shown in
        self.seen: dict[str, set[int]] = {}  # class -> track ids shown in at least MIN_SHOWN pictures
        # sign boards (front camera, read with the live board reader's model)
        self.ocr_due = 0.0
        self.board_prev = None  # last reading, for confirming (same text twice in a row)
        self.board = None  # (Board, phrase) shown for board_show_s
        self.board_t = 0.0
        self.board_said = None  # (text, t, phrase) of the last announced board
        # sudden brake / crash (app/core/incidents.py), front camera only, like live
        self.motion = MotionEstimator() if job.camera == "front" else None
        self.incidents = IncidentDetector(settings) if job.camera == "front" else None
        self.incident = None  # (text, until t) of the incident warning shown now
        self.rec: list = []  # (video t, jpeg 640 x 360) of the last record_seconds, for saving the incident
        self.save_at = None  # (video t to save at, cause, detail): saved incident_after_s after it was found

    def close(self) -> None:
        """Close the video file."""
        self.cap.release()


class VideoJobs:
    """The queue of whole videos to check; the inference thread works on it when no live picture waits."""
    def __init__(self, settings_getter: Callable[[], object], repo_dir: Path, results_dir: Path) -> None:
        """Where videos and results are, and the settings to use."""
        self._settings = settings_getter
        self.repo_dir = repo_dir
        self.results_dir = results_dir
        self.lock = threading.Lock()
        self.jobs: dict[str, VideoJob] = {}
        self._run: _Run | None = None
        self._run_id: str | None = None
        # Called with a job when its result is ready (inference thread, or the event loop for a
        # result saved before). The runtime uses it to play uploaded videos as their camera.
        self.on_done: Callable[[VideoJob], None] | None = None

    # ---------------- event loop side ----------------
    def file_for(self, rel: str) -> Path:
        """The video file for a repo-relative path inside videos/ (raises ValueError if not allowed)."""
        videos = (self.repo_dir / "videos").resolve()
        path = (self.repo_dir / rel).resolve()
        if videos not in path.parents or not path.is_file():
            raise ValueError(f"no video file {rel!r} in the videos folder")
        return path

    def key_for(self, file: Path, camera: str = DEFAULT_CAMERA) -> str:
        """A key for file + camera + settings: the same key means the saved result can be reused."""
        s = self._settings()
        st = file.stat()
        # Any setting can change the result (road check, confidence, alert distances...).
        raw = f"{file.resolve()}|{st.st_size}|{int(st.st_mtime)}|{camera}|{s.model_dump_json()}|{RESULT_VERSION}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    def result_file(self, key: str) -> Path:
        """Where a result is saved."""
        return self.results_dir / f"{key}.json"

    def add(self, rel: str, camera: str | None = None) -> VideoJob:
        """Queue a video (or return the job that already has, or is making, its result).
        `camera`: which camera filmed it; if not given, the one in the file name, else front."""
        file = self.file_for(rel)
        camera = camera or camera_from_name(file.name) or DEFAULT_CAMERA
        if camera not in POSITIONS:
            raise ValueError(f"camera must be one of {', '.join(POSITIONS)}")
        key = self.key_for(file, camera)
        cached = None
        with self.lock:
            for job in self.jobs.values():
                if job.key == key and job.status != "failed":
                    return job
            job = VideoJob(id=uuid.uuid4().hex[:10], path=rel, name=file.name, key=key, camera=camera)
            saved = self.result_file(key)
            if saved.is_file():  # done before (also before a restart): no need to check it again
                try:
                    data = json.loads(saved.read_text(encoding="utf-8"))
                    job.status, job.progress, job.summary = "done", 1.0, data["summary"]
                    job.duration_s = data.get("duration_s")
                    job.started, job.finished = data.get("started"), data.get("finished")
                    cached = job
                except (OSError, ValueError, KeyError):
                    log.warning("saved result %s is broken; processing the video again", saved.name)
            self.jobs[job.id] = job
        if cached is not None and self.on_done is not None:
            self.on_done(cached)
        return job

    def list(self) -> list[dict]:
        """Every job, newest first, for the API."""
        with self.lock:
            return [j.to_json() for j in reversed(self.jobs.values())]

    def get(self, job_id: str) -> VideoJob | None:
        """One job by id."""
        with self.lock:
            return self.jobs.get(job_id)

    def result(self, job_id: str) -> dict | None:
        """A finished job's boxes, warnings and report."""
        job = self.get(job_id)
        if job is None or job.status != "done":
            return None
        return json.loads(self.result_file(job.key).read_text(encoding="utf-8"))

    # ---------------- inference thread side ----------------
    def _ocr_loading(self, rt) -> bool:
        """Is the sign board reader still loading? Then new jobs wait, so their result has boards."""
        boards = self._settings().alerts.get("sign_boards")
        if boards is not None and not boards.detect:
            return False
        reader = getattr(rt, "board_reader", None)
        return reader is not None and not reader.ready and not reader.failed

    def step(self, rt) -> bool:
        """Check a few pictures of the oldest waiting job. Returns False when there is nothing to do."""
        if self._run is None and self._ocr_loading(rt):
            return False
        if self._run is None and not self._start_next():
            return False
        if self._run is None:
            return True  # that job could not start (e.g. its file is gone): it is marked failed
        job = self.get(self._run_id)
        try:
            for _ in range(FRAMES_PER_STEP):
                if not self._next_frame(rt):
                    if self._run.save_at is not None:  # the video ended before incident_after_s
                        self._save_incident(rt, self._run)
                    self._finish(job)
                    break
        except Exception as e:  # a broken file must not stop live detection
            log.exception("processing %s failed", job.name if job else "?")
            self._fail(job, str(e) or type(e).__name__)
        return True

    def _start_next(self) -> bool:
        """Open the oldest waiting video."""
        with self.lock:
            job = next((j for j in self.jobs.values() if j.status == "queued"), None)
            if job is None:
                return False
            job.status, job.started = "running", time.time()
        try:
            self._run = _Run(job, self.file_for(job.path), self._settings())
            self._run_id = job.id
            log.info("processing %s (%.0f s of video, every %d. picture)", job.name, job.duration_s or 0, self._run.every)
        except Exception as e:
            self._run, self._run_id = None, job.id
            self._fail(job, str(e))
        return True

    def _next_frame(self, rt) -> bool:
        """Check the next due picture. Returns False at the end of the video."""
        run = self._run
        # Skip the pictures between checks without decoding them (grab is cheap).
        while run.index % run.every:
            if not run.cap.grab():
                return False
            run.index += 1
        t = run.index / run.fps
        if t > run.end_s:
            return False
        ok, img = run.cap.read()
        run.index += 1
        if not ok or img is None:
            return False
        self._check(rt, run, img, t)
        job = self.get(self._run_id)
        if job is not None and run.end_s > 0:
            job.progress = min(0.99, t / run.end_s)
        return True

    def _check(self, rt, run: _Run, img, t: float) -> None:
        """The camera's detection path (scheduler._step), on one picture at video time t."""
        from app.core.scheduler import drop_ignored, flat_horizon, ignore_region, merge_duplicates

        s = self._settings()
        h, w = img.shape[:2]
        run.width, run.height = w, h
        ai = enhance(img, s.night_clahe_clip, s.night_gamma) if s.night_enhance and is_dark(img, s.night_dark_level) else img
        det = rt.detector
        dets = list(det.predict([ai])[0])
        if getattr(det, "extra", None) is not None and s.road_objects_fps > 0:
            extra = det.predict_extra([ai])[0]
            for d in extra:
                if d.cls in ("pothole", "speed breaker"):
                    d.distance_m = ground_distance_m(d.box, w, h, flat_horizon(s, run.camera), s.camera_height_m, s.hfov_deg)
            dets += extra
        dets = merge_duplicates(dets, s.merge_iou)
        dets = drop_ignored(dets, ignore_region(s, run.camera), s.ignore_min_inside)
        for d in dets:
            if d.cls == "traffic light":
                d.state = light_colour(ai, d.box)
        seg = rt.road_segmenter
        if seg is not None and run.camera in ("front", "back") and s.road_auto and s.road_fps > 0 and t >= run.road_due:
            run.road_due = t + 1.0 / s.road_fps
            run.road = seg.predict(ai, t, s.road_min_area)
            run.engine.road = run.road
        tracks = run.tracker.update(dets, t, w, h)
        levels, changed = run.engine.update(tracks, t)
        board_now = self._read_board(rt, run, img, dets, t, w, h)
        road = auto_road(s, run.camera, run.road, t)
        objects = []
        for tr in tracks:
            if tr.last_det_t < t - 1e-6:
                continue  # not seen in this picture
            if tr.conf < s.conf or (tr.group in ROAD_INFO_GROUPS and tr.conf < s.road_info_min_conf):
                continue
            vehicle_road = road if tr.group in ROAD_MODEL_GROUPS else None
            if tr.group not in ROAD_INFO_GROUPS and not on_road(s, run.camera, tr.box, vehicle_road, t, tr.group):
                continue
            near = near_flag(s, tr.cls, tr.group, tr.distance_m)
            if near is False and not s.show_far:
                continue  # far away: no box (and not counted)
            run.shown[tr.track_id] += 1
            if run.shown[tr.track_id] >= MIN_SHOWN:
                run.seen.setdefault(tr.cls, set()).add(tr.track_id)
            objects.append({
                "id": tr.track_id,
                "cls": tr.cls,
                "conf": round(tr.conf, 2),
                "box": [round(v, 4) for v in tr.box],
                "distance_m": round(tr.distance_m, 1) if tr.distance_m is not None else None,
                "level": levels.get(tr.track_id, "none"),
                "state": tr.state,
                "label": tr.label,
                "near": near,
            })
        if board_now is not None:
            b, _ = board_now
            objects.append({"id": -1, "cls": "sign board", "conf": b.conf, "box": list(b.box), "distance_m": None,
                            "level": "info", "state": None, "label": None, "near": None, "text": b.text})
        st = run.engine.state
        warning = {"level": st.level, "codes": list(st.codes), "text": st.text}
        incident = self._incident(rt, run, img, t, s)
        if incident is not None:
            warning = {"level": "danger", "codes": list(st.codes) + ["sudden_brake"], "text": incident}
        run.frames.append({
            "t": round(t, 3),
            "board": {"text": board_now[0].text, "say": board_now[1]} if board_now is not None else None,
            "objects": objects,
            "warning": warning,
        })
        # A new line only when a warning starts or its level changes (not when only the distance does).
        if changed and st.level != "none":
            run.events.append({"t": round(t, 2), "level": st.level, "text": st.text})

    def _incident(self, rt, run: _Run, img, t: float, s) -> str | None:
        """Sudden brake / crash on the front video (same rules as live). Returns the warning text
        while it is shown (3 s), else None. A new one is also added to the events (spoken) and,
        incident_after_s later, saved as an incident (Saved incidents) like a live one."""
        if run.motion is None:
            return None
        ok, jpg = cv2.imencode(".jpg", cv2.resize(img, (640, 360), interpolation=cv2.INTER_AREA))
        if ok:
            run.rec.append((t, jpg.tobytes()))
            while run.rec and t - run.rec[0][0] > s.record_seconds:
                run.rec.pop(0)
        if run.save_at is not None and t >= run.save_at[0]:
            self._save_incident(rt, run)
        from app.core.scheduler import flat_horizon

        run.incidents.settings = s
        every_n = s.motion_every_n if (s.brake_auto or s.cut_brake) else 0
        m = run.motion.update(img, t, flat_horizon(s, "front"), s.camera_height_m, s.hfov_deg, s.motion_cut_response,
                              None, every_n)
        hit = run.incidents.update(m)
        if hit is not None and hit[0] == "sudden_brake":
            text = "Sudden brake! Possible crash" if hit[1].get("source") == "crash" else "Sudden brake!"
            run.incident = (text, t + 3.0)
            if s.incident_auto and run.save_at is None:
                run.save_at = (t + s.incident_after_s, hit[0], hit[1])
            run.events.append({"t": round(t, 2), "level": "danger", "text": text})
        if run.incident is not None and t <= run.incident[1]:
            return run.incident[0]
        return None

    @staticmethod
    def _save_incident(rt, run: _Run) -> None:
        """Save the found sudden brake / crash with the video's pictures (times moved to now)."""
        _, cause, detail = run.save_at
        run.save_at = None
        recorder = getattr(rt, "recorder", None)
        if recorder is None or not run.rec:
            return
        shift = time.time() - run.rec[-1][0]
        recorder.save_given(cause, {"front": [(vt + shift, j) for vt, j in run.rec]}, dict(detail, video=True))

    def _read_board(self, rt, run: _Run, img, dets, t: float, w: int, h: int):
        """Sign boards on the front camera, like live (app/core/ocr.py): read ocr_fps times per second
        of video, reported when read the same way twice in a row, shown for board_show_s, and an
        event (to show and say) when it is new. Returns (Board, phrase) while one is shown."""
        s = self._settings()
        reader = getattr(rt, "board_reader", None)
        boards = s.alerts.get("sign_boards")
        if (run.camera == "front" and reader is not None and reader.ready and s.ocr_fps > 0 and t >= run.ocr_due
                and (boards is None or boards.detect)):
            run.ocr_due = t + 1.0 / s.ocr_fps
            vehicles = [d.box for d in dets if group_of(d.cls) == "vehicles"]
            board = board_from_lines(reader.read_lines(img), w, h, vehicles, s.ocr_min_conf, s.ocr_min_height, t)
            prev, run.board_prev = run.board_prev, board
            if board is not None and prev is not None and same_text(board.text, prev.text, s.ocr_same_ratio):
                say = spoken_phrase(board.text, board.lang, s.ocr_fuzzy_max)
                run.board, run.board_t = (board, say), t
                last = run.board_said
                if last is None or t - last[1] >= s.board_repeat_s or not (
                        same_text(board.text, last[0], s.ocr_same_ratio) or say == last[2]):
                    run.board_said = (board.text, t, say)
                    run.events.append({"t": round(t, 2), "level": "info", "text": f"Sign board: {say}", "kind": "board",
                                       "say": say, "board": board.text})
        if run.board is not None and t - run.board_t <= s.board_show_s:
            return run.board
        return None

    def _finish(self, job: VideoJob | None) -> None:
        """Save the result and report, then tell the runtime it is ready."""
        run, self._run = self._run, None
        run.close()
        if job is None:
            return
        job.finished = time.time()
        summary = make_summary(job.name, run.end_s, job.finished - (job.started or job.finished), run.seen, run.events,
                               self._settings().video_job_fps, job.camera, run.fps)
        data = {
            "version": RESULT_VERSION,
            "name": job.name,
            "path": job.path,
            "camera": job.camera,
            "fps": run.fps,
            "width": run.width,
            "height": run.height,
            "duration_s": run.end_s,
            "started": job.started,
            "finished": job.finished,
            "summary": summary,
            "events": run.events,
            "frames": run.frames,
        }
        self.results_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.result_file(job.key).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        tmp.replace(self.result_file(job.key))
        with self.lock:
            job.summary, job.progress, job.status = summary, 1.0, "done"
        log.info("processed %s (%s camera): %s", job.name, job.camera, summary["headline"])
        if self.on_done is not None:
            try:
                self.on_done(job)
            except Exception:
                log.exception("after processing %s", job.name)

    def _fail(self, job: VideoJob | None, message: str) -> None:
        """Mark the job failed (a broken file never stops live detection)."""
        if self._run is not None:
            self._run.close()
        self._run = None
        if job is not None:
            with self.lock:
                job.status, job.error, job.finished = "failed", message, time.time()


def make_summary(name: str, duration_s: float, took_s: float, seen: dict[str, set], events: list[dict], job_fps: float,
                 camera: str = DEFAULT_CAMERA, video_fps: float | None = None) -> dict:
    """The result in plain English: what was seen and every warning with its time."""
    counts = Counter({cls: len(ids) for cls, ids in seen.items()})
    seen_text = ", ".join(f"{n} {plural(cls, n)}" for cls, n in counts.most_common()) or "nothing on the road"
    red = sum(1 for e in events if e["level"] == "danger")
    orange = sum(1 for e in events if e["level"] == "caution")
    if events:
        warn_text = f"{len(events)} warnings ({red} urgent, {orange} early)" if len(events) > 1 else "1 warning"
    else:
        warn_text = "no warnings"
    lines = [
        f"Video: {name} ({camera} camera), {clock(duration_s)} long"
        + (f", {video_fps:.0f} fps" if video_fps else "")
        + f", checked in {took_s:.0f} s ({job_fps:g} pictures per second of video).",
        f"Seen: {seen_text}.",
        f"Warnings: {warn_text}.",
    ]
    lines += [f"{clock(e['t'])}  {'URGENT' if e['level'] == 'danger' else 'Early' if e['level'] == 'caution' else 'Info'}: {e['text']}"
              for e in events]
    return {
        "headline": f"{seen_text}; {warn_text}",
        "counts": dict(counts.most_common()),
        "warnings": len(events),
        "urgent": red,
        "lines": lines,
    }
