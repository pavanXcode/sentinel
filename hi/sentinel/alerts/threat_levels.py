"""Alert payloads aligned with threat_scorer levels."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sentinel.utils.threat_scorer import ThreatLevel, THREAT_LABELS


@dataclass
class ThreatAlert:
    level: ThreatLevel
    module: str
    label: str
    confidence: float
    message: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"


def format_alert_message(alert: ThreatAlert) -> str:
    lvl = THREAT_LABELS[alert.level]
    return (
        f"[SENTINEL {lvl}] {alert.module}/{alert.label} "
        f"conf={alert.confidence:.2f} — {alert.message}"
    )
