# Testing workflow

## 1. Unit test weights (PC)

```bash
yolo predict model=models/weapon/best.pt source=datasets/weapon/images/val imgsz=160 conf=0.55
```

Check mAP from training: `runs/weapon_detection/results.png`.

## 2. Module test script

```bash
pip install -e .
python sentinel/inference/test_module.py --module weapon --source datasets/weapon/images/val/xxx.jpg
```

## 3. Orchestrator dry run

```python
from sentinel.inference.orchestrator import SentinelOrchestrator
from sentinel.utils.config import SentinelConfig
import numpy as np

cfg = SentinelConfig()
cfg.enabled_modules["weapon"] = True
orch = SentinelOrchestrator(cfg)
fake = np.zeros((320, 240, 3), dtype=np.uint8)
print(orch.process_frame(fake, person_confirmed=True, ultrasonic_triggered=True))
```

## 4. Pi integration test

1. Deploy **only fire** module (easiest false-positive tuning).
2. Log threats to `alerts/threat_log.jsonl` (set `log_path` in AlertManager).
3. Enable weapon; point toy gun image at camera; verify HIGH threat.
4. Measure loop time with `time.time()` around `run_modular_detection`.

## 5. Confidence tuning

Edit `utils/config.py` → `ConfidenceThresholds`:

- Increase conf if too many false positives
- Decrease if missing real events (careful on weapon/fire)

## 6. Acceptance criteria

| Module | Pass condition |
|--------|----------------|
| Weapon | >0.7 precision on val set at conf 0.55 |
| Fire | Detect flame in 3 test clips |
| Fight | RWF clip triggers CRITICAL |
| Mask | Masked face in lab test |
| Suspicious | Running vs standing differentiated |
