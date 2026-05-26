# Integration strategy (non-breaking)

## Principle

Your **production loop** stays in `main_system/sentinel_base.py`. Modular AI is an **optional layer** loaded only when weights exist.

## Phased rollout

| Phase | Enable | Risk |
|-------|--------|------|
| 0 | None — base only | Zero |
| 1 | `fire` | Low CPU; no person gate needed |
| 2 | `weapon` | Run only if person + ultrasonic |
| 3 | `mask` | Same gating |
| 4 | `suspicious` | Temporal; tune speed thresholds |
| 5 | `fight` | Highest CPU; enable last |
| 6 | `human_tracking` | Servo follow — tier 0 |
| 7 | `running`, `loitering` | Tier 1 behavioral |
| 8 | `crowd`, `following` | Tier 1; following needs 2+ people |

## Code change (minimal)

At top of `sentinel_base.py` (after imports):

```python
from sentinel.main_system.integration_bridge import (
    init_modular_ai,
    run_modular_detection,
)

# After camera ready:
init_modular_ai(enable_fire=True)  # add modules one by one
```

Inside `if is_person(frame):` after YOLO confirms person:

```python
ai = run_modular_detection(
    frame,
    person_confirmed=True,
    ultrasonic_triggered=(dist < DETECT_DISTANCE),
)
if ai.get("should_stream") or dist < DETECT_DISTANCE:
    # existing send_frame logic
    ...
print("THREAT:", ai["threat_label"])
```

## Environment variables (no code edit)

```bash
export SENTINEL_ENABLE_WEAPON=1
export SENTINEL_ENABLE_FIRE=1
export SENTINEL_IMGSZ=160
```

## Threat → actions

| Level | Label | Suggested action |
|-------|-------|------------------|
| LOW | person | Normal stream |
| MEDIUM | mask, loitering | Log + stream |
| HIGH | weapon, intrusion | Stream + alert |
| CRITICAL | fight | Stream + record (future) |
| EMERGENCY | fire | Immediate alert, bypass person gate |

Orchestrator sets `should_stream` for HIGH+ and `should_record` for CRITICAL+ (wire recording later).

## Rollback

Set all `enable_*` to `False` or comment out `init_modular_ai` — base system unchanged.
