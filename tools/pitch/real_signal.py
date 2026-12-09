"""Find real photos where YOLOv8n sees a traffic light and our lights.py reads its colour; save signal.gif."""
import random, sys
from pathlib import Path
import cv2
sys.path.insert(0, str(Path(__file__).parent))
import real_demo as d

KEEP = ["prio_priority_road-146~info_crosswalk-501~mand_pass_right-287.jpg", "rstr_04091.jpg"]  # checked by eye
ims = [p for p in (d.ROOT / "datasets").rglob("*.jpg") if p.name in KEEP]
picks, seen = [], 0
for p in ims:
    if len(picks) >= 4 or seen > 6000:
        break
    seen += 1
    im = cv2.imread(str(p))
    if im is None or im.shape[1] < 500:
        continue
    r = d.coco.predict(im, conf=0.4, classes=[9], verbose=False)[0]
    if not len(r.boxes):
        continue
    h, w = im.shape[:2]
    im2 = cv2.resize(im, (d.W, d.H)); sx, sy = d.W / w, d.H / h
    cols = []
    for b in r.boxes.xyxy.tolist():
        c = d.light_colour(im, (b[0] / w, b[1] / h, b[2] / w, b[3] / h))
        if c:
            cols.append(c); d.box(im2, (b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy), f"{c.capitalize()} light", d.LIGHT[c])
    if cols and (b[3] - b[1]) * sy > 18:
        c = cols[0]
        d.banner(im2, {"red": "Red light, stop", "yellow": "Yellow light, slow down", "green": "Green light"}[c], d.LIGHT[c])
        picks.append(im2); print(p, cols)
print("seen", seen, "picks", len(picks))
if picks:
    d.gif("signal", [im for im in picks for _ in range(15)])
