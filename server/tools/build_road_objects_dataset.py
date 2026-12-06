"""Join the downloaded datasets into one YOLO dataset for our own "road objects" model.

Classes: pothole, speed_breaker, then the 63 road sign classes of StreetSignSet.
Sources (all CC BY 4.0 unless noted, downloaded into datasets/):
  potholes/        Ryukijano/Pothole-detection-Yolov8 (Roboflow export, YOLO)
  potholes2/       keremberke/pothole-segmentation (COCO json: boxes used)
  speed_breakers/  Aditya2302/speed-breaker-rumbler-dataset (YOLO, Indian roads, day + night)
  road_signs/      AlessandroFerrante/StreetSignSet (YOLO, 63 classes)

Run: .venv\\Scripts\\python.exe server\\tools\\build_road_objects_dataset.py
Output: datasets/road_objects/{images,labels}/{train,val} and data.yaml
"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2] / "datasets"
OUT = ROOT / "road_objects"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def sign_names() -> list[str]:
    data = yaml.safe_load((ROOT / "road_signs" / "data.yaml").read_text(encoding="utf-8"))
    return list(data["names"])


def copy_yolo(img_dir: Path, lbl_dir: Path, split: str, prefix: str, class_map) -> int:
    """Copy one YOLO split, renaming files and remapping class ids. Returns images copied."""
    n = 0
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in IMG_EXT:
            continue
        lbl = lbl_dir / (img.stem + ".txt")
        lines = []
        if lbl.exists():
            for row in lbl.read_text(encoding="utf-8").splitlines():
                parts = row.split()
                if len(parts) < 5:
                    continue
                cls = class_map(int(float(parts[0])))
                if cls is None:
                    continue
                if len(parts) > 5:  # a polygon: turn it into its box
                    xs = [float(v) for v in parts[1::2]]
                    ys = [float(v) for v in parts[2::2]]
                    x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
                    parts = [cls, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1]
                    lines.append(" ".join(str(round(v, 6)) if isinstance(v, float) else str(v) for v in parts))
                else:
                    lines.append(" ".join([str(cls)] + parts[1:5]))
        name = f"{prefix}_{n:05d}"
        shutil.copy2(img, OUT / "images" / split / (name + img.suffix.lower()))
        (OUT / "labels" / split / (name + ".txt")).write_text("\n".join(lines), encoding="utf-8")
        n += 1
    return n


def copy_coco_zip(zpath: Path, split: str, prefix: str, cls: int) -> int:
    """Roboflow COCO export in a zip: every box becomes class `cls`."""
    n = 0
    with zipfile.ZipFile(zpath) as z:
        ann = json.loads(z.read("_annotations.coco.json"))
        boxes: dict[int, list] = {}
        for a in ann["annotations"]:
            boxes.setdefault(a["image_id"], []).append(a["bbox"])
        for im in ann["images"]:
            if im["file_name"] not in z.namelist():
                continue
            w, h = im["width"], im["height"]
            lines = []
            for x, y, bw, bh in boxes.get(im["id"], []):
                if bw <= 1 or bh <= 1:
                    continue
                lines.append(f"{cls} {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} {bw / w:.6f} {bh / h:.6f}")
            name = f"{prefix}_{n:05d}"
            ext = Path(im["file_name"]).suffix.lower()
            (OUT / "images" / split / (name + ext)).write_bytes(z.read(im["file_name"]))
            (OUT / "labels" / split / (name + ".txt")).write_text("\n".join(lines), encoding="utf-8")
            n += 1
    return n


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for split in ("train", "val"):
        (OUT / "images" / split).mkdir(parents=True)
        (OUT / "labels" / split).mkdir(parents=True)

    signs = sign_names()
    names = ["pothole", "speed_breaker"] + signs
    counts = {}

    p = ROOT / "potholes"
    counts["potholes"] = sum(
        copy_yolo(p / src / "images", p / src / "labels", dst, f"ph{src[:2]}", lambda c: 0)
        for src, dst in (("train", "train"), ("test", "train"), ("valid", "val"))
    )
    p2 = ROOT / "potholes2"
    counts["potholes2"] = sum(
        copy_coco_zip(p2 / f"{src}.zip", dst, f"pk{src[:2]}", 0) for src, dst in (("train", "train"), ("test", "train"), ("valid", "val"))
    )
    sb = ROOT / "speed_breakers" / "dataset1"
    counts["speed_breakers"] = sum(
        copy_yolo(sb / "images" / s, sb / "labels" / s, s, f"sb{s}", lambda c: 1) for s in ("train", "val")
    )
    rs = ROOT / "road_signs"
    counts["road_signs"] = sum(
        copy_yolo(rs / src / "images", rs / src / "labels", dst, f"rs{src[:2]}", lambda c: c + 2 if 0 <= c < len(signs) else None)
        for src, dst in (("train", "train"), ("test", "train"), ("valid", "val"))
        if (rs / src / "images").exists()
    )

    (OUT / "data.yaml").write_text(
        yaml.safe_dump({"path": str(OUT).replace("\\", "/"), "train": "images/train", "val": "images/val",
                        "nc": len(names), "names": names}, sort_keys=False),
        encoding="utf-8",
    )
    tr = len(list((OUT / "images" / "train").iterdir()))
    va = len(list((OUT / "images" / "val").iterdir()))
    print(f"classes {len(names)}; images per source {counts}; train {tr}, val {va}")


if __name__ == "__main__":
    main()
