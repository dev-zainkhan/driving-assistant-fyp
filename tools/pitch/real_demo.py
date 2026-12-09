"""Make the pitch's demo clips from REAL footage with our own models (no 3D).

Writes to tools/pitch/pro/real/:
  car.gif     approaching cars on a real street (YOLOv8n)
  person.gif  a person beside the car on the side camera
  board.gif   traffic light colour + sign board read by OCR
  hazard.gif  potholes and speed breakers in real photos (our road_objects.pt)
  sim_side.jpg, sim_night.jpg  simulated views for peripheral vision loss and night blindness
Run with the project venv:  .venv\\Scripts\\python.exe tools\\pitch\\real_demo.py
"""
import random
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))
from app.core.lights import light_colour  # noqa: E402
from app.core.road_objects import map_class  # noqa: E402

OUT = Path(__file__).parent / "pro" / "real"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 640, 360
coco = YOLO(str(ROOT / "server/weights/yolov8n.pt"))
road = YOLO(str(ROOT / "server/weights/road_objects.pt"))
COCO_KEEP = {0: "Person", 1: "Bicycle", 2: "Car", 3: "Bike", 5: "Bus", 7: "Vehicle", 9: "Traffic light", 11: "Stop sign"}
COL = {"Person": (68, 68, 239), "Car": (11, 158, 245), "Bus": (11, 158, 245), "Vehicle": (11, 158, 245), "Bike": (11, 158, 245),
       "Bicycle": (11, 158, 245), "Pothole": (68, 68, 239), "Speed breaker": (11, 158, 245), "board": (248, 189, 56)}
LIGHT = {"red": (68, 68, 239), "yellow": (21, 204, 250), "green": (94, 197, 34)}
FONT = cv2.FONT_HERSHEY_DUPLEX


def chip(img, x, y, text, col, scale=0.5):
    (tw, th), _ = cv2.getTextSize(text, FONT, scale, 1)
    y = max(th + 6, y)
    cv2.rectangle(img, (x, y - th - 6), (x + tw + 8, y), col, -1)
    cv2.putText(img, text, (x + 4, y - 4), FONT, scale, (255, 255, 255), 1, cv2.LINE_AA)


def box(img, b, label, col):
    x1, y1, x2, y2 = map(int, b)
    cv2.rectangle(img, (x1, y1), (x2, y2), col, 2, cv2.LINE_AA)
    chip(img, x1, y1, label, col, 0.45)


def banner(img, text, col=(68, 68, 239)):
    (tw, th), _ = cv2.getTextSize(text, FONT, 0.7, 1)
    x = (img.shape[1] - tw) // 2 - 14
    cv2.rectangle(img, (x, 10), (x + tw + 28, 10 + th + 18), col, -1)
    ink = (20, 20, 20) if col[1] > 180 and col[2] > 180 else (255, 255, 255)  # dark text on yellow
    cv2.putText(img, text, (x + 14, 10 + th + 8), FONT, 0.7, ink, 1, cv2.LINE_AA)


def frames(path, start, secs, fps=10):
    cap = cv2.VideoCapture(str(path))
    src = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    step, n, i = src / fps, int(secs * fps), 0
    out, k = [], 0.0
    while len(out) < n:
        ok, f = cap.read()
        if not ok:
            break
        if i >= k:
            out.append(cv2.resize(f, (W, H)))
            k += step
        i += 1
    return out


def detect(f, conf=0.35):
    r = coco.predict(f, conf=conf, verbose=False)[0]
    return [(COCO_KEEP[int(c)], b.tolist(), float(p)) for b, c, p in zip(r.boxes.xyxy, r.boxes.cls, r.boxes.conf) if int(c) in COCO_KEEP]


def gif(name, imgs, fps=10):
    tmp = OUT / "_f"
    tmp.mkdir(exist_ok=True)
    for p in tmp.glob("*.png"):
        p.unlink()
    for i, im in enumerate(imgs):
        cv2.imwrite(str(tmp / f"{i:04d}.png"), im)
    vf = "split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "%04d.png"), "-vf", vf, "-loop", "0", str(OUT / f"{name}.gif")], check=True)
    cv2.imwrite(str(OUT / f"{name}.jpg"), imgs[len(imgs) // 2])
    print(name, len(imgs), "frames")


def car_clip():
    out = []
    for f in frames(ROOT / "videos/abc.mp4", 0.0, 5):
        near = None
        for name, b, _ in detect(f):
            if name in ("Person", "Car", "Bus", "Vehicle", "Bike", "Bicycle"):
                box(f, b, name, COL[name])
                hb = (b[3] - b[1]) / H
                if hb > 0.22 and (near is None or hb > near[1]):
                    near = (name, hb, (b[0] + b[2]) / 2 / W)
        if near:
            side = "ahead" if 0.3 < near[2] < 0.7 else ("on the left" if near[2] <= 0.3 else "on the right")
            banner(f, f"{near[0]} {side}")
        out.append(f)
    gif("car", out)


def person_clip():
    out, last, age = [], None, 99
    for f in frames(ROOT / "videos/test/left.webm", 0.0, 3.5):
        people = [b for name, b, _ in detect(f, 0.25) if name == "Person"]
        if people:
            last, age = max(people, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])), 0
        else:
            age += 1
        if last is not None and age <= 4:
            box(f, last, "Person", COL["Person"])
            banner(f, "Person on the left")
        out.append(f)
    gif("person", out)


