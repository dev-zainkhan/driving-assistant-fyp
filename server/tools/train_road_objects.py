"""Fine-tune YOLOv8n on our road objects dataset (potholes, speed breakers, road signs).

Run (after build_road_objects_dataset.py):
    .venv\\Scripts\\python.exe server\\tools\\train_road_objects.py [--epochs 60] [--batch 16]
The best weights are copied to server/weights/road_objects.pt, which the server loads.
On the GTX 1070 one epoch of ~9,000 pictures takes a few minutes.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "datasets" / "road_objects" / "data.yaml"
WEIGHTS = ROOT / "server" / "weights"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--workers", type=int, default=2)  # each helper loads its own PyTorch (~1.5 GB); more ran out of memory
    # The GPU waits for the CPU to open and resize pictures (many are PNG). "disk" saves each
    # picture once, ready to use, next to the original (about 8 GB), so later rounds are faster.
    ap.add_argument("--cache", default="disk", choices=["disk", "ram", "none"])
    a = ap.parse_args()

    from ultralytics import YOLO

    model = YOLO(str(WEIGHTS / "yolov8n.pt"))  # start from the COCO-trained model (transfer learning)
    model.train(
        data=str(DATA), epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, device=0, workers=a.workers,
        patience=15, project=str(ROOT / "runs"), name="road_objects", exist_ok=True, plots=True,
        cos_lr=True, close_mosaic=10, amp=False,  # Pascal GPU: mixed precision does not help
        cache=False if a.cache == "none" else a.cache,
    )
    best = ROOT / "runs" / "road_objects" / "weights" / "best.pt"
    shutil.copy2(best, WEIGHTS / "road_objects.pt")
    metrics = YOLO(str(best)).val(data=str(DATA), device=0, workers=a.workers, plots=False)
    print(f"TRAINING DONE: mAP50 {metrics.box.map50:.3f}, mAP50-95 {metrics.box.map:.3f} -> {WEIGHTS / 'road_objects.pt'}")


if __name__ == "__main__":
    main()
