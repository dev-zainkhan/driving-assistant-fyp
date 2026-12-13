"""Uploaded videos per camera, near-only boxes, portrait distance and replaying saved boxes (2026-12-13)."""
import os
import time

from app.core.distance import estimate_distance_m, focal_px
from app.core.replay import Replay, fit_transform
from app.core.video_jobs import camera_from_name
from app.core.warnings import near_flag
from app.models.schemas import Settings


def test_focal_length_uses_the_long_side_of_the_picture():
    assert focal_px(850, 67) == focal_px(478, 67, 850)  # landscape and portrait: same lens
    s = Settings()
    box = (0.4, 0.5, 0.6, 0.6)  # a car 0.1 of the picture's height
    land = estimate_distance_m(box, "car", 850, 478, 67, s.real_heights_m, 1)
    # the same car filmed upright is 0.1 of 850 px high: farther than the old width rule said
    port = estimate_distance_m((0.3, 0.5, 0.7, 0.5 + 47.8 / 850), "car", 478, 850, 67, s.real_heights_m, 1)
    assert abs(land - port) < 0.01


def test_boxes_use_the_alert_distances_set_in_the_app():
    s = Settings()
    s.alerts["vehicles"].alert_at_m = 19
    s.alerts["people"].alert_at_m = 6
    assert near_flag(s, "car", "vehicles", 18.9) is True
    assert near_flag(s, "truck", "vehicles", 19.5) is False
    assert near_flag(s, "motorcycle", "vehicles", 15) is True
    assert near_flag(s, "person", "people", 6.5) is False
    assert near_flag(s, "person", "people", 5.5) is True
    assert near_flag(s, "car", "vehicles", None) is False  # too small to measure = far
    assert near_flag(s, "traffic light", "traffic_lights", 50) is None  # not by distance


def test_camera_from_the_file_name():
    assert camera_from_name("2026-12-13_140909_back_clip.mp4") == "back"
    assert camera_from_name("left.webm") == "left"
    assert camera_from_name("Front.mp4") == "front"
    assert camera_from_name("road_1.mp4") is None
    assert camera_from_name("frontage.mp4") is None


def test_playlist_defaults_to_the_backup_videos(tmp_path):
    from app.core.playlist import backup_videos, load_playlist, save_playlist

    (tmp_path / "videos" / "backup").mkdir(parents=True)
    for cam in ("front", "left"):
        (tmp_path / "videos" / "backup" / f"{cam}.mp4").write_bytes(b"x")
    assert backup_videos(tmp_path) == {"front": "videos/backup/front.mp4", "left": "videos/backup/left.mp4"}
    file = tmp_path / "my_playlist.json"  # not the conftest one
    assert load_playlist(file, tmp_path) == {"front": "videos/backup/front.mp4", "back": None,
                                             "left": "videos/backup/left.mp4", "right": None}
    save_playlist(file, {"front": None, "back": "videos/uploads/a.mp4"})
    assert load_playlist(file, tmp_path) == {"front": None, "back": "videos/uploads/a.mp4", "left": None, "right": None}


def test_fit_transform_portrait_into_landscape_stream():
    ox, oy, sx, sy = fit_transform(478, 850, 640, 360)
    assert oy == 0 and sy == 1
    assert abs(sx - (478 * 360 / 850) / 640) < 1e-9 and abs(ox - (1 - sx) / 2) < 1e-9


def test_replay_gives_saved_boxes_by_video_time():
    result = {"name": "x.mp4", "width": 640, "height": 360, "frames": [
        {"t": 0.0, "objects": [{"id": 1, "cls": "car", "conf": 0.9, "box": [0.1, 0.1, 0.3, 0.3], "distance_m": 8.0,
                               "level": "danger", "state": None, "label": None, "near": True}],
         "warning": {"level": "danger", "codes": ["VEHICLE_BEHIND"], "text": "Car behind, 8 m"}, "road": None},
        {"t": 0.1, "objects": [{"id": 1, "cls": "car", "conf": 0.9, "box": [0.2, 0.1, 0.4, 0.3], "distance_m": 7.5,
                                "level": "danger", "state": None, "label": None, "near": True}],
         "warning": {"level": "danger", "codes": ["VEHICLE_BEHIND"], "text": "Car behind, 8 m"}, "road": None},
    ]}
    rp = Replay.from_result("back", "j1", result, 640, 360)
    objects, warning, road = rp.at(0.05)
    assert warning["text"] == "Car behind, 8 m" and warning["codes"] == ["VEHICLE_BEHIND"]
    assert len(objects) == 1 and objects[0]["near"] is True and abs(objects[0]["box"][0] - 0.15) < 1e-6
    assert rp.at(5.0)[0] == []  # past the checked part: no boxes
    assert rp.at(-1)[0] == []
