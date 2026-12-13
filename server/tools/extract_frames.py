"""Take frames from our own Pakistani road videos (and photos) for labelling, split by VIDEO.

Every video is one group; photos are grouped by their sub-folder, or (loose photos) by the day
they were taken. A whole group goes to one split, train / val / test, so frames of one drive never
end up on both sides: the test set stays honest (see eval_map.py). The split of a group is saved
in groups.csv and kept when the script is run again with more videos.

From videos, one frame every --every seconds (default 2.5). Frames that are blurred (moving
phone) or nearly the same as the last kept frame (car standing at a light) are skipped.

Usage (from server/):
  ..\\.venv\\Scripts\\python.exe tools\\extract_frames.py --src D:\\pk_videos
Options: --out ..\\datasets\\pk_frames, --every 2.5, --val 0.15, --test 0.25, --seed 0,
--min-sharp 40 (blur limit), --same-bits 3 (near-duplicate limit), --max-side 1280.
Output: <out>/images/{train,val,test}/<group>__<time>.jpg, <out>/groups.csv, <out>/frames.csv
Next step: tools\\prelabel.py puts first boxes on them.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
import re
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".3gp", ".m4v", ".webm"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".heic"}
SPLITS = ("train", "val", "test")


# ---------------- small helpers (tested in tests/test_dataset_tools.py) ----------------
def safe_name(s: str) -> str:
    """A file name without spaces or odd characters."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_") or "group"


def dhash(img: np.ndarray) -> int:
    """64-bit difference hash of a picture: near-identical pictures differ in few bits."""
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    a = cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def bits_apart(a: int, b: int) -> int:
    """How different two picture fingerprints are."""
    return bin(a ^ b).count("1")


def sharpness(img: np.ndarray) -> float:
    """Variance of the Laplacian on a 640 px wide grey copy: low = blurred."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if g.shape[1] > 640:
        g = cv2.resize(g, (640, round(g.shape[0] * 640 / g.shape[1])), interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def assign_splits(groups: dict[str, int], known: dict[str, str], shares: dict[str, float], seed: int) -> dict[str, str]:
    """Give every new group a split. `groups` = group -> number of frames. Known groups keep theirs.

    New groups are taken in a fixed random order and each goes to the split that is furthest
    below its share of frames, so even a handful of videos gives a test split.
    """
    out = dict(known)
    have = {s: sum(n for g, n in groups.items() if out.get(g) == s) for s in SPLITS}
    new = sorted(g for g in groups if g not in out)
    random.Random(seed).shuffle(new)
    for g in new:
        total = sum(have.values()) + groups[g]
        split = max(SPLITS, key=lambda s: (shares[s] * total - have[s], shares[s]))
        out[g] = split
        have[split] += groups[g]
    return out


# ---------------- reading the sources ----------------
def find_groups(src: Path) -> dict[str, list[Path]]:
    """group name -> files. One group per video; photos per sub-folder, loose photos per day."""
    groups: dict[str, list[Path]] = {}
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        if ext in VIDEO_EXT:
            rel = p.relative_to(src).with_suffix("")
            groups.setdefault(safe_name("_".join(rel.parts)), []).append(p)
        elif ext in IMG_EXT:
            if p.parent != src:
                name = "photos_" + "_".join(p.parent.relative_to(src).parts)
            else:
                name = "photos_" + dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y%m%d")
            groups.setdefault(safe_name(name), []).append(p)
    return groups


def video_frames(path: Path, every: float):
    """(time_s, frame) every `every` seconds."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        print(f"  cannot open {path.name}, skipped")
        return
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(fps * every))
    i = 0
    while True:
        if i % step == 0:
            ok, frame = cap.read()
            if not ok:
                break
            yield i / fps, frame
        elif not cap.grab():
            break
        i += 1
    cap.release()


def photo_frames(paths: list[Path]):
    """Use photos as frames (when given pictures instead of videos)."""
    for k, p in enumerate(paths):
        img = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            print(f"  cannot read {p.name} (HEIC needs converting to JPG first), skipped")
            continue
        yield float(k), img


