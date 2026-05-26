#!/usr/bin/env python3
"""Train weapon detection: guns, pistols, rifles, knives."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent))

from sentinel.training.shared_train import train_yolo, export_for_pi

DATA_YAML = Path(__file__).parent / "dataset.yaml.example"
# Copy to dataset.yaml and edit paths after labeling


def main():
    data = Path(__file__).parent / "dataset.yaml"
    if not data.exists():
        print("Copy dataset.yaml.example -> dataset.yaml and set paths.")
        sys.exit(1)

    # yolov8n: best speed/accuracy tradeoff on Pi
    train_yolo(
        data_yaml=str(data),
        model="yolov8n.pt",
        epochs=150,
        imgsz=640,
        batch=16,
        name="weapon_detection",
        device="0",
    )

    best = ROOT / "runs" / "weapon_detection" / "weights" / "best.pt"
    if best.exists():
        dest = ROOT / "models" / "weapon" / "best.pt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy(best, dest)
        print(f"Copied weights to {dest}")
        export_for_pi(str(dest), imgsz=160)


if __name__ == "__main__":
    main()
