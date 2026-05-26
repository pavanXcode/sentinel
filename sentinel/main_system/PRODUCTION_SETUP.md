# SENTINEL production setup (fixed code)

## Pi

```bash
cd ~/sentinel-repo   # your clone of d:/hi
pip install -e .
cp sentinel/main_system/config_local.py.example sentinel/main_system/config_local.py
# Edit ESP32_IP, YOLO_MODEL_PATH, optional Telegram

cd sentinel/main_system
python3 sentinel_production.py
```

## ESP32

See `sentinel/firmware/README.md`.

## What was fixed

| Issue | Fix location |
|-------|----------------|
| Echo timeout bug | `sentinel_production.py` `_single_distance_cm()` |
| Servo blocks loop | `SERVO_MOVE_DELAY=0.002`, lock instead of sweep |
| No lock on person | `lock_servo_on_target()` / `unlock_servo_if_clear()` |
| WiFi in repo | `secrets.h` on ESP, `config_local.py` on Pi |
| No alerts | Buzzer GPIO17, Telegram optional |
| Suspicious activity missing | Modular AI via `integration_bridge` |
| imgsz too low for activity | Modular @160 track; person 160 / activity path 320 |
| HTTP blocks loop | `_http_worker` thread + queue |
| TFT rotation -4 | `setRotation(1)` in `.ino` |
| Threat on LCD | POST `/status` JSON |

## Suspicious person recording

While the **servo sweeps**, ultrasonic + YOLO find a person → modular AI flags suspicious activity (running, loitering, etc.) → **MP4 recording starts**, servo **locks** and follows target → recording stops when target lost ~8s or max 120s.

**Live video on ESP32 TFT:** While a person is detected / suspicious / recording, the Pi sends JPEG frames to the display (~10 FPS). Status bar shows LIVE or REC.

Clips saved to `RECORDINGS_DIR` (default `/home/pi/sentinel_recordings`):

```
SUSPECT_20260525_143022_a12_d45.mp4
```

Set `RECORD_ON_PERSON_ONLY = True` in `config_local.py` to record every person (not recommended).

Install OpenCV on Pi: `pip install opencv-python-headless`

## Original script

`sentinel_base.py` is unchanged reference. Use **`sentinel_production.py`** on the Pi.

## systemd (optional)

```ini
[Service]
WorkingDirectory=/home/pi/sentinel-repo/sentinel/main_system
ExecStart=/usr/bin/python3 sentinel_production.py
Restart=always
```
