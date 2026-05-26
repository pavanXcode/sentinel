"""Behavior modules consume TrackingSnapshot — no extra YOLO calls."""

from abc import ABC, abstractmethod
from typing import List

from sentinel.utils.config import SentinelConfig
from sentinel.utils.threat_scorer import DetectionEvent, ThreatScorer
from sentinel.utils.tracking.track_state import TrackingSnapshot


class BaseBehaviorModule(ABC):
    module_name: str = "behavior"

    def __init__(self, config: SentinelConfig, scorer: ThreatScorer):
        self.config = config
        self.scorer = scorer

    @property
    def enabled(self) -> bool:
        return self.config.enabled_modules.get(self.module_name, False)

    @abstractmethod
    def analyze(self, snapshot: TrackingSnapshot) -> List[DetectionEvent]:
        pass