def estimate_frames(files: list[Path], every: float) -> int:
    """Frames a group will give before blur and duplicate checks: video length / every, or photos."""
    n = 0
    for f in files:
        if f.suffix.lower() in VIDEO_EXT:
            cap = cv2.VideoCapture(str(f))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            n += int(cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps / every) + 1
            cap.release()
        else:
            n += 1
    return n


def shrink(img: np.ndarray, max_side: int) -> np.ndarray:
    """Make a picture smaller (long side max_side)."""
    h, w = img.shape[:2]
    s = max_side / max(h, w)
    return img if s >= 1 else cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)


# ---------------- main ----------------
def main() -> None:
    """Take one picture every few seconds from road videos, split by video into train/val/test."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, help="folder with the videos and photos")
    ap.add_argument("--out", default=str(ROOT / "datasets" / "pk_frames"))
    ap.add_argument("--every", type=float, default=2.5, help="seconds between frames of a video")
    ap.add_argument("--val", type=float, default=0.15)
    ap.add_argument("--test", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--min-sharp", type=float, default=40, help="frames less sharp than this are skipped")
    ap.add_argument("--same-bits", type=int, default=3, help="frames this close to the last kept one are skipped")
    ap.add_argument("--max-side", type=int, default=1280)
    a = ap.parse_args()

    src, out = Path(a.src), Path(a.out)
    if not src.is_dir():
        sys.exit(f"no folder {src}")
    groups = find_groups(src)
    if not groups:
        sys.exit(f"no videos or photos in {src}")

    gfile = out / "groups.csv"
    known: dict[str, str] = {}
    if gfile.exists():
        with gfile.open(encoding="utf8") as f:
            known = {r["group"]: r["split"] for r in csv.DictReader(f)}

    # The split is chosen from an estimate of frames per group (video length / every), so frames
    # are written straight away and long drives never sit in memory.
    shares = {"train": 1 - a.val - a.test, "val": a.val, "test": a.test}
    done = {g for g in groups if g in known and any((out / "images" / known[g]).glob(f"{g}__*"))}
    estimate = {g: (len(list((out / "images" / known[g]).glob(f"{g}__*"))) if g in done else estimate_frames(f, a.every))
                for g, f in groups.items()}
    split_of = assign_splits(estimate, known, shares, a.seed)

    rows = []
    counts = {g: estimate[g] for g in done}
    stats = {"blurred": 0, "same": 0}
    for g, files in groups.items():
        if g in done:
            continue  # taken in an earlier run
        d = out / "images" / split_of[g]
        d.mkdir(parents=True, exist_ok=True)
        last, n = None, 0
        for f in files:
            it = video_frames(f, a.every) if f.suffix.lower() in VIDEO_EXT else photo_frames([f])
            for t, img in it:
                if sharpness(img) < a.min_sharp:
                    stats["blurred"] += 1
                    continue
                h = dhash(img)
                if last is not None and bits_apart(h, last) <= a.same_bits:
                    stats["same"] += 1
                    continue
                last = h
                name = f"{g}__{t:07.1f}s.jpg" if len(files) == 1 and f.suffix.lower() in VIDEO_EXT else f"{g}__{n:05d}.jpg"
                cv2.imencode(".jpg", shrink(img, a.max_side), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(d / name))
                rows.append((name, g, split_of[g]))
                n += 1
        counts[g] = n
        print(f"  {g}: {n} frames -> {split_of[g]}")

    out.mkdir(parents=True, exist_ok=True)
    with gfile.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["group", "split", "frames"])
        for g in sorted(split_of):
            w.writerow([g, split_of[g], counts.get(g, 0)])
    ffile = out / "frames.csv"
    new_file = not ffile.exists()
    with ffile.open("a", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["file", "group", "split"])
        w.writerows(rows)

    per = {s: sum(n for g, n in counts.items() if split_of[g] == s) for s in SPLITS}
    gs = {s: sum(1 for g in counts if split_of[g] == s) for s in SPLITS}
    print(f"\nnew frames {len(rows)} (skipped: {stats['blurred']} blurred, {stats['same']} same as the one before)")
    print("frames per split (groups): " + ", ".join(f"{s} {per[s]} ({gs[s]})" for s in SPLITS))
    print(f"split of each video: {gfile}")
    if gs["test"] == 0:
        print("NOTE: no group in test yet; add more videos (a test set needs drives never used for training)")


if __name__ == "__main__":
    main()
