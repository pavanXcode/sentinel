#!/usr/bin/env python3
"""Train fire and smoke detection."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent))

from sentinel.training.shared_train import train_yolo, export_for_pi


def main():
    data = Path(__file__).parent / "dataset.yaml"
    if not data.exists():
        print("Copy dataset.yaml.example -> dataset.yaml")
        sys.exit(1)

    train_yolo(
        data_yaml=str(data),
        model="yolov8n.pt",
        epochs=120,
        imgsz=640,
        batch=16,
        name="fire_detection",
    )

    best = ROOT / "runs" / "fire_detection" / "weights" / "best.pt"
    if best.exists():
        dest = ROOT / "models" / "fire" / "best.pt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy(best, dest)
        export_for_pi(str(dest), imgsz=160)


if __name__ == "__main__":
    main()
