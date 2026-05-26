# Raspberry Pi deployment workflow

## Hardware target

- Raspberry Pi 4/5 (4GB+ RAM recommended)
- Pi Camera, same resolution as display pipeline (240×320)

## Model variants (YOLO on Pi)

| Model | Speed | Accuracy | Use on Pi |
|-------|-------|----------|-----------|
| **yolov8n** | Fastest | Good | **Default** all modules |
| yolov8s | Medium | Better | One module at a time if CPU allows |
| yolov8n-pose | Medium | Pose/fight | Fight heuristic only |
| yolov8n-int8 (NCNN) | Fastest | Slight drop | Advanced export |

**Recommendation:** Train all modules with `yolov8n.pt`; use `imgsz=160` at inference (matches your person detector).

## Train on PC → deploy on Pi

1. **Train** (GPU PC):
   ```bash
   cd training/weapon_detection
   cp dataset.yaml.example dataset.yaml
   # edit paths
   python train.py
   ```

2. **Copy weights** to Pi:
   ```bash
   scp models/weapon/best.pt pi@raspberry:/home/pi/sentinel/models/weapon/
   ```

3. **Install package** on Pi:
   ```bash
   cd ~/sentinel-parent  # folder containing sentinel/
   pip install -e .
   pip install -r sentinel/requirements.txt
   ```

4. **Enable one module**:
   ```python
   init_modular_ai(enable_weapon=True)
   ```

5. **Optional ONNX** (faster on some Pi builds):
   ```bash
   python -c "from ultralytics import YOLO; YOLO('models/weapon/best.pt').export(format='onnx', imgsz=160)"
   ```

## FPS optimization checklist

- [ ] Single shared `imgsz=160` for all models
- [ ] Conditional run: person gate + ultrasonic gate
- [ ] Per-module cooldown (`weapon_cooldown=0.5`, etc.)
- [ ] Lazy model load (`model_loader.py` cache)
- [ ] Enable **one** new module per week; profile CPU
- [ ] Lower JPEG quality on ESP32 if network bound (not AI)
- [ ] Run fire model at 1 Hz; weapon at 2 Hz max

## Expected FPS (rough, Pi 4)

| Stack | Approx FPS |
|-------|------------|
| Person only (your base) | 2–4 with full loop |
| + 1× yolov8n @160 | +0.5–1 s per inference |
| + 3 modules gated | Use cooldowns; effective 1–2 Hz AI |

## Memory

Each loaded YOLO ~6–25 MB (nano). Load only enabled modules via orchestrator.
