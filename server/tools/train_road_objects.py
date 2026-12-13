"""Fine-tune YOLOv8n on our road objects dataset (potholes, speed breakers, road signs).

Run (after build_road_objects_dataset.py):
    .venv\\Scripts\\python.exe server\\tools\\train_road_objects.py [--epochs 80] [--batch 16]
The best weights are copied to server/weights/road_objects.pt, which the server loads.
On the GTX 1070 one epoch of ~9,000 pictures takes a few minutes.
Classes with few train pictures (few_images.txt, from the build script) are listed before training
and their own mAP50 after it, so a weak class is not hidden by the average.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "datasets" / "road_objects" / "data.yaml"
WEIGHTS = ROOT / "server" / "weights"


def main() -> None:
    """Fine-tune YOLOv8n on our road objects dataset."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--patience", type=int, default=20)
    ap.add_argument("--hsv-v", type=float, default=0.5, help="brightness change in augmentation (0.4 before; more night-like pictures)")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--workers", type=int, default=2)  # each helper loads its own PyTorch (~1.5 GB); more ran out of memory
    # The GPU waits for the CPU to open and resize pictures (many are PNG). "disk" saves each
    # picture once, ready to use, next to the original (about 8 GB), so later rounds are faster.
    ap.add_argument("--cache", default="disk", choices=["disk", "ram", "none"])
    a = ap.parse_args()

    from ultralytics import YOLO

    few_file = DATA.parent / "few_images.txt"
    few = [ln.split()[0] for ln in few_file.read_text(encoding="utf-8").splitlines()
           if ln.strip() and not ln.startswith("#")] if few_file.exists() else []
    if few:
        print("Classes with few train pictures (kept in training; check their mAP50 at the end):")
        for ln in few_file.read_text(encoding="utf-8").splitlines():
            print("  " + ln)

    model = YOLO(str(WEIGHTS / "yolov8n.pt"))  # start from the COCO-trained model (transfer learning)
    model.train(
        data=str(DATA), epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, device=0, workers=a.workers,
        patience=a.patience, hsv_v=a.hsv_v, project=str(ROOT / "runs"), name="road_objects", exist_ok=True, plots=True,
        cos_lr=True, close_mosaic=10, amp=False,  # Pascal GPU: mixed precision does not help
        cache=False if a.cache == "none" else a.cache,
    )
    best = ROOT / "runs" / "road_objects" / "weights" / "best.pt"
    shutil.copy2(best, WEIGHTS / "road_objects.pt")
    metrics = YOLO(str(best)).val(data=str(DATA), device=0, workers=a.workers, plots=False)
    print(f"TRAINING DONE: mAP50 {metrics.box.map50:.3f}, mAP50-95 {metrics.box.map:.3f} -> {WEIGHTS / 'road_objects.pt'}")
    names = metrics.names
    ap50 = {names[int(c)]: float(metrics.box.ap50[i]) for i, c in enumerate(metrics.ap_class_index)}
    for title, group in (("pothole / speed_breaker", ["pothole", "speed_breaker"]), ("classes with few pictures", few)):
        print(f"mAP50, {title}: " + ", ".join(f"{n} {ap50[n]:.3f}" if n in ap50 else f"{n} -" for n in group))


if __name__ == "__main__":
    main()
