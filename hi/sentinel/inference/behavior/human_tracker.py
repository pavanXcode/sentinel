"""
Human tracking for servo follow — selects primary target from tracks.
Returns servo angle suggestion; does not drive GPIO (see servo_follow.py).
"""

from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np

from sentinel.utils.config import SentinelConfig
from sentinel.utils.tracking.track_state import TrackingSnapshot, PersonTrack


@dataclass
class ServoTarget:
    track_id: int
    center_x: float
    center_y: float
    servo_angle: float
    confidence: float


class HumanTrackerController:
    module_name = "human_tracking"

    def __init__(self, config: SentinelConfig):
        self.config = config
        self._locked_id: Optional[int] = None

    @property
    def enabled(self) -> bool:
        return self.config.enabled_modules.get(self.module_name, False)

    def select_target(
        self,
        snapshot: TrackingSnapshot,
        prefer_track_id: Optional[int] = None,
    ) -> Optional[ServoTarget]:
        if not self.enabled or not snapshot.tracks:
            return None

        cfg = self.config.behavior
        fw, _ = snapshot.frame_size
        track = self._pick_track(snapshot, prefer_track_id, fw, cfg)
        if track is None:
            return None

        angle = self._center_to_servo(track.center[0], fw, cfg.servo_min, cfg.servo_max)
        return ServoTarget(
            track_id=track.track_id,
            center_x=track.center[0],
            center_y=track.center[1],
            servo_angle=angle,
            confidence=track.confidence,
        )

    def _pick_track(
        self,
        snapshot: TrackingSnapshot,
        prefer_id: Optional[int],
        frame_w: float,
        cfg,
    ) -> Optional[PersonTrack]:
        tracks = snapshot.tracks

        if prefer_id is not None and prefer_id in tracks:
            self._locked_id = prefer_id
            return tracks[prefer_id]

        if self._locked_id is not None and self._locked_id in tracks:
            return tracks[self._locked_id]

        # Closest to horizontal center (pan servo)
        cx_frame = frame_w / 2
        best = min(
            tracks.values(),
            key=lambda t: abs(t.center[0] - cx_frame),
        )
        self._locked_id = best.track_id
        return best

    def _center_to_servo(
        self,
        cx: float,
        frame_w: float,
        servo_min: float,
        servo_max: float,
    ) -> float:
        # Map pixel x to servo angle (linear)
        norm = (cx / frame_w) * 2.0 - 1.0  # -1 left, +1 right
        angle = norm * servo_max
        return float(max(servo_min, min(servo_max, angle)))

    def release_lock(self):
        self._locked_id = None
