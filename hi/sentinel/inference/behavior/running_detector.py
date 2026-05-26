"""Running, panic motion, fleeing — from track kinematics."""

from typing import List

from sentinel.inference.behavior.base_behavior import BaseBehaviorModule
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel
from sentinel.utils.tracking.track_state import TrackingSnapshot
from sentinel.utils.tracking.motion_analyzer import MotionAnalyzer


class RunningDetector(BaseBehaviorModule):
    module_name = "running"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.motion = MotionAnalyzer()

    def analyze(self, snapshot: TrackingSnapshot) -> List[DetectionEvent]:
        if not self.enabled:
            return []

        cfg = self.config.behavior
        events: List[DetectionEvent] = []
        panic_count = 0
        flee_count = 0

        for track in snapshot.tracks.values():
            if track.speed_px_s >= cfg.run_speed_threshold:
                conf = min(0.95, 0.55 + track.speed_px_s / 400.0)
                events.append(
                    self.scorer.score("running", "fast_movement", conf, ThreatLevel.MEDIUM)
                )

            if self.motion.is_panic_motion(track, cfg.panic_accel_threshold):
                panic_count += 1
                events.append(
                    self.scorer.score("running", "panic_movement", 0.78, ThreatLevel.HIGH)
                )

            if self.motion.is_fleeing(track, snapshot.frame_size, cfg.flee_speed_threshold):
                flee_count += 1
                events.append(
                    self.scorer.score("running", "fleeing", 0.75, ThreatLevel.HIGH)
                )

        if panic_count >= cfg.panic_min_people:
            events.append(
                self.scorer.score("running", "mass_panic", 0.85, ThreatLevel.CRITICAL)
            )

        return events
