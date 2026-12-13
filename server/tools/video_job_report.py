"""Pictures and a short English report for processed video files (for showing the results).

    python tools/video_job_report.py                      all processed videos of the running server
    python tools/video_job_report.py --out ../demo_results --server http://localhost:8000

For every finished job of /api/videos/jobs it takes up to 4 moments (the urgent warnings first,
spread over the video; without warnings the busiest pictures), draws the saved boxes, road area
and warning on those pictures of the original video, and saves one picture sheet per video plus
REPORT.md. Needs the server running (it reads the results over REST) and OpenCV.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
COLORS = {"none": (255, 255, 255), "caution": (21, 204, 250), "danger": (60, 146, 251), "info": (246, 130, 59)}  # BGR
LIGHTS = {"red": (68, 68, 239), "yellow": (21, 204, 250), "green": (94, 197, 34)}
NEAR = (68, 68, 239)  # red: closer than its show distance (Advanced > Boxes)
INFO_CLASSES = {"stop sign", "road sign", "sign board"}
SHEET_H = 640  # height of each picture in the sheet


def get(server: str, path: str):
    with urllib.request.urlopen(server + path, timeout=30) as r:
        return json.load(r)


def clock(t: float) -> str:
    t = max(0, int(round(t)))
    return f"{t // 60}:{t % 60:02d}"


def pick_moments(result: dict, n: int = 4) -> list[float]:
    """Up to n times: urgent warnings first, then early ones, at least a tenth of the video apart."""
    gap = max(2.0, result["duration_s"] / 10)
    order = {"danger": 0, "caution": 1, "info": 2}
    chosen: list[float] = []
    for e in sorted(result["events"], key=lambda e: (order.get(e["level"], 3), e["t"])):
        if all(abs(e["t"] - c) >= gap for c in chosen):
            chosen.append(e["t"] + 0.3)  # a moment after it starts, so the box is clearly there
        if len(chosen) == n:
            break
    if len(chosen) < n:  # fill with the busiest pictures
        for f in sorted(result["frames"], key=lambda f: -len(f["objects"])):
            if all(abs(f["t"] - c) >= gap for c in chosen):
                chosen.append(f["t"])
            if len(chosen) == n:
                break
    return sorted(chosen)


def frame_at(result: dict, t: float) -> dict | None:
    best = None
    for f in result["frames"]:
        if f["t"] <= t + 1e-6:
            best = f
        else:
            break
    return best


def draw(img: np.ndarray, frame: dict | None, t: float) -> np.ndarray:
    h, w = img.shape[:2]
    if frame is None:
        return img
    if frame.get("road"):
        layer = img.copy()
        for poly in frame["road"]:
            pts = np.array([[x * w, y * h] for x, y in poly], np.int32)
            cv2.fillPoly(layer, [pts], (246, 130, 59))
        img = cv2.addWeighted(layer, 0.2, img, 0.8, 0)
    rank = {"none": 0, "info": 1, "caution": 2, "danger": 3}
    for o in sorted(frame["objects"], key=lambda o: rank.get(o["level"], 0)):
        x1, y1, x2, y2 = o["box"]
        p1, p2 = (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h))
        color = LIGHTS.get(o.get("state")) or (
            COLORS["info"] if o["cls"] in INFO_CLASSES else NEAR if o.get("near") else COLORS.get(o["level"], COLORS["none"]))
        cv2.rectangle(img, p1, p2, color, 4 if o["level"] == "danger" else 3 if o["level"] == "caution" else 2)
        label = (o.get("label") or o["cls"]) + (f" ({o['state']})" if o.get("state") else "")
        if o.get("distance_m") is not None:
            label += f" {round(o['distance_m'])} m"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        ty = max(th + 6, p1[1])
        cv2.rectangle(img, (p1[0], ty - th - 6), (p1[0] + tw + 6, ty), color, -1)
        cv2.putText(img, label, (p1[0] + 3, ty - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (17, 17, 17), 1, cv2.LINE_AA)
    warning = frame.get("warning") or {}
    if warning.get("level", "none") != "none" and warning.get("text"):
        text = warning["text"]
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        x = max(4, (w - tw) // 2 - 8)
        bg = COLORS["danger"] if warning["level"] == "danger" else COLORS["caution"] if warning["level"] == "caution" else (253, 197, 147)
        cv2.rectangle(img, (x, 8), (x + tw + 16, 8 + th + 16), bg, -1)
        cv2.putText(img, text, (x + 8, 8 + th + 7), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (17, 17, 17), 2, cv2.LINE_AA)
    cv2.putText(img, clock(t), (8, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    return img


def sheet(result: dict, video: Path) -> np.ndarray | None:
    cap = cv2.VideoCapture(str(video))
    tiles = []
    for t in pick_moments(result):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, img = cap.read()
        if not ok:
            continue
        img = draw(img, frame_at(result, t), t)
        scale = SHEET_H / img.shape[0]
        tiles.append(cv2.resize(img, (int(img.shape[1] * scale), SHEET_H)))
    cap.release()
    if not tiles:
        return None
    gap = np.full((SHEET_H, 8, 3), 20, np.uint8)
    row = [tiles[0]]
    for tile in tiles[1:]:
        row += [gap, tile]
    return np.hstack(row)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--out", type=Path, default=REPO / "demo_results")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in get(args.server, "/api/videos/jobs")["jobs"] if j["status"] == "done"]
    if not jobs:
        print("no processed videos yet: process some on /camera first")
        return 1
    seen: set[str] = set()
    lines = ["# Processed videos: results", ""]
    for job in sorted(jobs, key=lambda j: (j["name"], -(j.get("finished") or 0))):  # newest result first
        if job["path"] in seen or not (REPO / job["path"]).is_file():
            continue  # shown already, or the video file was removed
        seen.add(job["path"])
        result = get(args.server, f"/api/videos/jobs/{job['id']}/result")
        stem = Path(job["name"]).stem
        img = sheet(result, REPO / job["path"])
        lines.append(f"## {job['name']}")
        lines.append("")
        lines += [f"- {line}" for line in result["summary"]["lines"][:3]]
        if result["events"]:
            lines.append("- Warnings:")
            lines += [f"  - {line}" for line in result["summary"]["lines"][3:]]
        if img is not None:
            name = f"{stem}_results.jpg"
            cv2.imwrite(str(args.out / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            lines += ["", f"![{job['name']}]({urllib.parse.quote(name)})"]
        lines.append("")
        print(f"{job['name']}: {result['summary']['headline']}")
    (args.out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"report: {args.out / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
