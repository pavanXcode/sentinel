"""
Unified threat analyzer — wraps BehavioralPipeline + alerts.
Use this as the main entry point for modular AI.
"""

from typing import Any, Dict, Optional
import numpy as np

from sentinel.alerts.alert_manager import AlertManager
from sentinel.alerts.threat_levels import ThreatAlert
from sentinel.inference.behavioral_pipeline import BehavioralPipeline
from sentinel.utils.config import SentinelConfig
from sentinel.utils.threat_scorer import ThreatLevel, ThreatScorer


class ThreatAnalyzer:
    """
    Scalable threat-analysis architecture.

        analyzer = ThreatAnalyzer()
        analyzer.enable("crowd")
        analyzer.enable("running")
        result = analyzer.analyze(frame, person_confirmed=True, ultrasonic_triggered=True)
    """

    def __init__(
        self,
        config: Optional[SentinelConfig] = None,
        alert_manager: Optional[AlertManager] = None,
    ):
        self.config = config or SentinelConfig.from_env()
        self.scorer = ThreatScorer()
        self.alerts = alert_manager or AlertManager()
        self.pipeline = BehavioralPipeline(self.config, self.scorer)

    def enable(self, module: str):
        if module in self.config.enabled_modules:
            self.config.enabled_modules[module] = True

    def disable(self, module: str):
        if module in self.config.enabled_modules:
            self.config.enabled_modules[module] = False

    def analyze(
        self,
        frame: np.ndarray,
        person_confirmed: bool = False,
        ultrasonic_triggered: bool = False,
    ) -> Dict[str, Any]:
        result = self.pipeline.process(
            frame,
            person_confirmed=person_confirmed,
            ultrasonic_triggered=ultrasonic_triggered,
        )

        for ev in result.get("events", []):
            try:
                level = ThreatLevel[ev["threat"]]
            except KeyError:
                continue
            if self.alerts.should_alert(level):
                self.alerts.emit(
                    ThreatAlert(
                        level=level,
                        module=ev.get("module", "?"),
                        label=ev.get("label", "?"),
                        confidence=ev.get("confidence", 0),
                        message=f"Detection: {ev.get('label')}",
                    )
                )

        return result
