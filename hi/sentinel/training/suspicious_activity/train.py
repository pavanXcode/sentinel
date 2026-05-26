#!/usr/bin/env python3
"""
Suspicious activity via YOLO behavior classes + post-processing.
Classes map to loitering, running, intrusion, unusual movement proxies.
"""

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
        epochs=100,
        imgsz=640,
        batch=16,
        name="suspicious_activity",
    )

    best = ROOT / "runs" / "suspicious_activity" / "weights" / "best.pt"
    if best.exists():
        dest = ROOT / "models" / "suspicious" / "best.pt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy(best, dest)
        export_for_pi(str(dest), imgsz=160)


if __name__ == "__main__":
    main()
