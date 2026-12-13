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


def test_missing_test_videos_fall_back_to_abc():
    old = set(helper.TEST_VIDEOS.values())
    assert helper.pick_videos(old) == helper.TEST_VIDEOS
    # the phone's road videos win, each at its own camera
    assert helper.pick_videos(old | set(helper.DEMO_VIDEOS.values())) == helper.DEMO_VIDEOS
    assert helper.pick_videos(old | {"videos/demo/road_1.mp4"})["front"] == "videos/demo/road_1.mp4"
    assert helper.pick_videos(old | {"videos/demo/road_1.mp4"})["back"] == "videos/test/back.webm"
    only_abc = helper.pick_videos({"videos/abc.mp4"})
    assert set(only_abc) == {"front", "back", "left", "right"} and set(only_abc.values()) == {"videos/abc.mp4"}
    assert helper.pick_videos(set()) == {}
