"""
Minimal bridge: call from sentinel_base.py AFTER person is confirmed.
Uses ThreatAnalyzer (tiered pipeline). Does not import GPIO/camera.
"""

from typing import Any, Dict, Optional
import numpy as np

from sentinel.inference.threat_analyzer import ThreatAnalyzer
from sentinel.utils.config import SentinelConfig, PipelineTier


_analyzer: Optional[ThreatAnalyzer] = None


def init_modular_ai(
    enable_weapon: bool = False,
    enable_fight: bool = False,
    enable_fire: bool = False,
    enable_mask: bool = False,
    enable_suspicious: bool = False,
    enable_crowd: bool = False,
    enable_running: bool = False,
    enable_loitering: bool = False,
    enable_following: bool = False,
    enable_human_tracking: bool = False,
    max_pipeline_tier: int = 2,
    advanced_trigger: str = "conditional",
) -> ThreatAnalyzer:
    """
    Enable modules one at a time. Behavioral modules share one track() call.

    max_pipeline_tier: 0=tracking only, 1=+behavioral, 2=+weapon/fight/mask
    """
    global _analyzer
    cfg = SentinelConfig.from_env()
    flags = {
        "weapon": enable_weapon,
        "fight": enable_fight,
        "fire": enable_fire,
        "mask": enable_mask,
        "suspicious": enable_suspicious,
        "crowd": enable_crowd,
        "running": enable_running,
        "loitering": enable_loitering,
        "following": enable_following,
        "human_tracking": enable_human_tracking,
    }
    for name, val in flags.items():
        cfg.enabled_modules[name] = val

    cfg.pipeline.max_tier = PipelineTier(max_pipeline_tier)
    cfg.pipeline.advanced_trigger = advanced_trigger

    _analyzer = ThreatAnalyzer(config=cfg)
    return _analyzer


def run_modular_detection(
    frame: np.ndarray,
    person_confirmed: bool,
    ultrasonic_triggered: bool,
) -> Dict[str, Any]:
    """
    Returns threat + tracking + servo_target:

        ai = run_modular_detection(frame, True, dist < DETECT_DISTANCE)
        if ai.get("servo_target"):
            from sentinel.main_system.servo_follow import integrate_servo_from_ai
            sweep_angle = integrate_servo_from_ai(ai, sweep_angle, mode="blend")
    """
    if _analyzer is None:
        return {
            "threat_label": "CLEAR",
            "events": [],
            "should_stream": False,
            "tracking": {},
            "servo_target": None,
        }
    return _analyzer.analyze(
        frame,
        person_confirmed=person_confirmed,
        ultrasonic_triggered=ultrasonic_triggered,
    )


def get_servo_angle(ai_result: Dict[str, Any]) -> Optional[float]:
    st = ai_result.get("servo_target")
    return st["angle"] if st else None
