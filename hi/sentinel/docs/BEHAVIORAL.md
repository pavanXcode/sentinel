# Behavioral & tracking modules (6–10)

## Architecture overview

```mermaid
flowchart LR
    subgraph T0["Tier 0 — Basic"]
        TR[YOLO track once]
        TR --> SNAP[TrackingSnapshot]
    end

    subgraph T1["Tier 1 — Behavioral"]
        SNAP --> C[Crowd]
        SNAP --> R[Running]
        SNAP --> L[Loitering]
        SNAP --> F[Following]
        SNAP --> H[Human Tracking / Servo]
    end

    subgraph T2["Tier 2 — Advanced YOLO"]
        SNAP --> W[Weapon]
        SNAP --> FI[Fight]
        SNAP --> M[Mask]
    end

    T0 --> T1
    T1 -->|conditional| T2
```

**Pi rule:** One `track()` call per frame feeds all Tier 1 modules. Tier 2 runs only when `advanced_trigger` conditions match.

## Modules

| # | Module | Key | Method |
|---|--------|-----|--------|
| 6 | Crowd | `crowd` | person_count, density, gathering |
| 7 | Running | `running` | speed, panic accel, fleeing |
| 8 | Loitering | `loitering` | dwell_time + low speed |
| 9 | Following | `following` | 2+ IDs, closing distance |
| 10 | Human tracking | `human_tracking` | servo angle from bbox |

## Tracking features (shared)

| Feature | Location |
|---------|----------|
| Person ID | ByteTrack via `model.track(persist=True)` |
| Speed | `PersonTrack.speed_px_s` |
| Dwell time | `PersonTrack.dwell_time_s` |
| Acceleration | panic detection |
| Crowd density | sum(bbox areas) / frame area |

## Enable on Pi (example)

```python
from sentinel.main_system.integration_bridge import init_modular_ai, run_modular_detection
from sentinel.main_system.servo_follow import integrate_servo_from_ai

init_modular_ai(
    enable_crowd=True,
    enable_running=True,
    enable_loitering=True,
    enable_human_tracking=True,
    max_pipeline_tier=1,  # behavioral only — fastest
)

ai = run_modular_detection(frame, person_confirmed=True, ultrasonic_triggered=True)
sweep_angle = integrate_servo_from_ai(ai, sweep_angle, mode="blend")
```

## Pipeline tiers

| `max_pipeline_tier` | Runs |
|---------------------|------|
| 0 | Tracking + human_tracking only |
| 1 | + crowd, running, loitering, following |
| 2 | + weapon, fight, mask (conditional) |

## Advanced trigger modes

| Mode | Tier 2 runs when |
|------|------------------|
| `conditional` (default) | Ultrasonic OR behavioral alert OR 2+ people |
| `person_only` | YOLO person confirmed |
| `ultrasonic_only` | Distance trigger |
| `always` | Any trigger flag |

## Tuning (`utils/config.py` → `BehaviorSettings`)

```python
run_speed_threshold = 100.0   # px/s — lower = more sensitive
loiter_time_seconds = 25.0    # seconds in scene
crowd_min_people = 3
following_distance_px = 200.0
```

Calibrate on your 240×320 stream: print `ai["tracking"]` in the loop.

## Recommended rollout

1. `human_tracking` + tier 0 — verify servo follows center person
2. `running` + `loitering` — tune speeds
3. `crowd` — if venue allows groups
4. `following` — needs stable 2-person tracks
5. Enable tier 2 modules separately (weapon, etc.)

## vs `suspicious` module

Legacy `suspicious` YOLO module overlaps running/loitering. Prefer **dedicated behavioral modules** for clarity; keep `suspicious` off unless you trained custom classes.
