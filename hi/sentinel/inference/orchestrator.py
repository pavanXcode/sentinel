"""
Backward-compatible orchestrator — delegates to ThreatAnalyzer / BehavioralPipeline.
Prefer: from sentinel.inference.threat_analyzer import ThreatAnalyzer
"""

from typing import Any, Dict, Optional
import numpy as np

from sentinel.alerts.alert_manager import AlertManager
from sentinel.inference.threat_analyzer import ThreatAnalyzer
from sentinel.utils.config import SentinelConfig


class SentinelOrchestrator:
    """Legacy alias for ThreatAnalyzer."""

    def __init__(
        self,
        config: Optional[SentinelConfig] = None,
        alert_manager: Optional[AlertManager] = None,
    ):
        self._analyzer = ThreatAnalyzer(config=config, alert_manager=alert_manager)
        self.config = self._analyzer.config

    def enable_module(self, name: str):
        self._analyzer.enable(name)

    def process_frame(
        self,
        frame: np.ndarray,
        person_confirmed: bool = False,
        ultrasonic_triggered: bool = False,
    ) -> Dict[str, Any]:
        return self._analyzer.analyze(
            frame,
            person_confirmed=person_confirmed,
            ultrasonic_triggered=ultrasonic_triggered,
        )
