"""Speed, acceleration, fleeing direction from track history."""

from typing import List, Tuple
import numpy as np

from sentinel.utils.tracking.track_state import PersonTrack


class MotionAnalyzer:
    def update_track_metrics(self, track: PersonTrack, frame_wh: Tuple[int, int]) -> PersonTrack:
        hist = track.history
        if len(hist) < 2:
            return track

        x0, y0, t0 = hist[0]
        x1, y1, t1 = hist[-1]
        dt = max(t1 - t0, 0.01)
        track.speed_px_s = float(np.hypot(x1 - x0, y1 - y0) / dt)

        if len(hist) >= 3:
            xm, ym, tm = hist[-2]
            dt2 = max(t1 - tm, 0.01)
            v1 = np.hypot(x1 - xm, y1 - ym) / dt2
            v0 = track.speed_px_s
            track.acceleration = abs(v1 - v0) / max(dt, 0.01)

        track.dwell_time_s = t1 - track.first_seen
        return track

    def is_fleeing(
        self,
        track: PersonTrack,
        frame_wh: Tuple[int, int],
        min_speed: float = 80.0,
    ) -> bool:
        """Moving fast away from frame center (exit / escape)."""
        if track.speed_px_s < min_speed or len(track.history) < 3:
            return False
        fw, fh = frame_wh
        cx_frame, cy_frame = fw / 2, fh / 2
        tx, ty = track.center
        # Recent displacement vector
        x0, y0, _ = track.history[-3]
        x1, y1, _ = track.history[-1]
        dx, dy = x1 - x0, y1 - y0
        # Vector from person to frame center (inward); fleeing = moving opposite
        to_center = np.array([cx_frame - tx, cy_frame - ty])
        motion = np.array([dx, dy])
        if np.linalg.norm(motion) < 1 or np.linalg.norm(to_center) < 1:
            return False
        # Negative dot => moving away from center
        return float(np.dot(motion, to_center)) < -0.3 * np.linalg.norm(motion) * np.linalg.norm(to_center)

    def is_panic_motion(self, track: PersonTrack, accel_threshold: float = 200.0) -> bool:
        return track.acceleration >= accel_threshold and track.speed_px_s >= 60.0
