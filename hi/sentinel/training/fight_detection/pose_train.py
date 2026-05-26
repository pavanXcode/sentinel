#!/usr/bin/env python3
"""
Optional: Fine-tune YOLOv8-pose for human keypoints, then use
inference/fight_detector.py heuristic rules (arm velocity, overlap).

Train on COCO-person + your fight clips with pose labels if available.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent))

from sentinel.training.shared_train import train_yolo


def main():
    data = Path(__file__).parent / "pose_dataset.yaml"
    if not data.exists():
        print("Create pose_dataset.yaml for pose task or use train.py (bbox fight).")
        sys.exit(1)

    train_yolo(
        data_yaml=str(data),
        model="yolov8n-pose.pt",
        epochs=80,
        imgsz=640,
        batch=8,
        name="fight_pose",
    )

    best = ROOT / "runs" / "fight_pose" / "weights" / "best.pt"
    if best.exists():
        dest = ROOT / "models" / "fight" / "yolov8n-pose.pt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy(best, dest)
        print(f"Pose weights -> {dest}")


if __name__ == "__main__":
    main()
