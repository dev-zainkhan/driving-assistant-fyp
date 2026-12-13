"""First boxes (pre-labels) on our own frames with road_objects.pt, so a person only fixes wrong boxes.

Reads <frames>/images/{train,val,test} (made by extract_frames.py) and writes one YOLO label per
picture to <frames>/labels/<split>/<name>.txt ("class cx cy w h", 0..1; an empty file = nothing
found). Class numbers are those of road_objects.pt / datasets/road_objects/data.yaml, so the
checked labels join the training set without remapping.

By default only potholes and speed breakers get boxes (the road sign classes are European, so on
Pakistani boards they mostly give wrong boxes that would only cost time to delete); use
--all-classes to keep sign boxes too. Existing label files are never overwritten (they may
already be corrected) unless --overwrite is given.

Rickshaws (2026-12-09): road_objects.pt does not know them yet. `--classes rickshaw` gives the
new class the next free id (after all classes of the model, so no old id changes) and uses the
COCO model (weights/yolov8n.pt) for first boxes: every car, truck and bus it finds becomes a
"rickshaw" box. Those include real cars: delete the boxes that are not rickshaws while checking.
data.yaml / classes.txt then list the model's classes plus "rickshaw" at the end.

--zip also makes <frames>/upload_<split>.zip (data.yaml + images + labels) to upload into
Roboflow or CVAT ("Ultralytics YOLO Detection" import). After fixing the boxes, export in YOLO
format and put the .txt files in <frames>/labels_checked/<split>/: only checked labels are used
for training (build_road_objects_dataset.py) and for the test mAP (eval_map.py --labels-dir).

Usage (from server/):
  ..\\.venv\\Scripts\\python.exe tools\\prelabel.py --zip
Options: --frames ..\\datasets\\pk_frames, --model weights\\road_objects.pt, --conf 0.25,
--imgsz 640, --device cuda:0, --classes pothole speed_breaker [rickshaw], --all-classes, --overwrite,
--coco-model weights\\yolov8n.pt.
"""
from __future__ import annotations

import argparse
import collections
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")
NEW_CLASSES = ("rickshaw",)  # classes we label ourselves that road_objects.pt does not have yet
RICKSHAW_FROM_COCO = {2: "car", 5: "bus", 7: "truck"}  # COCO ids whose boxes start a rickshaw box


def class_names(model_names: list[str], wanted: list[str]) -> list[str]:
    """The model's classes, then any wanted new class it lacks (new last ids; old ids unchanged)."""
    names = list(model_names)
    for c in NEW_CLASSES:
        if c in wanted and c not in names:
            names.append(c)
    return names


