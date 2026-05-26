"""
Following: one person tailing another — distance shrinking + aligned velocity.
Requires >= 2 tracked IDs (no extra model).
"""

from typing import List, Optional
import numpy as np

from sentinel.inference.behavior.base_behavior import BaseBehaviorModule
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel
from sentinel.utils.tracking.track_state import TrackingSnapshot


class FollowingDetector(BaseBehaviorModule):
    module_name = "following"

    def analyze(self, snapshot: TrackingSnapshot) -> List[DetectionEvent]:
        if not self.enabled or snapshot.person_count < 2:
            return []

        cfg = self.config.behavior
        events: List[DetectionEvent] = []
        ids = list(snapshot.tracks.keys())

        for i, id_a in enumerate(ids):
            for id_b in ids[i + 1 :]:
                ev = self._pair_following(
                    snapshot.tracks[id_a],
                    snapshot.tracks[id_b],
                    cfg.following_distance_px,
                    cfg.following_frames,
                )
                if ev:
                    events.append(ev)

        return events

    def _pair_following(self, a, b, max_dist: float, min_frames: int) -> Optional[DetectionEvent]:
        if len(a.history) < min_frames or len(b.history) < min_frames:
            return None

        # Determine follower/followed by who is behind (smaller y in image = often further)
        ca, cb = np.array(a.center), np.array(b.center)
        dist_now = np.linalg.norm(ca - cb)
        if dist_now > max_dist * 2:
            return None

        ha = np.array(a.history[-min_frames:])
        hb = np.array(b.history[-min_frames:])
        dists = [np.linalg.norm(ha[i, :2] - hb[i, :2]) for i in range(min_frames)]
        if dists[-1] >= dists[0]:
            return None  # not closing

        # Velocity alignment
        va = ha[-1, :2] - ha[0, :2]
        vb = hb[-1, :2] - hb[0, :2]
        if np.linalg.norm(va) < 2 or np.linalg.norm(vb) < 2:
            return None
        cos_sim = np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb))
        if cos_sim < 0.6:
            return None

        return self.scorer.score(
            "following",
            "person_following",
            min(0.9, 0.6 + (dists[0] - dists[-1]) / max_dist),
            ThreatLevel.HIGH,
        )
