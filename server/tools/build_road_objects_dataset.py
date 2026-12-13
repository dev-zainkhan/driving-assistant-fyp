"""Join the downloaded datasets into one YOLO dataset for our own "road objects" model.

Classes: pothole, speed_breaker, then the 63 road sign classes of StreetSignSet, then rickshaw
(id 65, 2026-12-09: only in our own checked pk_frames labels; no public dataset has it).
Sources (all CC BY 4.0 unless noted, downloaded into datasets/):
  potholes/        Ryukijano/Pothole-detection-Yolov8 (Roboflow export, YOLO)
  potholes2/       keremberke/pothole-segmentation (COCO json: boxes used)
  speed_breakers/  Aditya2302/speed-breaker-rumbler-dataset (YOLO, Indian roads, day + night)
  road_signs/      AlessandroFerrante/StreetSignSet (YOLO, 63 classes)

Our own Pakistani frames (2026-12-09, optional): pk_frames/ from extract_frames.py, only pictures
whose CHECKED label is in pk_frames/labels_checked/{train,val}. pk_frames test pictures are never
copied: they are the honest test set (eval_map.py).

After joining:
  - val pictures that are the same as (or nearly the same as) a train picture are dropped, and
    train/val pictures nearly the same as a Pakistani test picture too (difference hash);
  - train pictures with a pothole are copied --pothole-repeat times in all (few potholes);
  - classes with fewer than --few train pictures are listed in few_images.txt (kept, not removed);
  - every source's LICENSE.txt is collected into SOURCES.txt.

Run: .venv\\Scripts\\python.exe server\\tools\\build_road_objects_dataset.py [--pothole-repeat 2] [--few 50]
Output: datasets/road_objects/{images,labels}/{train,val}, data.yaml, few_images.txt, SOURCES.txt
"""
from __future__ import annotations

import argparse
import collections
import json
import shutil
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_frames import dhash  # noqa: E402

ROOT = Path(__file__).resolve().parents[2] / "datasets"
OUT = ROOT / "road_objects"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def sign_names() -> list[str]:
    """The road sign class names of the downloaded sign dataset."""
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


def copy_pk(pk: Path, split: str) -> int:
    """Our own frames with a checked label (labels_checked/<split>). Never called for "test"."""
    assert split in ("train", "val")
    imgs, labs = pk / "images" / split, pk / "labels_checked" / split
    if not (imgs.is_dir() and labs.is_dir()):
        return 0
    n = 0
    for img in sorted(imgs.iterdir()):
        lab = labs / (img.stem + ".txt")
        if img.suffix.lower() not in IMG_EXT or not lab.exists():
            continue  # not checked yet
        shutil.copy2(img, OUT / "images" / split / ("pk_" + img.name))
        shutil.copy2(lab, OUT / "labels" / split / ("pk_" + img.stem + ".txt"))
        n += 1
    return n


def file_hash(p: Path) -> int | None:
    """A picture's fingerprint (to drop near-duplicates)."""
    a = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_4)
    return None if a is None else dhash(a)


def near_any(h: int, pool: np.ndarray, max_bits: int) -> bool:
    """Is this picture almost the same as one already taken?"""
    if h is None or not len(pool):
        return False
    x = np.bitwise_xor(pool, np.uint64(h))
    bits = np.unpackbits(x.view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)
    return bool(bits.min() <= max_bits)


def remove(split: str, stem_path: Path) -> None:
    """Remove a picture and its labels from the dataset."""
    stem_path.unlink()
    lab = OUT / "labels" / split / (stem_path.stem + ".txt")
    if lab.exists():
        lab.unlink()


def drop_near_duplicates(pk_test: Path, max_bits: int) -> dict[str, int]:
    """Drop val pictures nearly the same as a train picture, and any picture nearly the same as a
    Pakistani test picture. Returns how many were dropped, per reason."""
    pics = {s: [p for p in (OUT / "images" / s).iterdir() if p.suffix.lower() in IMG_EXT] for s in ("train", "val")}
    hashes = {s: {p: file_hash(p) for p in v} for s, v in pics.items()}
    test = [file_hash(p) for p in (pk_test.iterdir() if pk_test.is_dir() else []) if p.suffix.lower() in IMG_EXT]
    test_pool = np.array([h for h in test if h is not None], dtype=np.uint64)
    dropped = collections.Counter()
    for s in ("train", "val"):
        for p, h in hashes[s].items():
            if near_any(h, test_pool, max_bits):
                remove(s, p)
                dropped[f"{s}: same as a Pakistani test picture"] += 1
    train_pool = np.array([h for p, h in hashes["train"].items() if h is not None and p.exists()], dtype=np.uint64)
    for p, h in hashes["val"].items():
        if p.exists() and near_any(h, train_pool, max_bits):
            remove("val", p)
            dropped[f"val: same as a train picture ({p.stem.rsplit('_', 1)[0]})"] += 1
    return dict(dropped)


