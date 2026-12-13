"""REST API: /api/* (docs/protocol.md section 2)."""
from __future__ import annotations

from typing import Any

import shutil
import time
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import ValidationError

from app.config import INCIDENTS_DIR, REPO_DIR, VIDEOS_DIR
from app.models.schemas import IncidentWarning, Settings
from app.core import protocol
from app.core.protocol import POSITIONS

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}

router = APIRouter(prefix="/api")


def _rt(request: Request):
    return request.app.state.runtime


@router.get("/health")
def health(request: Request) -> dict:
    rt = _rt(request)
    return {
        "status": "ok",
        "device": rt.device_name(),
        "model": rt.settings.model,
        "detector": rt.detector_state(),
        "protocol": protocol.PROTOCOL_VERSION,
        "power": rt._power(),  # added 2026-12-10, optional: laptop on battery = slow detection
    }


@router.get("/meta")
def meta() -> dict:
    return protocol.meta()


@router.get("/status")
def status(request: Request) -> dict:
    return _rt(request).status_json()


@router.get("/settings")
def get_settings(request: Request) -> dict:
    return _rt(request).settings.model_dump()


# Values that belong to the laptop setup, not to the app screens.
NOT_EDITABLE = {"model", "device"}


def deep_merge(base: dict, patch: dict) -> dict:
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _bad(code: str, message: str, status: int = 400) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


@router.patch("/settings")
def patch_settings(request: Request, body: dict[str, Any]) -> dict:
    """Change some settings, e.g. {"volume": 0.6} or {"alerts": {"people": {"alert_at_m": 8}}}.
    The new values are checked, saved in the database and sent to every connected app."""
    rt = _rt(request)
    unknown = sorted(set(body) - set(Settings.model_fields))
    if unknown:
        raise _bad("UNKNOWN_SETTING", f"unknown settings: {unknown}")
    locked = sorted(set(body) & NOT_EDITABLE)
    if locked:
        raise _bad("NOT_EDITABLE", f"these settings can't be changed from the app: {locked}")
    from app.storage.db import ADVANCED_UI

    for name, value in body.items():
        if name in ADVANCED_UI and isinstance(value, (int, float)) and not isinstance(value, bool):
            lo, hi = ADVANCED_UI[name][2], ADVANCED_UI[name][3]
            if not lo <= value <= hi:
                raise _bad("INVALID_SETTING", f"{name} must be between {lo} and {hi}")
    current = rt.settings.model_dump()
    for name, a in (body.get("alerts") or {}).items():
        if name not in current["alerts"]:
            raise _bad("UNKNOWN_OBJECT", f"unknown object: {name}")
    try:
        new = Settings.model_validate(deep_merge(current, body))
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(x) for x in first.get("loc", ()))
        raise _bad("INVALID_SETTING", f"{where}: {first.get('msg')}".strip(": "))
    rt.db.save_settings(new)
    rt.apply_settings(new)
    return rt.settings.model_dump()


@router.post("/settings/alerts/reset")
def reset_alerts(request: Request) -> dict:
    """'Reset to recommended' on the Detection and alerts screen (slide 35)."""
    rt = _rt(request)
    rt.db.reset_alerts()
    rt.apply_settings(rt.db.load_settings(base=rt.settings))
    return rt.settings.model_dump()


@router.get("/settings/advanced")
def advanced_settings(request: Request) -> list[dict]:
    """The fine-tuning numbers for the Advanced settings screen: value, default, range, unit,
    group and a plain-English description."""
    from app.storage.db import ADVANCED, ADVANCED_UI

    s = _rt(request).settings
    d = Settings()
    out = []
    for name, (group, title, lo, hi, step) in ADVANCED_UI.items():
        unit, desc = ADVANCED[name]
        out.append({"name": name, "group": group, "title": title, "value": getattr(s, name), "default": getattr(d, name),
                    "min": lo, "max": hi, "step": step, "unit": unit, "description": desc})
    return out


@router.post("/settings/advanced/reset")
def reset_advanced(request: Request) -> dict:
    """Put every fine-tuning number back to its default."""
    from app.storage.db import ADVANCED_UI

    rt = _rt(request)
    d = Settings()
    new = rt.settings.model_copy(update={name: getattr(d, name) for name in ADVANCED_UI})
    rt.db.save_settings(new)
    rt.apply_settings(new)
    return rt.settings.model_dump()


# ---------------- saved incidents (slides 45-47) ----------------
@router.get("/incidents")
def list_incidents(request: Request, limit: int = 100) -> dict:
    db = _rt(request).db
    items = db.list_incidents(limit=max(1, min(limit, 1000)))
    return {"count": db.count_incidents(), "incidents": [i.model_dump(mode="json") for i in items]}


