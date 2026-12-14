import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ.setdefault("DA_DISABLE_DETECTOR", "1")
# app.main builds one app at import time; point it at a throwaway database too.
os.environ["DA_TEAM_SETTINGS"] = "0"  # tests start from the code defaults, not the team file
os.environ["DA_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="da-test-")) / "import.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def temp_database(tmp_path, monkeypatch):
    """Every test gets its own empty SQLite file, never the real server/data database."""
    monkeypatch.setenv("DA_DB_PATH", str(tmp_path / "test.db"))
    yield tmp_path / "test.db"


@pytest.fixture(autouse=True)
def no_chosen_videos(tmp_path, monkeypatch):
    """Tests never play the real backup videos: every camera starts with no chosen video
    (app/core/playlist.py). A test that needs one sets it with PUT /api/playlist."""
    import json

    file = tmp_path / "playlist.json"
    file.write_text(json.dumps({"front": None, "back": None, "left": None, "right": None}))
    monkeypatch.setattr("app.config.PLAYLIST_FILE", file)
    yield file
