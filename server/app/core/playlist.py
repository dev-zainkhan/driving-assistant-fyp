"""Which video plays as which camera in the apps (chosen on the /camera page).

Every video is first processed whole on this laptop (app/core/video_jobs.py) with the settings of
that moment, as its camera; only then does it play in the apps, with the saved boxes
(app/core/replay.py). The four backup videos in videos/backup/ (front.mp4, back.mp4, left.mp4,
right.mp4) are the default; a camera set to None stays off. Kept in server/data/playlist.json, so
each laptop (and each team member's own network) has its own choice.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.protocol import POSITIONS

log = logging.getLogger("da.playlist")

VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm")


def backup_videos(repo_dir: Path) -> dict[str, str]:
    """camera -> the backup video for it (videos/backup/<camera>.*), only those that exist."""
    out: dict[str, str] = {}
    folder = repo_dir / "videos" / "backup"
    for cam in POSITIONS:
        for ext in VIDEO_EXTS:
            f = folder / f"{cam}{ext}"
            if f.is_file():
                out[cam] = f.relative_to(repo_dir).as_posix()
                break
    return out


def load_playlist(file: Path, repo_dir: Path) -> dict[str, str | None]:
    """camera -> chosen video (repo-relative path) or None (camera off). Without a saved choice:
    the backup videos."""
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        return {cam: data.get(cam) if isinstance(data.get(cam), str) else None for cam in POSITIONS}
    except FileNotFoundError:
        backups = backup_videos(repo_dir)
        return {cam: backups.get(cam) for cam in POSITIONS}
    except (OSError, ValueError) as e:
        log.warning("playlist %s cannot be read (%s): using the backup videos", file, e)
        backups = backup_videos(repo_dir)
        return {cam: backups.get(cam) for cam in POSITIONS}


def save_playlist(file: Path, playlist: dict[str, str | None]) -> None:
    """Save the chosen video of each camera (written to a temporary file first, so it is never half written)."""
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps({cam: playlist.get(cam) for cam in POSITIONS}, indent=2), encoding="utf-8")
    tmp.replace(file)
