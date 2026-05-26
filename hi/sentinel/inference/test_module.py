#!/usr/bin/env python3
"""
Test a single module on images or webcam (PC or Pi).

  python -m sentinel.inference.test_module --module weapon --source test.jpg
  python -m sentinel.inference.test_module --module fire --source 0
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

import cv2
from sentinel.utils.config import SentinelConfig
from sentinel.inference.threat_analyzer import ThreatAnalyzer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--module",
        required=True,
        choices=[
            "weapon", "fight", "fire", "mask", "suspicious",
            "crowd", "running", "loitering", "following", "human_tracking",
        ],
    )
    parser.add_argument("--source", default="0", help="image path or 0 for webcam")
    parser.add_argument("--imgsz", type=int, default=160)
    args = parser.parse_args()

    cfg = SentinelConfig()
    cfg.inference.imgsz = args.imgsz
    cfg.enabled_modules[args.module] = True
    analyzer = ThreatAnalyzer(cfg)

    source = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(source)
    if not cap.isOpened() and not Path(str(source)).exists():
        print("Cannot open source:", args.source)
        sys.exit(1)

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        out = analyzer.analyze(
            frame_rgb, person_confirmed=True, ultrasonic_triggered=True
        )
        print(out["threat_label"], out.get("tracking"), out.get("servo_target"), out["events"])
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()


if __name__ == "__main__":
    main()