@router.post("/incidents", status_code=202)
async def save_incident(request: Request, body: dict[str, Any] | None = None) -> dict:
    """Save the last record_seconds of every camera as an incident (slide 45), e.g. when the
    driver holds the screen. The videos are written in the background; `incident_detected` is
    sent at once and an `incident` message when it is ready. async on purpose: the snapshot of
    the buffers must be taken on the event loop, where add() changes them."""
    cause = (body or {}).get("cause", "saved_by_driver")
    if cause not in ("sudden_brake", "hard_jolt", "saved_by_driver"):
        raise _bad("INVALID_CAUSE", "cause must be sudden_brake, hard_jolt or saved_by_driver")
    rec = _rt(request).recorder
    if not rec.save(cause):
        raise _bad("NOT_SAVED", rec.refused, 409)
    return {"saving": True, "cause": cause}


@router.get("/incidents/{incident_id}")
def get_incident(request: Request, incident_id: int) -> dict:
    inc = _rt(request).db.get_incident(incident_id)
    if inc is None:
        raise _bad("NOT_FOUND", f"incident {incident_id} not found", 404)
    return inc.model_dump(mode="json")


@router.delete("/incidents/{incident_id}", status_code=204)
def delete_incident(request: Request, incident_id: int) -> Response:
    if not _rt(request).db.delete_incident(incident_id, files_root=INCIDENTS_DIR):
        raise _bad("NOT_FOUND", f"incident {incident_id} not found", 404)
    return Response(status_code=204)


def _incident_file(request: Request, incident_id: int, rel: str | None):
    if not rel:
        raise _bad("NOT_FOUND", "file not found", 404)
    path = (INCIDENTS_DIR / rel).resolve()
    if INCIDENTS_DIR.resolve() not in path.parents or not path.is_file():
        raise _bad("NOT_FOUND", "file not found", 404)
    return FileResponse(path)


@router.get("/incidents/{incident_id}/video/{camera}")
def incident_video(request: Request, incident_id: int, camera: str):
    """One camera's video of an incident (slide 47 plays all four together)."""
    inc = _rt(request).db.get_incident(incident_id)
    if inc is None:
        raise _bad("NOT_FOUND", f"incident {incident_id} not found", 404)
    return _incident_file(request, incident_id, inc.videos.get(camera))


@router.get("/incidents/{incident_id}/picture")
def incident_picture(request: Request, incident_id: int):
    """Front camera picture shown in the incident list (slide 46)."""
    inc = _rt(request).db.get_incident(incident_id)
    if inc is None:
        raise _bad("NOT_FOUND", f"incident {incident_id} not found", 404)
    return _incident_file(request, incident_id, inc.front_picture)


SAMPLE_WARNINGS = [
    IncidentWarning(camera="front", time_in_video_s=-9, message="Person crossing", distance_m=9, colour="yellow"),
    IncidentWarning(camera="front", time_in_video_s=-5, message="Person crossing", distance_m=6, colour="orange", was_spoken=True),
    IncidentWarning(camera="back", time_in_video_s=-3, message="Motorbike behind", distance_m=7, colour="yellow"),
]