def label_classes(lab: Path) -> set[int]:
    """The classes labelled in a picture."""
    if not lab.exists():
        return set()
    return {int(float(r.split()[0])) for r in lab.read_text(encoding="utf-8").splitlines() if r.strip()}


def repeat_class(cls: int, times: int) -> int:
    """Copy train pictures that contain `cls` so each is there `times` times in all."""
    n = 0
    for img in sorted((OUT / "images" / "train").iterdir()):
        if img.suffix.lower() not in IMG_EXT or "_rep" in img.stem:
            continue
        lab = OUT / "labels" / "train" / (img.stem + ".txt")
        if cls not in label_classes(lab):
            continue
        for k in range(2, times + 1):
            shutil.copy2(img, img.with_name(f"{img.stem}_rep{k}{img.suffix}"))
            shutil.copy2(lab, lab.with_name(f"{img.stem}_rep{k}.txt"))
            n += 1
    return n


def class_counts(split: str) -> collections.Counter:
    """How many boxes of each class a split has."""
    c = collections.Counter()
    for lab in (OUT / "labels" / split).glob("*.txt"):
        c.update(label_classes(lab))
    return c


def main() -> None:
    """Build the training dataset from the free datasets and our checked Pakistani pictures."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--pothole-repeat", type=int, default=2, help="each train picture with a pothole this many times")
    ap.add_argument("--few", type=int, default=50, help="classes with fewer train pictures are listed in few_images.txt")
    ap.add_argument("--same-bits", type=int, default=4, help="pictures this close (difference hash) count as the same")
    a = ap.parse_args()
    if OUT.exists():
        shutil.rmtree(OUT)
    for split in ("train", "val"):
        (OUT / "images" / split).mkdir(parents=True)
        (OUT / "labels" / split).mkdir(parents=True)

    signs = sign_names()
    # rickshaw (2026-12-09) is last, so no old class id changes; only our own pk_frames have it
    names = ["pothole", "speed_breaker"] + signs + ["rickshaw"]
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
    pk = ROOT / "pk_frames"
    counts["pk_frames"] = sum(copy_pk(pk, s) for s in ("train", "val"))

    dropped = drop_near_duplicates(pk / "images" / "test", a.same_bits)
    counts["pothole_repeats"] = repeat_class(0, a.pothole_repeat) if a.pothole_repeat > 1 else 0

    tr_c, va_c = class_counts("train"), class_counts("val")
    few = sorted((tr_c[i], names[i]) for i in range(len(names)) if tr_c[i] < a.few)
    with (OUT / "few_images.txt").open("w", encoding="utf-8") as f:
        f.write(f"# classes with fewer than {a.few} train pictures (kept; watch their mAP)\n# class train val\n")
        for n, name in few:
            f.write(f"{name} {n} {va_c[names.index(name)]}\n")
    with (OUT / "SOURCES.txt").open("w", encoding="utf-8") as f:
        for lic in sorted(ROOT.glob("*/LICENSE.txt")):
            f.write(f"==== {lic.parent.name} ====\n{lic.read_text(encoding='utf-8')}\n")

    (OUT / "data.yaml").write_text(
        yaml.safe_dump({"path": str(OUT).replace("\\", "/"), "train": "images/train", "val": "images/val",
                        "nc": len(names), "names": names}, sort_keys=False),
        encoding="utf-8",
    )
    tr = sum(1 for p in (OUT / "images" / "train").iterdir() if p.suffix.lower() in IMG_EXT)
    va = sum(1 for p in (OUT / "images" / "val").iterdir() if p.suffix.lower() in IMG_EXT)
    print(f"classes {len(names)}; images per source {counts}; train {tr}, val {va}")
    print(f"dropped near-duplicates: {dropped or 'none'}")
    print(f"pothole pictures: train {tr_c[0]}, val {va_c[0]}; speed_breaker: train {tr_c[1]}, val {va_c[1]}")
    print(f"classes with fewer than {a.few} train pictures ({len(few)}, kept): "
          + ", ".join(f"{name} {n}" for n, name in few))


if __name__ == "__main__":
    main()
