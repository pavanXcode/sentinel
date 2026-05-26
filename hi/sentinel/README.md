# SENTINEL — Modular AI Detection Architecture

Professional, **scalable** AI stack for your working Raspberry Pi surveillance system. The base loop in `main_system/` is **not replaced** — modules plug in one at a time.

## Folder structure

```
sentinel/
├── main_system/          # Your working Pi script + integration_bridge
├── models/               # Trained best.pt per module
├── training/             # Independent train scripts + dataset.yaml
│   ├── weapon_detection/
│   ├── fight_detection/
│   ├── fire_detection/
│   ├── mask_detection/
│   └── suspicious_activity/
├── datasets/             # YOLO datasets per module
├── inference/            # ThreatAnalyzer + tiered pipeline
│   └── behavior/         # crowd, running, loitering, following
├── utils/tracking/       # Person ID, speed, dwell time
├── alerts/               # Threat alerts + logging hooks
├── utils/                # Config, threat scoring, FPS limits
└── docs/                 # Deep guides
```

## Quick start (engineering order)

### Step 0 — Install (PC or Pi)

```bash
cd d:/hi
pip install -e .
```

### Step 1 — Pick first module (recommended: **fire**)

Fire does not require person detection and is easy to validate.

```bash
cd sentinel/training/fire_detection
cp dataset.yaml.example dataset.yaml
# Prepare datasets/fire_smoke/ (see docs/DATASETS.md)
python train.py
```

Weights land in `sentinel/models/fire/best.pt`.

### Step 2 — Test before Pi integration

```bash
python sentinel/inference/test_module.py --module fire --source path/to/flame.jpg
```

### Step 3 — Enable on Pi (non-breaking)

```python
from sentinel.main_system.integration_bridge import init_modular_ai, run_modular_detection

init_modular_ai(enable_fire=True)
# in loop after person check OR parallel for fire:
ai = run_modular_detection(frame, person_confirmed=True, ultrasonic_triggered=True)
```

See [docs/INTEGRATION.md](docs/INTEGRATION.md).

### Step 4 — Repeat per module

Weapon → mask → suspicious → fight (fight last — most CPU).

---

## Threat scoring

| Detection | Level | Enum |
|-----------|-------|------|
| Person (base) | LOW | 1 |
| Mask, loitering, running | MEDIUM | 2 |
| Weapon, intrusion | HIGH | 3 |
| Fight, punch, kick | CRITICAL | 4 |
| Fire, smoke | EMERGENCY | 5 |

Implemented in `utils/threat_scorer.py`. Orchestrator aggregates max threat per frame.

---

## Recommended pretrained starting points

| Module | Start model | Notes |
|--------|-------------|-------|
| All object modules | `yolov8n.pt` | Best Pi balance |
| Fight (pose path) | `yolov8n-pose.pt` | + heuristics in `fight_detector.py` |
| Person (existing) | `yolov8n.pt` class 0 | Your base script |
| Tracking (6–10) | `models/person/yolov8n.pt` | One `track()` for all behavioral |

### Behavioral modules (6–10) — no extra YOLO each

| Module | Enable flag | Threat examples |
|--------|-------------|-----------------|
| Crowd | `crowd` | multiple_people, unusual_gathering |
| Running | `running` | fast_movement, panic, fleeing |
| Loitering | `loitering` | suspicious_waiting |
| Following | `following` | person_following |
| Human tracking | `human_tracking` | servo_target in API |

See [docs/BEHAVIORAL.md](docs/BEHAVIORAL.md).

Fine-tune each module separately — **do not** merge classes into one mega-model (harder to update and debug).

---

## Training (each module)

```bash
cd sentinel/training/<module>/
cp dataset.yaml.example dataset.yaml
# Edit path: to datasets/<name>
python train.py
```

Shared trainer: `training/shared_train.py`

```bash
python training/shared_train.py --data training/weapon_detection/dataset.yaml --model yolov8n.pt --epochs 150 --export
```

**Export for Pi:**

```python
from ultralytics import YOLO
YOLO("models/weapon/best.pt").export(format="onnx", imgsz=160, simplify=True)
```

---

## Conditional execution (Pi FPS)

Configured in `utils/config.py` → `InferenceSettings`:

- **Fire:** always runs (environmental)
- **Weapon / fight / mask / suspicious:** only if `person_confirmed` OR ultrasonic triggered
- **Cooldowns:** prevent running every 30 ms loop iteration

Environment:

```bash
export SENTINEL_ENABLE_WEAPON=1
export SENTINEL_IMGSZ=160
```

---

## Confidence thresholds (defaults)

| Module | conf |
|--------|------|
| weapon | 0.55 |
| fight | 0.50 |
| fire | 0.60 |
| mask | 0.50 |
| suspicious | 0.45 |

Tune in `utils/config.py` after val-set testing.

---

## Documentation index

| Doc | Content |
|-----|---------|
| [docs/DATASETS.md](docs/DATASETS.md) | Collect, label, public datasets |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | Phased rollout, bridge API |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Pi models, FPS, scp workflow |
| [docs/TESTING.md](docs/TESTING.md) | Val, module tests, acceptance |
| [docs/FUTURE_UPGRADES.md](docs/FUTURE_UPGRADES.md) | Telegram, tracking, dashboard |

---

## Architecture diagram

```mermaid
flowchart TB
    subgraph Base["main_system - UNCHANGED"]
        US[HC-SR04]
        CAM[Pi Camera]
        PERS[YOLO Person]
        ESP[ESP32 Stream]
    end

    subgraph Modular["inference - OPTIONAL"]
        ORCH[Orchestrator]
        W[Weapon]
        F[Fight]
        FI[Fire]
        M[Mask]
        S[Suspicious]
    end

    US --> CAM
    CAM --> PERS
    PERS -->|person OK| ORCH
    US -->|trigger| ORCH
    ORCH --> W & F & FI & M & S
    ORCH --> ALERT[alerts/AlertManager]
    ORCH -->|HIGH+| ESP
```

---

## License / ethics

Use surveillance AI in compliance with local privacy laws. Obtain consent for training data collection on private property.
