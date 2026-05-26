"""Crowd: multiple people, unusual gathering, density."""

from typing import List

from sentinel.inference.behavior.base_behavior import BaseBehaviorModule
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel
from sentinel.utils.tracking.track_state import TrackingSnapshot


class CrowdDetector(BaseBehaviorModule):
    module_name = "crowd"

    def analyze(self, snapshot: TrackingSnapshot) -> List[DetectionEvent]:
        if not self.enabled:
            return []

        cfg = self.config.behavior
        n = snapshot.person_count
        events: List[DetectionEvent] = []

        if n >= cfg.crowd_min_people:
            conf = min(0.95, 0.5 + 0.1 * n)
            events.append(
                self.scorer.score("crowd", "multiple_people", conf, ThreatLevel.MEDIUM)
            )

        if snapshot.crowd_density >= cfg.crowd_density_threshold:
            events.append(
                self.scorer.score(
                    "crowd",
                    "high_density",
                    min(0.9, snapshot.crowd_density * 2),
                    ThreatLevel.MEDIUM,
                )
            )

        # Unusual gathering: many people, low average movement (clustered)
        if n >= cfg.crowd_gathering_min and snapshot.avg_speed < cfg.crowd_gathering_max_speed:
            events.append(
                self.scorer.score(
                    "crowd",
                    "unusual_gathering",
                    0.72,
                    ThreatLevel.HIGH,
                )
            )

        return events
