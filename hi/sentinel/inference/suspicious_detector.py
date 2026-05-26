"""
Legacy suspicious YOLO module.
Prefer dedicated modules: running, loitering, crowd, following (see inference/behavior/).
"""

from collections import deque
from typing import Deque, List, Optional, Tuple
import time
import numpy as np

from sentinel.inference.base_detector import BaseDetector
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel


class SuspiciousActivityDetector(BaseDetector):
    module_name = "suspicious"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._positions: Deque[Tuple[float, float, float]] = deque(maxlen=30)
        self._zone_intrusion = False  # set via configure_zone()

    def model_path(self):
        return self.config.models.suspicious

    def class_names(self) -> List[str]:
        return [
            "person_running",
            "person_loitering",
            "intrusion_zone",
            "unusual_pose",
        ]

    def configure_zone(self, polygon_norm: Optional[List[Tuple[float, float]]] = None):
        """Normalized 0-1 polygon for intrusion ROI (future)."""
        self._intrusion_polygon = polygon_norm

    def detect_with_temporal(self, frame: np.ndarray) -> List[DetectionEvent]:
        events = self.detect(frame)
        if events:
            return events

        # Temporal heuristics when YOLO has no fine-tuned weights yet
        temporal = self._analyze_motion(frame)
        return temporal

    def _analyze_motion(self, frame: np.ndarray) -> List[DetectionEvent]:
        """Use person bbox from enabled person model or COCO class 0."""
        self.load()
        if self._model is None:
            return []

        results = self._model(
            frame,
            imgsz=self.config.inference.imgsz,
            classes=[0],
            conf=0.4,
            verbose=False,
        )
        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return []

        box = boxes[0]
        xyxy = box.xyxy[0].cpu().numpy()
        cx = (xyxy[0] + xyxy[2]) / 2
        cy = (xyxy[1] + xyxy[3]) / 2
        now = time.time()
        self._positions.append((cx, cy, now))

        if len(self._positions) < 10:
            return []

        # Speed: pixels per second
        x0, y0, t0 = self._positions[0]
        x1, y1, t1 = self._positions[-1]
        dt = max(t1 - t0, 0.01)
        speed = np.hypot(x1 - x0, y1 - y0) / dt

        events = []
        if speed > 120:  # tune for your resolution
            events.append(
                self.scorer.score("suspicious", "running", 0.7, ThreatLevel.MEDIUM)
            )
        elif speed < 15 and dt > 8:
            events.append(
                self.scorer.score("suspicious", "loitering", 0.6, ThreatLevel.MEDIUM)
            )
        return events
