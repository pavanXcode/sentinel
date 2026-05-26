"""
Threat scoring for SENTINEL modular detections.
Aggregates module outputs into a single actionable level.
"""

from dataclasses import dataclass
from enum import IntEnum
from typing import List, Optional


class ThreatLevel(IntEnum):
    CLEAR = 0
    LOW = 1          # person only
    MEDIUM = 2       # mask, loitering
    HIGH = 3         # weapon
    CRITICAL = 4     # fight
    EMERGENCY = 5    # fire/smoke


THREAT_LABELS = {
    ThreatLevel.CLEAR: "CLEAR",
    ThreatLevel.LOW: "LOW",
    ThreatLevel.MEDIUM: "MEDIUM",
    ThreatLevel.HIGH: "HIGH",
    ThreatLevel.CRITICAL: "CRITICAL",
    ThreatLevel.EMERGENCY: "EMERGENCY",
}


@dataclass
class DetectionEvent:
    module: str
    label: str
    confidence: float
    threat: ThreatLevel


class ThreatScorer:
    """Combine multiple module hits; highest threat wins."""

    MODULE_THREAT_MAP = {
        "person": ThreatLevel.LOW,
        "weapon": ThreatLevel.HIGH,
        "fight": ThreatLevel.CRITICAL,
        "fire": ThreatLevel.EMERGENCY,
        "smoke": ThreatLevel.EMERGENCY,
        "mask": ThreatLevel.MEDIUM,
        "loitering": ThreatLevel.MEDIUM,
        "running": ThreatLevel.MEDIUM,
        "intrusion": ThreatLevel.HIGH,
        "unusual_movement": ThreatLevel.MEDIUM,
        "crowd": ThreatLevel.MEDIUM,
        "multiple_people": ThreatLevel.MEDIUM,
        "high_density": ThreatLevel.MEDIUM,
        "unusual_gathering": ThreatLevel.HIGH,
        "fast_movement": ThreatLevel.MEDIUM,
        "panic_movement": ThreatLevel.HIGH,
        "fleeing": ThreatLevel.HIGH,
        "mass_panic": ThreatLevel.CRITICAL,
        "suspicious_waiting": ThreatLevel.MEDIUM,
        "person_following": ThreatLevel.HIGH,
        "human_tracking": ThreatLevel.LOW,
        "target_locked": ThreatLevel.LOW,
    }

    def __init__(self, min_confidence: float = 0.45):
        self.min_confidence = min_confidence
        self._history: List[DetectionEvent] = []

    def score(
        self,
        module: str,
        label: str,
        confidence: float,
        override_threat: Optional[ThreatLevel] = None,
    ) -> DetectionEvent:
        if confidence < self.min_confidence:
            threat = ThreatLevel.CLEAR
        elif override_threat is not None:
            threat = override_threat
        else:
            threat = self.MODULE_THREAT_MAP.get(
                label.lower(),
                self.MODULE_THREAT_MAP.get(module.lower(), ThreatLevel.LOW),
            )
        event = DetectionEvent(
            module=module,
            label=label,
            confidence=confidence,
            threat=threat,
        )
        self._history.append(event)
        if len(self._history) > 50:
            self._history.pop(0)
        return event

    def aggregate(self, events: List[DetectionEvent]) -> ThreatLevel:
        if not events:
            return ThreatLevel.CLEAR
        return max(e.threat for e in events)

    def latest_summary(self) -> dict:
        if not self._history:
            return {"level": ThreatLevel.CLEAR, "label": "CLEAR", "events": []}
        level = self.aggregate(self._history[-10:])
        recent = self._history[-10:]
        return {
            "level": level,
            "label": THREAT_LABELS[level],
            "events": [
                {
                    "module": e.module,
                    "label": e.label,
                    "confidence": round(e.confidence, 3),
                    "threat": THREAT_LABELS[e.threat],
                }
                for e in recent
            ],
        }
