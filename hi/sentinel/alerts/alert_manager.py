"""
Alert dispatch — console now; Telegram/logging hooks for future.
Does not modify main_system/sentinel_base.py.
"""

from pathlib import Path
from typing import Callable, List, Optional
import json

from sentinel.alerts.threat_levels import ThreatAlert, format_alert_message
from sentinel.utils.threat_scorer import ThreatLevel


class AlertManager:
    def __init__(self, log_path: Optional[Path] = None):
        self._handlers: List[Callable[[ThreatAlert], None]] = []
        self.log_path = log_path
        if log_path:
            log_path.parent.mkdir(parents=True, exist_ok=True)

    def register(self, handler: Callable[[ThreatAlert], None]):
        self._handlers.append(handler)

    def emit(self, alert: ThreatAlert):
        msg = format_alert_message(alert)
        print(msg)
        if self.log_path:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "level": alert.level.name,
                    "module": alert.module,
                    "label": alert.label,
                    "confidence": alert.confidence,
                    "message": alert.message,
                    "timestamp": alert.timestamp,
                }) + "\n")
        for h in self._handlers:
            h(alert)

    def should_alert(self, level: ThreatLevel) -> bool:
        return level >= ThreatLevel.HIGH
