#!/usr/bin/env python3
"""Demo: tiered pipeline on webcam or image (PC)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import cv2
from sentinel.inference.threat_analyzer import ThreatAnalyzer
from sentinel.utils.config import PipelineTier


def main():
    analyzer = ThreatAnalyzer()
    for name in ("running", "loitering", "crowd", "human_tracking"):
        analyzer.enable(name)
    analyzer.config.pipeline.max_tier = PipelineTier.BEHAVIORAL

    cap = cv2.VideoCapture(0)
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        out = analyzer.analyze(rgb, person_confirmed=True, ultrasonic_triggered=False)
        print(out["threat_label"], out.get("tracking"), out.get("servo_target"))
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    cap.release()


if __name__ == "__main__":
    main()
