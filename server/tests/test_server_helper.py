"""server.bat helper: links and the test video choice (no server needed)."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("server_helper", Path(__file__).parents[1] / "tools" / "server_helper.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def test_links_show_the_live_camera_page_in_normal_mode_only(capsys, monkeypatch):
    monkeypatch.setattr(helper, "wifi_ip", lambda: "192.168.1.5")
    helper.links("normal")
    out = capsys.readouterr().out
    assert "http://localhost:8000/camera/live.html" in out and "http://192.168.1.5:8000/camera/live.html" in out
    assert "http://192.168.1.5:8000/camera\n" in out  # the video processing page
    helper.links("test")
    out = capsys.readouterr().out
    # test mode: the server on this laptop and from a phone, but no camera page
    assert "http://localhost:8000" in out and "http://192.168.1.5:8000" in out and "live.html" not in out
    assert "http://192.168.1.5:8000/camera\n" in out  # videos can be processed in test mode too
    assert "192.168.1.5:8000" in out.split("TYPE THIS IN THE APPS")[1]


def test_playlist_in_plain_words():
    status = {"cameras": {"front": {"path": "videos/backup/front.mp4", "state": "playing"},
                          "back": {"path": "videos/uploads/x_back.mp4", "state": "running"},
                          "left": {"path": None, "state": "off"}, "right": {"path": "videos/backup/right.mp4", "state": "queued"}}}
    lines = helper.playlist_lines(status)
    assert lines[0] == "front: front.mp4 plays" and "being processed" in lines[1]
    assert lines[2] == " left: off (no video chosen)" and "waits to be processed" in lines[3]
