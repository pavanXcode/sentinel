#!/usr/bin/env python3
"""
Optional YOLO fine-tune for crowd-specific classes.
Default crowd module uses tracking only (no weights required).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent))

from sentinel.training.shared_train import train_yolo, export_for_pi


def main():
    data = Path(__file__).parent / "dataset.yaml"
    if not data.exists():
        print("Copy dataset.yaml.example -> dataset.yaml (optional module).")
        sys.exit(1)

    train_yolo(
        data_yaml=str(data),
        model="yolov8n.pt",
        epochs=80,
        imgsz=640,
        batch=16,
        name="crowd_detection",
    )

    best = ROOT / "runs" / "crowd_detection" / "weights" / "best.pt"
    if best.exists():
        dest = ROOT / "models" / "crowd" / "best.pt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy(best, dest)
        export_for_pi(str(dest), imgsz=160)


if __name__ == "__main__":
    main()
