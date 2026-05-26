"""
Record MP4 clips when suspicious activity is detected during servo sweep.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

log = logging.getLogger("sentinel.recorder")

# Threat levels that mean "suspicious" (not plain person)
SUSPICIOUS_LEVELS = frozenset({"MEDIUM", "HIGH", "CRITICAL", "EMERGENCY"})

# Event labels that trigger recording even at LOW if present
SUSPICIOUS_LABELS = frozenset({
    "fast_movement",
    "panic_movement",
    "fleeing",
    "mass_panic",
    "suspicious_waiting",
    "person_following",
    "unusual_gathering",
    "multiple_people",
    "high_density",
    "fight",
    "punch",
    "kick",
    "gun",
    "pistol",
    "rifle",
    "knife",
    "masked_face",
    "balaclava",
})


def is_suspicious(analysis: Dict[str, Any], record_on_person_only: bool = False) -> bool:
    """
    True if we should start/continue incident recording.
    Plain person (LOW, no events) = not suspicious unless record_on_person_only.
    """
    if record_on_person_only:
        return analysis.get("threat_label", "CLEAR") not in ("CLEAR",)

    threat = analysis.get("threat_label", "CLEAR")
    if threat in SUSPICIOUS_LEVELS:
        return True

    if analysis.get("should_record"):
        return True

    for ev in analysis.get("events") or []:
        label = (ev.get("label") or "").lower()
        if label in SUSPICIOUS_LABELS:
            return True
        if ev.get("threat") in SUSPICIOUS_LEVELS:
            return True

    return False


class SuspiciousRecorder:
    """OpenCV MP4 writer — runs on main thread (capture_array is not thread-safe)."""

    def __init__(
        self,
        output_dir: str | Path = "/home/pi/sentinel_recordings",
        fps: float = 10.0,
        max_seconds: float = 120.0,
        width: int = 640,
        height: int = 480,
    ):
        self.output_dir = Path(output_dir)
        self.fps = fps
        self.max_seconds = max_seconds
        self.width = width
        self.height = height
        self.recording = False
        self._writer: Optional[cv2.VideoWriter] = None
        self._path: Optional[Path] = None
        self._start_time = 0.0
        self._frames_written = 0
        self._meta: Dict[str, Any] = {}

    @property
    def current_path(self) -> Optional[Path]:
        return self._path

    def start(
        self,
        threat: str,
        detail: str,
        servo_angle: float,
        dist_cm: float,
    ) -> Path:
        if self.recording:
            return self._path  # type: ignore

        self.output_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._path = self.output_dir / f"SUSPECT_{ts}_a{int(servo_angle)}_d{int(dist_cm)}.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(
            str(self._path),
            fourcc,
            self.fps,
            (self.width, self.height),
        )
        if not self._writer.isOpened():
            log.error("Failed to open VideoWriter: %s", self._path)
            self._writer = None
            self._path = None
            return Path()

        self.recording = True
        self._start_time = time.time()
        self._frames_written = 0
        self._meta = {
            "threat": threat,
            "detail": detail,
            "servo_angle": servo_angle,
            "distance_cm": dist_cm,
        }
        log.warning("RECORDING STARTED -> %s", self._path)
        return self._path

    def write_frame(self, frame_rgb: np.ndarray) -> None:
        if not self.recording or self._writer is None:
            return

        img = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
        if img.shape[1] != self.width or img.shape[0] != self.height:
            img = cv2.resize(img, (self.width, self.height))

        self._writer.write(img)
        self._frames_written += 1

        elapsed = time.time() - self._start_time
        if elapsed >= self.max_seconds:
            log.info("Max recording duration reached (%.0fs)", self.max_seconds)
            self.stop()

    def stop(self) -> Optional[Path]:
        if not self.recording:
            return None

        path = self._path
        if self._writer is not None:
            self._writer.release()
            self._writer = None

        self.recording = False
        duration = time.time() - self._start_time
        log.warning(
            "RECORDING STOPPED: %s (%d frames, %.1fs)",
            path,
            self._frames_written,
            duration,
        )
        self._path = None
        return path