@router.post("/incidents/sample")
def create_sample_incident(request: Request, body: dict[str, Any] | None = None) -> dict:
    """DEMO ONLY: save a sample incident from the test videos (videos/test/*.webm), so the
    "Incident saved" notice, the list and the playback screen can be shown before the real
    90-second recorder exists. Not used by the real driving flow."""
    import cv2

    rt = _rt(request)
    cause = (body or {}).get("cause", "sudden_brake")
    if cause not in ("sudden_brake", "hard_jolt", "saved_by_driver"):
        raise _bad("INVALID_CAUSE", "cause must be sudden_brake, hard_jolt or saved_by_driver")
    # WebM test videos if there, else the backup videos (H.264 MP4); browsers play both
    sources = {}
    for cam in POSITIONS:
        for src in (VIDEOS_DIR / "test" / f"{cam}.webm", VIDEOS_DIR / "backup" / f"{cam}.mp4"):
            if src.is_file():
                sources[cam] = src
                break
    length_s = 90
    if "front" in sources:
        cap = cv2.VideoCapture(str(sources["front"]))
        frames, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS) or 30
        cap.release()
        if frames > 0:
            length_s = max(1, round(frames / fps))
    # warnings are given as seconds before the end of the video
    warnings = [w.model_copy(update={"time_in_video_s": max(0, length_s + w.time_in_video_s)}) for w in SAMPLE_WARNINGS]
    iid = rt.db.add_incident(cause, datetime.now(), length_s=length_s, warnings=warnings)
    folder = INCIDENTS_DIR / str(iid)
    folder.mkdir(parents=True, exist_ok=True)
    videos = {}
    for cam, src in sources.items():
        shutil.copyfile(src, folder / f"{cam}{src.suffix}")
        videos[cam] = f"{iid}/{cam}{src.suffix}"
    picture = None
    if "front" in sources:
        cap = cv2.VideoCapture(str(sources["front"]))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, cap.get(cv2.CAP_PROP_FRAME_COUNT) - 1))
        ok, img = cap.read()
        cap.release()
        if ok:
            cv2.imwrite(str(folder / "front.jpg"), img)
            picture = f"{iid}/front.jpg"
    with rt.db.connect() as con:
        for cam, rel in videos.items():
            con.execute("INSERT INTO incident_videos (incident, camera, video_file) VALUES (?, ?, ?)", (iid, cam, rel))
        con.execute("UPDATE incidents SET front_picture = ? WHERE id = ?", (picture, iid))
    msg = {"type": "incident", "id": iid, "cause": cause, "camera": None, "codes": [], "ts": int(time.time() * 1000)}
    if rt.loop is not None:
        rt.loop.call_soon_threadsafe(rt.broadcaster.publish_json, msg)
    return rt.db.get_incident(iid).model_dump(mode="json")


@router.get("/database")
def database_summary(request: Request) -> dict:
    """Rows per table: handy to show in the demo that the database is real."""
    db = _rt(request).db
    return {"file": db.path.name, "tables": db.table_counts()}


@router.get("/sources/videos")
def list_videos() -> dict:
    """Video files in the repo's videos/ folder, for backup mode. Paths are relative to the repo."""
    files = []
    if VIDEOS_DIR.is_dir():
        for f in sorted(VIDEOS_DIR.rglob("*")):
            if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
                files.append({"path": f.relative_to(REPO_DIR).as_posix(), "name": f.name, "size_mb": round(f.stat().st_size / 1e6, 1)})
    return {"folder": VIDEOS_DIR.relative_to(REPO_DIR).as_posix(), "videos": files}


@router.get("/sources/files")
def file_sources_status(request: Request) -> dict:
    fs = _rt(request).file_sources
    return {"running": {pos: src.path.name for pos, (src, _) in fs.sources.items()}}


@router.post("/sources/files")
async def start_file_sources(request: Request, body: dict[str, str], backup: bool = False) -> dict:
    """Play server videos as cameras, live (detection runs on them). `?backup=true`: only for
    cameras that have no video chosen on /camera (those play it processed, app/core/playlist.py)."""
    bad = [k for k in body if k not in POSITIONS]
    if bad:
        raise HTTPException(400, detail={"code": "BAD_POSITION", "message": f"unknown positions: {bad}"})
    if not body:
        raise HTTPException(400, detail={"code": "EMPTY", "message": "give at least one position: path"})
    rt = _rt(request)
    pl = rt.playlist() if backup and rt.settings.replay_uploads else {}
    uploaded = [cam for cam, path in pl.items() if path]
    wanted = {pos: path for pos, path in body.items() if pos not in uploaded}
    try:
        started = await rt.file_sources.start(wanted) if wanted else []
    except FileNotFoundError as e:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": str(e)})
    return {"started": started, "uploaded": sorted(uploaded)}


@router.delete("/sources/files")
def stop_file_sources(request: Request) -> dict:
    stopped = _rt(request).file_sources.stop_all()
    return {"stopped": True, "positions": stopped}


# ---------------- which video plays as which camera (page /camera, app/core/playlist.py) ----------------
@router.get("/playlist")
def get_playlist(request: Request) -> dict:
    """Each camera's chosen video (or null = off), whether it is processed / playing, and the
    backup videos."""
    return _rt(request).playlist_status()


@router.put("/playlist")
async def put_playlist(request: Request, body: dict[str, Any]) -> dict:
    """Choose videos: {"front": "videos/uploads/...mp4", "left": null, ...} (cameras not given keep
    theirs). Each is processed with the settings of now as its camera, then plays in the apps.
    async on purpose: starting a camera happens on the event loop."""
    bad = [k for k in body if k not in POSITIONS]
    if bad:
        raise _bad("BAD_POSITION", f"unknown cameras: {bad}")
    if any(v is not None and not isinstance(v, str) for v in body.values()):
        raise _bad("BAD_PATH", "give a video path from the videos folder, or null")
    rt = _rt(request)
    try:
        rt.set_playlist({cam: (path or None) for cam, path in body.items()})
    except ValueError as e:
        raise _bad("NOT_FOUND", str(e), 404)
    return rt.playlist_status()


