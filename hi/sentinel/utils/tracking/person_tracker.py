"""
Single YOLO track() pass per frame — shared by all behavioral modules.
Uses Ultralytics ByteTrack (persist=True) for person ID tracking.
"""

import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

from sentinel.utils.config import SentinelConfig
from sentinel.utils.model_loader import load_yolo_model
from sentinel.utils.tracking.track_state import PersonTrack, TrackingSnapshot
from sentinel.utils.tracking.motion_analyzer import MotionAnalyzer


class PersonTracker:
    """
    One inference call updates all track IDs, speeds, dwell times.
    Pi optimization: only run when behavioral or human_tracking enabled.
    """

    def __init__(self, config: SentinelConfig):
        self.config = config
        self.motion = MotionAnalyzer()
        self._model = None
        self._history_len = config.behavior.history_frames

    @property
    def model_path(self) -> Path:
        return self.config.models.person

    def _load(self):
        if self._model is None:
            if not self.model_path.exists():
                # Fallback: download/use nano on first train deploy
                from ultralytics import YOLO
                self._model = YOLO("yolov8n.pt")
            else:
                self._model = load_yolo_model(self.model_path)

    def update(self, frame: np.ndarray) -> TrackingSnapshot:
        self._load()
        h, w = frame.shape[:2]
        now = time.time()

        results = self._model.track(
            frame,
            persist=True,
            imgsz=self.config.inference.imgsz,
            classes=[0],
            conf=self.config.confidence.person_baseline,
            verbose=False,
            device=self.config.inference.device,
            tracker=self.config.behavior.tracker_type,
        )

        tracks: Dict[int, PersonTrack] = {}
        r = results[0]
        boxes = r.boxes

        if boxes is not None and len(boxes) > 0 and boxes.id is not None:
            for i in range(len(boxes)):
                tid = int(boxes.id[i].item())
                xyxy = tuple(boxes.xyxy[i].cpu().numpy().tolist())
                conf = float(boxes.conf[i].item())
                cx = (xyxy[0] + xyxy[2]) / 2
                cy = (xyxy[1] + xyxy[3]) / 2

                if tid in tracks:
                    pt = tracks[tid]
                else:
                    pt = PersonTrack(
                        track_id=tid,
                        bbox=xyxy,
                        confidence=conf,
                        center=(cx, cy),
                        first_seen=now,
                    )
                pt.bbox = xyxy
                pt.confidence = conf
                pt.center = (cx, cy)
                pt.last_seen = now
                pt.history.append((cx, cy, now))
                if len(pt.history) > self._history_len:
                    pt.history = pt.history[-self._history_len :]
                self.motion.update_track_metrics(pt, (w, h))
                tracks[tid] = pt

        total_area = w * h
        density = 0.0
        speeds = [t.speed_px_s for t in tracks.values()]
        if tracks and total_area > 0:
            density = sum(t.area for t in tracks.values()) / total_area

        return TrackingSnapshot(
            tracks=tracks,
            frame_size=(w, h),
            person_count=len(tracks),
            timestamp=now,
            crowd_density=density,
            avg_speed=float(np.mean(speeds)) if speeds else 0.0,
            max_speed=float(max(speeds)) if speeds else 0.0,
        )
