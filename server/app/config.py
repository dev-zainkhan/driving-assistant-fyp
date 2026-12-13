"""Paths used by the server."""
from __future__ import annotations

from pathlib import Path


SERVER_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SERVER_DIR.parent
DATA_DIR = SERVER_DIR / "data"
WEIGHTS_DIR = SERVER_DIR / "weights"
STATIC_DIR = Path(__file__).resolve().parent / "static"
VIDEOS_DIR = REPO_DIR / "videos"
DB_FILE = DATA_DIR / "driving_assistant.db"  # SQLite: settings + incidents
INCIDENTS_DIR = DATA_DIR / "incidents"  # one folder per incident (videos, front picture)
PROCESSED_DIR = DATA_DIR / "processed"  # finished video files with boxes and sound (app/core/processed_video.py)
PLAYLIST_FILE = DATA_DIR / "playlist.json"  # which video plays as which camera (app/core/playlist.py)
VIDEO_JOBS_DIR = DATA_DIR / "video_jobs"  # results of processed video files (app/core/video_jobs.py)
UPLOADS_DIR = VIDEOS_DIR / "uploads"  # videos uploaded from a phone to be processed
DOWNLOADS_DIR = REPO_DIR / "demo_results" / "downloads"  # files for phones on the Wi-Fi: <laptop>:8000/downloads/
REACT_DIST = REPO_DIR / "clients" / "react-web" / "dist"  # built dashboard, served at /app


def model_path(name: str) -> Path | str:
    """Return weights/<name> if present, else the bare name (Ultralytics downloads it)."""
    p = WEIGHTS_DIR / name
    return p if p.exists() else name