@router.get("/processed/{name}")
def processed_video(request: Request, name: str):
    """A finished processed video (boxes, warnings and sound burned in) for the apps to download
    and play: the `video_url` of GET /api/playlist and the `playlist` message."""
    import re

    rt = _rt(request)
    if not re.fullmatch(r"[0-9a-f]{16}\.mp4", name) or not rt.processed.path_for(name[:-4]).is_file():
        raise _bad("NOT_FOUND", "no such processed video", 404)
    return FileResponse(rt.processed.path_for(name[:-4]), media_type="video/mp4")


# ---------------- whole video files (page /camera, app/core/video_jobs.py) ----------------
def _safe_video_name(name: str, camera: str | None = None) -> str:
    """A safe file name for an uploaded video: letters, digits, dot, dash and underscore only.
    With a camera it goes after the time: 2026-12-13_140909_back_clip.mp4 (app/core/replay.py)."""
    base = "".join(c if c.isalnum() or c in "._-" else "_" for c in (name or "").strip())[-60:].lstrip(".")
    suffix = "." + base.rsplit(".", 1)[-1].lower() if "." in base else ""
    if suffix not in VIDEO_EXTS:
        raise _bad("BAD_VIDEO", f"not a video file (use one of {', '.join(sorted(VIDEO_EXTS))})")
    return f"{datetime.now():%Y-%m-%d_%H%M%S}_{camera + '_' if camera else ''}{base}"


@router.put("/videos/upload", status_code=201)
async def upload_video(request: Request, name: str, camera: str | None = None) -> dict:
    """The raw video file is the request body (no form encoding). Saved in videos/uploads/.
    `camera` (front, back, left, right): which camera filmed it; kept in the file name."""
    import anyio

    from app.config import UPLOADS_DIR

    if camera is not None and camera not in POSITIONS:
        raise _bad("BAD_POSITION", "camera must be front, back, left or right")
    limit = _rt(request).settings.video_upload_max_mb * 1e6
    target = UPLOADS_DIR / _safe_video_name(name, camera)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    size = 0
    try:
        async with await anyio.open_file(tmp, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise _bad("TOO_BIG", f"the video is bigger than {limit / 1e6:.0f} MB", 413)
                await f.write(chunk)
        if size == 0:
            raise _bad("EMPTY", "no video data was sent")
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    return {"path": target.relative_to(REPO_DIR).as_posix(), "name": target.name, "size_mb": round(size / 1e6, 1),
            "camera": camera}


@router.get("/videos/jobs")
def list_video_jobs(request: Request) -> dict:
    rt = _rt(request)
    return {"detector": rt.detector_state(), "jobs": rt.video_jobs.list()}


@router.post("/videos/jobs", status_code=202)
def add_video_job(request: Request, body: dict[str, Any]) -> dict:
    """Process a video from the videos/ folder: {"path": "videos/demo/road_1.mp4", "camera": "back"}.
    Without "camera": the one in the file name, else front."""
    path = body.get("path")
    if not isinstance(path, str) or not path:
        raise _bad("NO_PATH", 'give {"path": "videos/..."}')
    camera = body.get("camera")
    if camera is not None and camera not in POSITIONS:
        raise _bad("BAD_POSITION", "camera must be front, back, left or right")
    try:
        return _rt(request).video_jobs.add(path, camera).to_json()
    except ValueError as e:
        raise _bad("NOT_FOUND", str(e), 404)


@router.get("/videos/jobs/{job_id}")
def get_video_job(request: Request, job_id: str) -> dict:
    job = _rt(request).video_jobs.get(job_id)
    if job is None:
        raise _bad("NOT_FOUND", f"job {job_id} not found", 404)
    return job.to_json()


@router.get("/videos/jobs/{job_id}/result")
def video_job_result(request: Request, job_id: str) -> dict:
    """Boxes and warnings for every checked picture (time in seconds of video), and the English summary."""
    result = _rt(request).video_jobs.result(job_id)
    if result is None:
        raise _bad("NOT_READY", "this video is not processed yet", 404)
    return result


@router.get("/videos/file")
def video_file(request: Request, path: str):
    """A video from the videos/ folder, for the phone to play under the results (supports seeking)."""
    try:
        file = _rt(request).video_jobs.file_for(path)
    except ValueError as e:
        raise _bad("NOT_FOUND", str(e), 404)
    return FileResponse(file)
