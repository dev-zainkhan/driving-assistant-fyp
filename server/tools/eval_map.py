"""NFR-4: mAP50 on a small labelled set of 100 frames, printed per class.

The set is a folder in YOLO format (images + labels as "cls cx cy w h", normalised) with a
data.yaml that names the classes. Classes are matched to the model by NAME, so a set labelled
with "car"/"person" can be checked against YOLOv8n (COCO), and our road_objects set against
road_objects.pt. Classes of the set that the model does not know are listed and skipped.

AP50 is computed here (not with ultralytics' val) so the numbers come from exactly these 100
frames: per class, all predictions sorted by confidence, each matched once to a ground-truth box
of the same class in the same frame with IoU >= 0.5, then the area under the precision-recall
curve (all-point interpolation, as in VOC / COCO AP50).

Usage (from server/):
  ..\\.venv\\Scripts\\python.exe tools\\eval_map.py
      (our road_objects.pt on 100 frames of datasets/road_objects val)
  ..\\.venv\\Scripts\\python.exe tools\\eval_map.py --model weights\\yolov8n.pt --data D:\\labels\\car_person --split val
      (YOLOv8n on your own labelled car/person frames)
  ..\\.venv\\Scripts\\python.exe tools\\eval_map.py --data ..\\datasets\\pk_frames --split test --n 1000
      --labels-dir ..\\datasets\\pk_frames\\labels_checked\\test
      (the Pakistani test set: every checked picture, never used for training)
Options: --n 100 frames, --seed 0, --conf 0.001 (low on purpose for mAP), --imgsz 640, --device cuda:0,
--report-conf 0.35 (precision/recall also shown at the app's confidence), --json out.json.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


# ---------------- dataset ----------------
def load_names(data_dir: Path) -> list[str]:
    """The class names of a dataset."""
    import yaml

    names = yaml.safe_load((data_dir / "data.yaml").read_text(encoding="utf8"))["names"]
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names)]
    return [str(n) for n in names]


def find_split(data_dir: Path, split: str, need_labels: bool = True) -> tuple[Path, Path]:
    """images/<split> + labels/<split> (our layout) or <split>/images + <split>/labels (Roboflow)."""
    for imgs, labs in ((data_dir / "images" / split, data_dir / "labels" / split),
                       (data_dir / split / "images", data_dir / split / "labels")):
        if imgs.is_dir() and (labs.is_dir() or not need_labels):
            return imgs, labs
    raise SystemExit(f"no images/labels for split '{split}' in {data_dir}")


def read_labels(path: Path) -> np.ndarray:
    """Rows of [cls, x1, y1, x2, y2], normalised. Polygon rows are turned into their box."""
    rows = []
    for line in path.read_text().splitlines():
        v = line.split()
        if len(v) < 5:
            continue
        c = int(float(v[0]))
        nums = [float(x) for x in v[1:]]
        if len(nums) == 4:
            cx, cy, w, h = nums
            rows.append([c, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
        else:  # segmentation polygon x y x y ...
            xs, ys = nums[0::2], nums[1::2]
            rows.append([c, min(xs), min(ys), max(xs), max(ys)])
    return np.array(rows, dtype=float).reshape(-1, 5)


def pick_frames(imgs: Path, labs: Path, n: int, seed: int) -> list[tuple[Path, Path]]:
    """The labelled pictures to test on."""
    pairs = sorted((p, labs / (p.stem + ".txt")) for p in imgs.iterdir() if p.suffix.lower() in IMG_EXT)
    pairs = [(i, l) for i, l in pairs if l.exists()]
    if len(pairs) < n:
        print(f"only {len(pairs)} labelled frames, using all of them")
        return pairs
    return sorted(random.Random(seed).sample(pairs, n))


# ---------------- AP ----------------
def iou(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """Overlap of one box with many boxes."""
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    a = (box[2] - box[0]) * (box[3] - box[1])
    b = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    return inter / np.maximum(a + b - inter, 1e-12)


def match(preds: list[tuple[float, np.ndarray]], gts: np.ndarray, thr: float = 0.5) -> list[tuple[float, bool]]:
    """One frame, one class: (conf, is_true_positive) per prediction, highest confidence first."""
    used = np.zeros(len(gts), bool)
    out = []
    for conf, box in sorted(preds, key=lambda p: -p[0]):
        tp = False
        if len(gts):
            ious = iou(box, gts)
            ious[used] = -1
            j = int(ious.argmax())
            if ious[j] >= thr:
                used[j] = True
                tp = True
        out.append((conf, tp))
    return out


def average_precision(scored: list[tuple[float, bool]], n_gt: int) -> float:
    """Area under the precision-recall curve, all-point interpolation."""
    if n_gt == 0:
        return float("nan")
    if not scored:
        return 0.0
    scored = sorted(scored, key=lambda s: -s[0])
    tp = np.cumsum([s[1] for s in scored])
    fp = np.cumsum([not s[1] for s in scored])
    recall = tp / n_gt
    precision = tp / np.maximum(tp + fp, 1e-12)
    r = np.concatenate(([0.0], recall, [1.0]))
    p = np.concatenate(([1.0], precision, [0.0]))
    p = np.flip(np.maximum.accumulate(np.flip(p)))  # precision envelope
    i = np.where(r[1:] != r[:-1])[0]
    return float(np.sum((r[i + 1] - r[i]) * p[i + 1]))


def precision_recall(scored: list[tuple[float, bool]], n_gt: int, conf: float) -> tuple[float, float]:
    """Precision and recall at a confidence."""
    kept = [tp for c, tp in scored if c >= conf]
    tp = sum(kept)
    p = tp / len(kept) if kept else float("nan")
    r = tp / n_gt if n_gt else float("nan")
    return p, r


# ---------------- main ----------------
def main() -> None:
    """Measure how well our road objects model finds each class (mAP)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=str(ROOT / "server" / "weights" / "road_objects.pt"))
    ap.add_argument("--data", default=str(ROOT / "datasets" / "road_objects"))
    ap.add_argument("--split", default="val")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--conf", type=float, default=0.001)
    ap.add_argument("--report-conf", type=float, default=0.35)
    ap.add_argument("--iou", type=float, default=0.5, help="NMS overlap")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--json", help="also write the results to this file")
    ap.add_argument("--labels-dir", help="labels from this folder instead (e.g. datasets/pk_frames/labels_checked/test)")
    args = ap.parse_args()

    import torch
    from ultralytics import YOLO

    device = args.device if (not args.device.startswith("cuda") or torch.cuda.is_available()) else "cpu"
    data_dir = Path(args.data)
    names = load_names(data_dir)
    model = YOLO(args.model)
    model_ids = {str(v): int(k) for k, v in model.names.items()}
    common = [n for n in names if n in model_ids]
    missing = [n for n in names if n not in model_ids]
    if not common:
        raise SystemExit(f"no class of {data_dir / 'data.yaml'} is known to {args.model}")

    imgs, labs = find_split(data_dir, args.split, need_labels=not args.labels_dir)
    frames = pick_frames(imgs, Path(args.labels_dir) if args.labels_dir else labs, args.n, args.seed)
    scored: dict[str, list[tuple[float, bool]]] = {n: [] for n in common}
    n_gt = {n: 0 for n in common}
    t0 = time.perf_counter()
    for img, lab in frames:
        gt = read_labels(lab)
        r = model.predict(str(img), imgsz=args.imgsz, conf=args.conf, iou=args.iou, device=device,
                          verbose=False, max_det=300)[0]
        pb = r.boxes.xyxyn.cpu().numpy() if len(r.boxes) else np.zeros((0, 4))
        pc = r.boxes.conf.cpu().numpy() if len(r.boxes) else np.zeros(0)
        pk = r.boxes.cls.cpu().numpy().astype(int) if len(r.boxes) else np.zeros(0, int)
        for n in common:
            ci = names.index(n)
            gts = gt[gt[:, 0] == ci, 1:] if len(gt) else np.zeros((0, 4))
            n_gt[n] += len(gts)
            mid = model_ids[n]
            preds = [(float(c), b) for c, b, k in zip(pc, pb, pk) if k == mid]
            scored[n].extend(match(preds, gts))
    secs = time.perf_counter() - t0

    rows = []
    for n in common:
        if n_gt[n] == 0 and not scored[n]:
            continue  # class not in these frames and never predicted
        ap50 = average_precision(scored[n], n_gt[n])
        p, rc = precision_recall(scored[n], n_gt[n], args.report_conf)
        rows.append({"class": n, "labels": n_gt[n], "ap50": ap50, "precision": p, "recall": rc})

    with_gt = [r for r in rows if r["labels"] > 0]
    m = float(np.mean([r["ap50"] for r in with_gt])) if with_gt else float("nan")

    def f(x: float) -> str:
        """A number for the table (dash if missing)."""
        return "  -  " if x != x else f"{x:.3f}"

    print(f"\nmodel  {args.model}\ndata   {data_dir} ({args.split}), {len(frames)} frames, seed {args.seed}")
    print(f"device {device}, imgsz {args.imgsz}, {secs / max(len(frames), 1) * 1000:.0f} ms per frame\n")
    w = max(12, *(len(r["class"]) for r in rows)) if rows else 12
    print(f"{'class':<{w}}  {'labels':>6}  {'mAP50':>6}  {'P@' + str(args.report_conf):>7}  {'R@' + str(args.report_conf):>7}")
    print("-" * (w + 34))
    for r in sorted(rows, key=lambda r: (-r["labels"], r["class"])):
        print(f"{r['class']:<{w}}  {r['labels']:>6}  {f(r['ap50']):>6}  {f(r['precision']):>7}  {f(r['recall']):>7}")
    print("-" * (w + 34))
    print(f"{'all (mean)':<{w}}  {sum(n_gt.values()):>6}  {f(m):>6}   over {len(with_gt)} classes with labels")
    no_gt = [r["class"] for r in rows if r["labels"] == 0]
    if no_gt:
        print(f"\npredicted but not in these frames (no AP): {', '.join(no_gt)}")
    if missing:
        print(f"classes of the set the model does not know (skipped): {', '.join(missing)}")
    if args.json:
        Path(args.json).write_text(json.dumps({"model": args.model, "data": str(data_dir), "split": args.split,
                                               "frames": len(frames), "seed": args.seed, "map50": m, "classes": rows},
                                              indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
