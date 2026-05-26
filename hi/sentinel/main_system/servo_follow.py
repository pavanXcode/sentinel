"""
Servo follow integration — call from main loop when human_tracking enabled.
Does not replace sweep; merges target angle with sweep or overrides when locked.
"""

from typing import Callable, Optional


def apply_servo_follow(
    suggested_angle: float,
    current_sweep_angle: float,
    follow_mode: str = "blend",
    blend_weight: float = 0.7,
    move_servo_fn: Optional[Callable[[float], None]] = None,
) -> float:
    """
    follow_mode:
      'blend' — weighted mix of sweep and track (smooth patrol + follow)
      'lock'  — use suggested_angle only while target locked
      'off'   — return sweep unchanged

    Returns angle to use for move_servo().
    """
    if follow_mode == "off":
        return current_sweep_angle
    if follow_mode == "lock":
        out = suggested_angle
    else:
        out = blend_weight * suggested_angle + (1 - blend_weight) * current_sweep_angle

    if move_servo_fn is not None:
        move_servo_fn(out)
    return out


def integrate_servo_from_ai(ai_result: dict, sweep_angle: float, mode: str = "blend") -> float:
    """Read servo_target from ThreatAnalyzer result."""
    servo = ai_result.get("servo_target")
    if not servo:
        return sweep_angle
    return apply_servo_follow(servo["angle"], sweep_angle, follow_mode=mode)
