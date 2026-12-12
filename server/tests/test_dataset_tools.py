"""Dataset tools for our own Pakistani frames: extract_frames.py, prelabel.py, build_road_objects_dataset.py."""
import csv
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from build_road_objects_dataset import near_any  # noqa: E402
from extract_frames import assign_splits, bits_apart, dhash, safe_name, sharpness  # noqa: E402
from prelabel import yolo_lines  # noqa: E402


def noisy(seed: int, h=240, w=320) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (h, w, 3), dtype=np.uint8)


def test_split_is_by_group_and_every_split_gets_some():
    groups = {f"drive{i}": 40 for i in range(8)}
    split = assign_splits(groups, {}, {"train": 0.6, "val": 0.15, "test": 0.25}, seed=0)
    assert set(split) == set(groups)
    per = {s: sum(groups[g] for g in groups if split[g] == s) for s in ("train", "val", "test")}
    assert per["test"] >= 40 and per["val"] >= 40 and per["train"] > per["test"]


def test_known_groups_keep_their_split():
    known = {"drive0": "test", "drive1": "train"}
    split = assign_splits({"drive0": 10, "drive1": 10, "drive2": 10}, known, {"train": 0.6, "val": 0.15, "test": 0.25}, 0)
    assert split["drive0"] == "test" and split["drive1"] == "train" and "drive2" in split


def test_hash_finds_the_same_picture_but_not_another():
    a, b = noisy(1), noisy(2)
    assert bits_apart(dhash(a), dhash(cv2.GaussianBlur(a, (3, 3), 0))) <= 8
    assert bits_apart(dhash(a), dhash(b)) > 10
    pool = np.array([dhash(a)], dtype=np.uint64)
    assert near_any(dhash(a), pool, 4) and not near_any(dhash(b), pool, 4)


def test_blurred_frames_score_low():
    a = noisy(3)
    assert sharpness(cv2.GaussianBlur(a, (31, 31), 0)) < 40 < sharpness(a)


def test_names_and_yolo_lines():
    assert safe_name("Lahore drive (1).mp4") == "Lahore_drive_1_mp4"
    lines = yolo_lines([(0.5, 0.6, 0.2, 0.1), (0.1, 0.1, 0.05, 0.05)], [0, 30], keep={0, 1})
    assert lines == ["0 0.500000 0.600000 0.200000 0.100000"]
    assert len(yolo_lines([(0.5, 0.5, 0.1, 0.1)], [30], keep=None)) == 1


def test_extract_frames_end_to_end(tmp_path):
    src = tmp_path / "videos"
    src.mkdir()
    for v in range(4):  # 4 drives, 4 s each at 10 fps -> 2 frames each at --every 2
        w = cv2.VideoWriter(str(src / f"drive{v}.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
        for i in range(40):
            w.write(noisy(100 * v + i))
        w.release()
    out = tmp_path / "pk_frames"
    cmd = [sys.executable, str(TOOLS / "extract_frames.py"), "--src", str(src), "--out", str(out), "--every", "2"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    with (out / "groups.csv").open(encoding="utf8") as f:
        groups = {row["group"]: row["split"] for row in csv.DictReader(f)}
    assert set(groups) == {f"drive{v}" for v in range(4)}
    assert "test" in groups.values()
    for g, s in groups.items():  # all frames of one drive are in its one split
        assert len(list((out / "images" / s).glob(f"{g}__*.jpg"))) == 2
        assert not any(p.name.startswith(g + "__") for p in out.rglob("*.jpg") if p.parent.name != s)
    # a second run keeps the split and adds nothing twice
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert len(list(out.rglob("*.jpg"))) == 8


def test_rickshaw_is_a_new_last_class_and_old_ids_stay():
    from prelabel import class_names, coco_rickshaw_lines

    old = ["pothole", "speed_breaker"] + [f"sign{i}" for i in range(63)]
    names = class_names(old, ["pothole", "rickshaw"])
    assert names[:65] == old and names[65] == "rickshaw"
    assert class_names(old, ["pothole"]) == old  # not asked: nothing added
    assert class_names(names, ["rickshaw"]) == names  # model already has it: not twice
    # COCO car (2), bus (5), truck (7) become first rickshaw boxes; a person (0) or a weak box does not
    lines = coco_rickshaw_lines([(0.5, 0.5, 0.2, 0.3), (0.1, 0.1, 0.1, 0.1), (0.7, 0.6, 0.2, 0.2), (0.3, 0.3, 0.1, 0.1)],
                                [2, 0, 7, 5], [0.6, 0.9, 0.4, 0.1], 65, 0.25)
    assert lines == ["65 0.500000 0.500000 0.200000 0.300000", "65 0.700000 0.600000 0.200000 0.200000"]


def test_rickshaw_is_a_vehicle_everywhere():
    from app.core import protocol
    from app.core.road_objects import map_class
    from app.models.schemas import Settings

    assert "rickshaw" in protocol.CLASSES and "rickshaw" in protocol.VEHICLE_CLASSES
    assert map_class("rickshaw") == ("rickshaw", None)
    assert protocol.group_of("rickshaw") == "vehicles"
    assert Settings().real_heights_m["rickshaw"] == 1.8
    builder = (Path(__file__).resolve().parents[1] / "tools" / "build_road_objects_dataset.py").read_text(encoding="utf8")
    assert '+ signs + ["rickshaw"]' in builder