def board_clip():
    import easyocr
    reader = easyocr.Reader(["en", "ur"], gpu=True, model_storage_directory=str(ROOT / "server/weights/easyocr"), download_enabled=False, verbose=False)
    clip = frames(ROOT / "videos/test/board_demo.webm", 3.0, 6)
    best, text = 0.0, None  # first pass: the clearest reading of the board (the app keeps the best repeat too)
    for f in clip[::4]:
        lines = [(t, p) for _, t, p in reader.readtext(f) if p > 0.3 and len(t) > 2 and t.isascii()]
        if lines and sum(p for _, p in lines) > best:
            best, text = sum(p for _, p in lines), " · ".join(t for t, _ in lines)
    out, tbox, best = [], None, 1e9
    for i, f in enumerate(clip):
        clean = f.copy()
        if i % 4 == 0:
            lines = [(np.array(b), t, p) for b, t, p in reader.readtext(clean) if p > 0.3 and len(t) > 2 and t.isascii()]
            if lines:
                pts = np.vstack([b for b, _, _ in lines])
                tbox = (*pts.min(0), *pts.max(0))
                score = sum(p for _, _, p in lines)
                if score > best:  # keep the clearest reading so far, like the app's repeat filter
                    best, text = score, " · ".join(t for _, t, _ in sorted(lines, key=lambda l: l[0][0][1]))
        msgs = []
        for name, b, _ in detect(clean):
            if name == "Traffic light":
                c = light_colour(clean, (b[0] / W, b[1] / H, b[2] / W, b[3] / H))
                if c:
                    box(f, b, f"{c.capitalize()} light", LIGHT[c])
                    msgs.append(f"{c.capitalize()} light")
            elif name in ("Car", "Bus", "Vehicle", "Person"):
                box(f, b, name, COL[name])
        if text and tbox is not None:
            box(f, tbox, "Sign board", COL["board"])
            msgs.append(f"Board: {text}")
        if msgs:
            banner(f, msgs[-1], (180, 110, 20))
        out.append(f)
    gif("board", out)


HAZARD_FILES = ["phva_00014.jpg", "phva_00004.jpg", "0004_jpg.rf.f92ab952cd8544f887caf35fcccbcd10.jpg", "sbval_00166.jpg", "sbval_00065.jpg", "sbval_00091.jpg"]  # checked by eye: no watermarks, right boxes


def hazard_clip(n=3):
    imgs = sorted((ROOT / "datasets/road_objects/images/val").glob("*.jpg")) + sorted((ROOT / "datasets/potholes/test/images").glob("*.jpg"))
    if HAZARD_FILES:
        imgs = [p for p in imgs if p.name in HAZARD_FILES]
    random.Random(11).shuffle(imgs)
    picks = {"Pothole": [], "Speed breaker": []}
    for p in imgs:
        if all(len(v) >= n for v in picks.values()):
            break
        im = cv2.imread(str(p))
        if im is None or im.shape[1] < 400:
            continue
        r = road.predict(im, conf=0.55, verbose=False)[0]
        found = [(map_class(r.names[int(c)]), b.tolist()) for b, c in zip(r.boxes.xyxy, r.boxes.cls)]
        found = [(m[0].capitalize(), b) for m, b in found if m and m[0] in ("pothole", "speed breaker")]
        if not found or len({k for k, _ in found}) > 1 or len(picks[found[0][0]]) >= n:
            continue
        if max((b[2] - b[0]) * (b[3] - b[1]) for _, b in found) < 0.03 * im.shape[0] * im.shape[1]:
            continue
        print("hazard", found[0][0], p.name)
        sx, sy = W / im.shape[1], H / im.shape[0]
        im = cv2.resize(im, (W, H))
        for nm, b in found:
            box(im, (b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy), nm, COL[nm])
        banner(im, f"{found[0][0]} ahead, slow down")
        picks[found[0][0]].append(im)
    seq = [im for pair in zip(picks["Pothole"], picks["Speed breaker"]) for im in pair]
    gif("hazard", [im for im in seq for _ in range(15)], fps=10)


def simulated():
    f = frames(ROOT / "videos/abc.mp4", 0.0, 5)[25]  # the same moment as car.jpg (middle of car.gif)
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W * 0.14)) ** 2 + ((yy - H * 0.55) / (H * 0.25)) ** 2)
    mask = np.clip(1.4 - d, 0, 1)[..., None]
    side = (f * mask + cv2.GaussianBlur(f, (51, 51), 0) * 0.05 * (1 - mask)).astype(np.uint8)
    cv2.imwrite(str(OUT / "sim_side.jpg"), side)
    cv2.imwrite(str(OUT / "clear.jpg"), f)
    night = cv2.GaussianBlur(f, (9, 9), 0).astype(np.float32)
    night = (night / 255) ** 2.6 * 255 * 0.55
    glow = np.zeros((H, W), np.float32)
    cv2.circle(glow, (int(W * 0.4), int(H * 0.62)), 22, 255, -1)
    glow = cv2.GaussianBlur(glow, (0, 0), 25)[..., None]
    night = np.clip(night * np.array([1.15, 1.0, 0.85]) + glow * np.array([0.6, 0.8, 1.0]), 0, 255).astype(np.uint8)
    cv2.imwrite(str(OUT / "sim_night.jpg"), night)


if __name__ == "__main__":
    for job in sys.argv[1:] or ["simulated", "car_clip", "person_clip", "hazard_clip", "board_clip"]:
        globals()[job]()
