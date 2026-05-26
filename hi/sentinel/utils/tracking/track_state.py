"""Per-person track state for behavioral analysis."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import time


@dataclass
class PersonTrack:
    track_id: int
    bbox: Tuple[float, float, float, float]  # xyxy
    confidence: float
    center: Tuple[float, float]
    speed_px_s: float = 0.0
    acceleration: float = 0.0
    dwell_time_s: float = 0.0
    first_seen: float = 0.0
    last_seen: float = 0.0
    history: List[Tuple[float, float, float]] = field(default_factory=list)  # cx, cy, t

    @property
    def area(self) -> float:
        x1, y1, x2, y2 = self.bbox
        return max(0, (x2 - x1) * (y2 - y1))


@dataclass
class TrackingSnapshot:
    """Frame-level tracking output shared by all behavioral modules."""
    tracks: Dict[int, PersonTrack]
    frame_size: Tuple[int, int]  # w, h
    person_count: int
    timestamp: float
    # Aggregates
    crowd_density: float = 0.0
    avg_speed: float = 0.0
    max_speed: float = 0.0

    def get_track(self, track_id: int) -> Optional[PersonTrack]:
        return self.tracks.get(track_id)
