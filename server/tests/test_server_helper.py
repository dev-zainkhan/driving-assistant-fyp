"""server.bat helper: links and the test video choice (no server needed)."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("server_helper", Path(__file__).parents[1] / "tools" / "server_helper.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def test_links_show_every_page_on_the_laptop_and_the_wifi(capsys, monkeypatch):
    monkeypatch.setattr(helper, "wifi_ip", lambda: "192.168.1.5")
    helper.links()
    out = capsys.readouterr().out
    for path in ("", "/camera", "/camera/live.html", "/downloads/"):
        assert f"http://localhost:8000{path}\n" in out and f"http://192.168.1.5:8000{path}\n" in out
    assert "In the phone apps type: 192.168.1.5:8000" in out


def test_playlist_in_plain_words():
    status = {"cameras": {"front": {"path": "videos/backup/front.mp4", "state": "playing"},
                          "back": {"path": "videos/uploads/x_back.mp4", "state": "running"},
                          "left": {"path": None, "state": "off"}, "right": {"path": "videos/backup/right.mp4", "state": "queued"}}}
    lines = helper.playlist_lines(status)
    assert lines[0] == "front: front.mp4 plays" and "being processed" in lines[1]
    assert lines[2] == " left: off (no video chosen)" and "waits to be processed" in lines[3]