def coco_rickshaw_lines(boxes_xywhn, classes, confs, rickshaw_id: int, min_conf: float) -> list[str]:
    """COCO car / bus / truck boxes -> first "rickshaw" boxes (YOLO lines)."""
    out = []
    for (cx, cy, w, h), c, p in zip(boxes_xywhn, classes, confs):
        if int(c) in RICKSHAW_FROM_COCO and p >= min_conf:
            out.append(f"{rickshaw_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return out


def yolo_lines(boxes_xywhn, classes, keep: set[int] | None) -> list[str]:
    """Boxes (cx, cy, w, h normalised) and class ids -> YOLO label lines, only classes in `keep`."""
    out = []
    for (cx, cy, w, h), c in zip(boxes_xywhn, classes):
        c = int(c)
        if keep is not None and c not in keep:
            continue
        out.append(f"{c} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return out


def main() -> None:
    """Draw our model's boxes on new pictures as a first guess for labelling."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", default=str(ROOT / "datasets" / "pk_frames"))
    ap.add_argument("--model", default=str(ROOT / "server" / "weights" / "road_objects.pt"))
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--classes", nargs="+", default=["pothole", "speed_breaker"])
    ap.add_argument("--all-classes", action="store_true")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--zip", action="store_true")
    ap.add_argument("--coco-model", default=str(ROOT / "server" / "weights" / "yolov8n.pt"),
                    help="COCO model for the first rickshaw boxes")
    a = ap.parse_args()

    import torch
    from ultralytics import YOLO

    frames = Path(a.frames)
    device = a.device if (not a.device.startswith("cuda") or torch.cuda.is_available()) else "cpu"
    model = YOLO(a.model)
    model_names = [model.names[i] for i in range(len(model.names))]
    names = class_names(model_names, a.classes)
    keep = None if a.all_classes else {names.index(c) for c in a.classes if c in model_names}
    rickshaw = "rickshaw" in a.classes and "rickshaw" not in model_names
    coco = YOLO(a.coco_model) if rickshaw else None
    if keep is not None and not keep and not rickshaw:
        raise SystemExit(f"none of {a.classes} is a class of {a.model}")
    if keep is not None and not keep:
        keep = set()  # only rickshaws: no boxes from road_objects.pt

    # data.yaml + classes.txt, so Roboflow, CVAT, Label Studio and LabelImg all know the names.
    frames.mkdir(parents=True, exist_ok=True)
    (frames / "data.yaml").write_text(yaml.safe_dump(
        {"path": str(frames).replace("\\", "/"), "train": "images/train", "val": "images/val", "test": "images/test",
         "nc": len(names), "names": names}, sort_keys=False), encoding="utf8")
    (frames / "classes.txt").write_text("\n".join(names) + "\n", encoding="utf8")

    for split in SPLITS:
        idir = frames / "images" / split
        if not idir.is_dir():
            continue
        ldir = frames / "labels" / split
        ldir.mkdir(parents=True, exist_ok=True)
        todo = [p for p in sorted(idir.iterdir()) if p.suffix.lower() in IMG_EXT
                and (a.overwrite or not (ldir / (p.stem + ".txt")).exists())]
        boxes = collections.Counter()
        with_box = 0
        for i in range(0, len(todo), 16):
            batch = todo[i:i + 16]
            paths = [str(x) for x in batch]
            results = model.predict(paths, imgsz=a.imgsz, conf=a.conf, device=device, verbose=False)
            extra = (coco.predict(paths, imgsz=a.imgsz, conf=a.conf, device=device, verbose=False) if coco
                     else [None] * len(batch))
            for p, r, cr in zip(batch, results, extra):
                lines = yolo_lines(r.boxes.xywhn.cpu().tolist(), r.boxes.cls.cpu().tolist(), keep)
                if cr is not None:
                    lines += coco_rickshaw_lines(cr.boxes.xywhn.cpu().tolist(), cr.boxes.cls.cpu().tolist(),
                                                 cr.boxes.conf.cpu().tolist(), names.index("rickshaw"), a.conf)
                (ldir / (p.stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf8")
                with_box += bool(lines)
                boxes.update(names[int(l.split()[0])] for l in lines)
        total = sum(1 for p in idir.iterdir() if p.suffix.lower() in IMG_EXT)
        print(f"{split}: {total} pictures, {len(todo)} pre-labelled now ({with_box} with a box): "
              + (", ".join(f"{n} {k}" for n, k in boxes.most_common()) or "no boxes"))
        if a.zip:
            zpath = frames / f"upload_{split}.zip"
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("data.yaml", yaml.safe_dump({"train": f"images/{split}", "val": f"images/{split}",
                                                        "nc": len(names), "names": names}, sort_keys=False))
                for p in sorted(idir.iterdir()):
                    if p.suffix.lower() in IMG_EXT:
                        z.write(p, f"images/{split}/{p.name}")
                        lab = ldir / (p.stem + ".txt")
                        if lab.exists():
                            z.write(lab, f"labels/{split}/{lab.name}")
            print(f"  upload file: {zpath}")
    shown = "all" if keep is None else sorted(names[k] for k in keep)
    if rickshaw:
        shown = [*([] if shown == "all" else shown), "rickshaw (from COCO car/bus/truck)"]
    print(f"\nconf {a.conf}, classes {shown}, device {device}")
    print("Fix the boxes, export YOLO, then put the .txt files in labels_checked/<split>/.")


if __name__ == "__main__":
    main()
