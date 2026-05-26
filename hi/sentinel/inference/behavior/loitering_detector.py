"""Loitering: long dwell time + low speed in scene."""

from typing import List

from sentinel.inference.behavior.base_behavior import BaseBehaviorModule
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel
from sentinel.utils.tracking.track_state import TrackingSnapshot


class LoiteringDetector(BaseBehaviorModule):
    module_name = "loitering"

    def analyze(self, snapshot: TrackingSnapshot) -> List[DetectionEvent]:
        if not self.enabled:
            return []

        cfg = self.config.behavior
        events: List[DetectionEvent] = []

        for track in snapshot.tracks.values():
            if (
                track.dwell_time_s >= cfg.loiter_time_seconds
                and track.speed_px_s <= cfg.loiter_max_speed
            ):
                conf = min(0.92, 0.5 + track.dwell_time_s / 120.0)
                events.append(
                    self.scorer.score(
                        "loitering",
                        "suspicious_waiting",
                        conf,
                        ThreatLevel.MEDIUM,
                    )
                )

        return events
