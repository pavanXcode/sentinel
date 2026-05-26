#!/usr/bin/env python3
"""
SENTINEL — production Pi script (all critical fixes applied).

Fixes vs original sentinel.py:
  1. Correct HC-SR04 echo pulse timing + timeout
  2. Non-blocking servo (minimal delay, lock on person, resume when clear)
  3. HTTP send_frame + send_status in background threads
  4. Person YOLO @160, activity/modular AI @320 when person confirmed
  5. Optional buzzer + Telegram alerts
  6. Integrates modular AI from sentinel/ package (running, loitering, etc.)
  7. Config via config_local.py (no secrets in git)

Hardware (your wiring):
  HC-SR04 TRIG=GPIO27, ECHO=GPIO22 (use 1k + 2k divider: 5V -> ~3.3V)
  Servo signal=GPIO12, separate 5V supply for servo
  Buzzer optional=GPIO17

Deploy:
  cp config_local.py.example config_local.py
  pip install -e .   # from repo root (d:/hi)
  python sentinel/main_system/sentinel_production.py
"""

from __future__ import annotations

import io
import json
import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests

try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None  # allow import on dev PC

from picamera2 import Picamera2
from PIL import Image
from ultralytics import YOLO

try:
    from suspicious_recorder import SuspiciousRecorder, is_suspicious
except ImportError:
    from sentinel.main_system.suspicious_recorder import SuspiciousRecorder, is_suspicious

# ---------------------------------------------------------------------------
# Local config (gitignored)
# ---------------------------------------------------------------------------
try:
    from config_local import (  # type: ignore
        ESP32_IP,
        YOLO_MODEL_PATH,
        BUZZER_PIN,
        BUZZER_ACTIVE_HIGH,
        TELEGRAM_BOT_TOKEN,
        TELEGRAM_CHAT_ID,
        ENABLE_MODULAR_AI,
        ENABLE_RUNNING,
        ENABLE_LOITERING,
        ENABLE_CROWD,
        ENABLE_HUMAN_TRACKING,
        MAX_PIPELINE_TIER,
        RECORDINGS_DIR,
        RECORD_FPS,
        RECORD_MAX_SECONDS,
        RECORD_WIDTH,
        RECORD_HEIGHT,
        RECORD_ON_PERSON_ONLY,
        DISPLAY_INTERVAL_SEC,
        DISPLAY_INTERVAL_LIVE_SEC,
        STREAM_ON_PERSON,
    )
except ImportError:
    ESP32_IP = "10.195.216.139"
    YOLO_MODEL_PATH = "/home/pi/yolov8n.pt"
    BUZZER_PIN = 17
    BUZZER_ACTIVE_HIGH = True
    TELEGRAM_BOT_TOKEN = ""
    TELEGRAM_CHAT_ID = ""
    ENABLE_MODULAR_AI = True
    ENABLE_RUNNING = True
    ENABLE_LOITERING = True
    ENABLE_CROWD = False
    ENABLE_HUMAN_TRACKING = True
    MAX_PIPELINE_TIER = 1
    RECORDINGS_DIR = "/home/pi/sentinel_recordings"
    RECORD_FPS = 10
    RECORD_MAX_SECONDS = 120
    RECORD_WIDTH = 640
    RECORD_HEIGHT = 480
    RECORD_ON_PERSON_ONLY = False
    DISPLAY_INTERVAL_SEC = 0.35
    DISPLAY_INTERVAL_LIVE_SEC = 0.10
    STREAM_ON_PERSON = True

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
DISPLAY_W = 240
DISPLAY_H = 320
JPEG_QUALITY = 55
JPEG_QUALITY_LIVE = 48
DETECT_DISTANCE_CM = 100
TRIG_PIN = 27
ECHO_PIN = 22
SERVO_PIN = 12
SWEEP_STEP = 2
SERVO_MIN = -80
SERVO_MAX = 80
PERSON_IMGSZ = 160
ACTIVITY_IMGSZ = 320
SERVO_MOVE_DELAY = 0.002
LOCK_CLEAR_SECONDS = 8.0
DISTANCE_SAMPLES = 3
HTTP_TIMEOUT = 3.0
RECORD_AI_INTERVAL = 0.35  # modular AI rate while recording (save CPU)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("sentinel")


@dataclass
class SystemState:
    sweep_angle: float = 0.0
    sweep_dir: int = 1
    last_servo_angle: float = 999.0
    servo_locked: bool = False
    lock_angle: float = 0.0
    last_person_time: float = 0.0
    last_frame_time: float = 0.0
    last_threat_label: str = "CLEAR"
    last_analysis: Optional[Dict[str, Any]] = None
    last_record_ai_time: float = 0.0


# ---------------------------------------------------------------------------
# Optional modular AI (sentinel package)
# ---------------------------------------------------------------------------
_modular_available = False
_run_modular = None
_init_modular = None
_integrate_servo = None

if ENABLE_MODULAR_AI:
    try:
        from sentinel.main_system.integration_bridge import (
            init_modular_ai,
            run_modular_detection,
        )
        from sentinel.main_system.servo_follow import integrate_servo_from_ai as _integrate_servo

        _init_modular = init_modular_ai
        _run_modular = run_modular_detection
        _modular_available = True
    except ImportError as e:
        log.warning("Modular AI not loaded (pip install -e .): %s", e)


# ---------------------------------------------------------------------------
# GPIO / Servo / Buzzer
# ---------------------------------------------------------------------------
pwm = None
state = SystemState()
_http_queue: queue.Queue = queue.Queue(maxsize=8)
_shutdown = threading.Event()


def setup_gpio():
    if GPIO is None:
        raise RuntimeError("RPi.GPIO required on Raspberry Pi")
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(TRIG_PIN, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(ECHO_PIN, GPIO.IN)
    GPIO.setup(SERVO_PIN, GPIO.OUT)
    global pwm
    pwm = GPIO.PWM(SERVO_PIN, 50)
    pwm.start(0)
    if BUZZER_PIN is not None:
        GPIO.setup(BUZZER_PIN, GPIO.OUT, initial=GPIO.LOW if BUZZER_ACTIVE_HIGH else GPIO.HIGH)


def angle_to_duty(angle: float) -> float:
    angle = max(SERVO_MIN, min(SERVO_MAX, angle))
    return 2.5 + ((angle + 90.0) / 180.0) * 10.0


def move_servo(angle: float, force: bool = False):
    global pwm
    if pwm is None:
        return
    if not force and abs(angle - state.last_servo_angle) < 1.5:
        return
    pwm.ChangeDutyCycle(angle_to_duty(angle))
    state.last_servo_angle = angle
    time.sleep(SERVO_MOVE_DELAY)


def buzzer_alert(duration: float = 0.4):
    if GPIO is None or BUZZER_PIN is None:
        return
    on = GPIO.HIGH if BUZZER_ACTIVE_HIGH else GPIO.LOW
    off = GPIO.LOW if BUZZER_ACTIVE_HIGH else GPIO.HIGH
    GPIO.output(BUZZER_PIN, on)
    time.sleep(duration)
    GPIO.output(BUZZER_PIN, off)


def update_servo_sweep():
    """Sweep only when not locked on a target."""
    if state.servo_locked:
        move_servo(state.lock_angle, force=True)
        return

    state.sweep_angle += state.sweep_dir * SWEEP_STEP
    if state.sweep_angle >= SERVO_MAX:
        state.sweep_angle = SERVO_MAX
        state.sweep_dir = -1
    elif state.sweep_angle <= SERVO_MIN:
        state.sweep_angle = SERVO_MIN
        state.sweep_dir = 1

    move_servo(state.sweep_angle)


def lock_servo_on_target(angle: Optional[float] = None):
    state.servo_locked = True
    state.lock_angle = angle if angle is not None else state.sweep_angle
    move_servo(state.lock_angle, force=True)


def unlock_servo_if_clear(recorder: Optional[SuspiciousRecorder] = None) -> bool:
    """Returns True if target was just lost (caller may stop recording)."""
    if time.time() - state.last_person_time > LOCK_CLEAR_SECONDS:
        lost = state.servo_locked
        if lost:
            log.info("Target lost — resuming sweep")
        state.servo_locked = False
        return lost
    return False


# ---------------------------------------------------------------------------
# Ultrasonic — fixed pulse timing
# ---------------------------------------------------------------------------
def _single_distance_cm() -> Optional[float]:
    GPIO.output(TRIG_PIN, GPIO.LOW)
    time.sleep(0.0002)
    GPIO.output(TRIG_PIN, GPIO.HIGH)
    time.sleep(0.00001)
    GPIO.output(TRIG_PIN, GPIO.LOW)

    timeout = time.time() + 0.04

    # Wait for ECHO rising edge
    while GPIO.input(ECHO_PIN) == GPIO.LOW:
        if time.time() > timeout:
            return None

    pulse_start = time.time()

    # Wait for ECHO falling edge
    while GPIO.input(ECHO_PIN) == GPIO.HIGH:
        if time.time() > timeout:
            return None

    pulse_end = time.time()
    return (pulse_end - pulse_start) * 17150.0


def get_distance_cm() -> float:
    readings = []
    for _ in range(DISTANCE_SAMPLES):
        d = _single_distance_cm()
        if d is not None and 2 < d < 400:
            readings.append(d)
        time.sleep(0.01)

    if not readings:
        return 999.0
    return round(sum(readings) / len(readings), 1)


# ---------------------------------------------------------------------------
# YOLO
# ---------------------------------------------------------------------------
log.info("Loading YOLO from %s", YOLO_MODEL_PATH)
person_model = YOLO(YOLO_MODEL_PATH)
log.info("YOLO ready")


def is_person(frame, imgsz: int = PERSON_IMGSZ) -> bool:
    results = person_model(
        frame,
        imgsz=imgsz,
        classes=[0],
        conf=0.5,
        verbose=False,
    )
    boxes = results[0].boxes
    return boxes is not None and len(boxes) > 0


# ---------------------------------------------------------------------------
# HTTP worker (non-blocking)
# ---------------------------------------------------------------------------
def _http_worker():
    base = f"http://{ESP32_IP}"
    session = requests.Session()
    while not _shutdown.is_set():
        try:
            job = _http_queue.get(timeout=0.5)
        except queue.Empty:
            continue
        kind = job.get("type")
        try:
            if kind == "frame":
                session.post(
                    f"{base}/frame",
                    files={"frame": ("f.jpg", job["jpeg"], "image/jpeg")},
                    timeout=HTTP_TIMEOUT,
                )
                log.debug("Frame sent %.1f KB", len(job["jpeg"]) / 1024)
            elif kind == "status":
                session.post(
                    f"{base}/status",
                    data=job["json"],
                    headers={"Content-Type": "application/json"},
                    timeout=HTTP_TIMEOUT,
                )
        except requests.RequestException as exc:
            log.warning("ESP32 HTTP error: %s", exc)
        finally:
            _http_queue.task_done()


def stream_frame_to_display(frame, live_mode: bool = False) -> bool:
    """
    Send JPEG to ESP32 TFT for live video. live_mode=True: faster refresh, drop stale frames.
    Returns True if enqueued.
    """
    interval = DISPLAY_INTERVAL_LIVE_SEC if live_mode else DISPLAY_INTERVAL_SEC
    now = time.time()
    if now - state.last_frame_time < interval:
        return False

    quality = JPEG_QUALITY_LIVE if live_mode else JPEG_QUALITY
    try:
        img = Image.fromarray(frame, "RGB").resize(
            (DISPLAY_W, DISPLAY_H), Image.LANCZOS
        )
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        job = {"type": "frame", "jpeg": buf.getvalue()}

        if live_mode and _http_queue.full():
            try:
                _http_queue.get_nowait()
            except queue.Empty:
                pass

        _http_queue.put_nowait(job)
        state.last_frame_time = now
        return True
    except queue.Full:
        log.warning("Display queue full — dropped frame")
        return False


def enqueue_status(threat: str, detail: str) -> None:
    payload = json.dumps({"threat": threat, "detail": detail})
    try:
        _http_queue.put_nowait({"type": "status", "json": payload})
    except queue.Full:
        pass


def send_telegram(message: str) -> None:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": message},
            timeout=HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        log.warning("Telegram error: %s", exc)


def alert_high(threat: str, detail: str) -> None:
    if threat in ("HIGH", "CRITICAL", "EMERGENCY"):
        buzzer_alert(0.6)
        send_telegram(f"SENTINEL [{threat}] {detail}")


# ---------------------------------------------------------------------------
# Camera
# ---------------------------------------------------------------------------
def setup_camera() -> Picamera2:
    picam2 = Picamera2()
    picam2.configure(
        picam2.create_video_configuration(
            main={"size": (DISPLAY_W, DISPLAY_H), "format": "RGB888"}
        )
    )
    picam2.start()
    time.sleep(2)
    log.info("Camera ready")
    return picam2


# ---------------------------------------------------------------------------
# Analysis pipeline
# ---------------------------------------------------------------------------
def analyze_frame(frame, dist: float, person: bool) -> Dict[str, Any]:
    """Person check + optional modular suspicious-activity AI."""
    result: Dict[str, Any] = {
        "threat_label": "LOW" if person else "CLEAR",
        "events": [],
        "should_stream": person,
        "servo_target": None,
    }

    if not person:
        return result

    state.last_person_time = time.time()
    lock_servo_on_target(state.sweep_angle)

    if _modular_available and _run_modular is not None:
        ai = _run_modular(
            frame,
            person_confirmed=True,
            ultrasonic_triggered=(dist < DETECT_DISTANCE_CM),
        )
        result.update(ai)
        if ai.get("servo_target") and ENABLE_HUMAN_TRACKING and _integrate_servo:
            state.sweep_angle = _integrate_servo(ai, state.sweep_angle, mode="lock")
            lock_servo_on_target(state.sweep_angle)
        return result

    # Fallback: higher-res person re-check only
    if is_person(frame, imgsz=ACTIVITY_IMGSZ):
        result["threat_label"] = "LOW"
        result["should_stream"] = True
    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    if GPIO is None:
        log.error("Run this script on Raspberry Pi with RPi.GPIO")
        return

    setup_gpio()
    move_servo(0, force=True)

    if _modular_available and _init_modular is not None:
        _init_modular(
            enable_running=ENABLE_RUNNING,
            enable_loitering=ENABLE_LOITERING,
            enable_crowd=ENABLE_CROWD,
            enable_human_tracking=ENABLE_HUMAN_TRACKING,
            max_pipeline_tier=MAX_PIPELINE_TIER,
        )
        log.info("Modular AI enabled (tier=%s)", MAX_PIPELINE_TIER)

    worker = threading.Thread(target=_http_worker, daemon=True)
    worker.start()

    picam2 = setup_camera()
    recorder = SuspiciousRecorder(
        output_dir=RECORDINGS_DIR,
        fps=RECORD_FPS,
        max_seconds=RECORD_MAX_SECONDS,
        width=RECORD_WIDTH,
        height=RECORD_HEIGHT,
    )
    enqueue_status("CLEAR", "SENTINEL online")
    log.info("Recordings -> %s", RECORDINGS_DIR)
    log.info("SENTINEL production started")

    try:
        while True:
            update_servo_sweep()
            dist = get_distance_cm()
            target_lost = unlock_servo_if_clear(recorder)

            if target_lost and recorder.recording:
                recorder.stop()
                enqueue_status("CLEAR", "Recording saved")

            triggered = dist < DETECT_DISTANCE_CM
            need_frame = triggered or recorder.recording or state.servo_locked

            log.info(
                "DIST=%.1f cm servo=%.0f locked=%s rec=%s",
                dist,
                state.sweep_angle,
                state.servo_locked,
                recorder.recording,
            )

            frame = None
            if need_frame:
                frame = picam2.capture_array()

            if recorder.recording and frame is not None:
                recorder.write_frame(frame)
                stream_frame_to_display(frame, live_mode=True)
                now_rec = time.time()
                if (
                    state.servo_locked
                    and _modular_available
                    and _run_modular is not None
                    and (now_rec - state.last_record_ai_time) >= RECORD_AI_INTERVAL
                ):
                    state.last_record_ai_time = now_rec
                    analysis = _run_modular(
                        frame,
                        person_confirmed=True,
                        ultrasonic_triggered=True,
                    )
                    state.last_analysis = analysis
                    if ENABLE_HUMAN_TRACKING and analysis.get("servo_target") and _integrate_servo:
                        state.sweep_angle = _integrate_servo(
                            analysis, state.sweep_angle, mode="lock"
                        )
                        lock_servo_on_target(state.sweep_angle)
                    state.last_person_time = time.time()

            if triggered and frame is not None:
                person = is_person(frame, PERSON_IMGSZ)

                if person:
                    log.info("PERSON at servo %.0f — checking activity", state.sweep_angle)
                    analysis = analyze_frame(frame, dist, True)
                    state.last_analysis = analysis
                    threat = analysis.get("threat_label", "LOW")
                    detail = str(analysis.get("events", []))[:80]
                    suspicious = is_suspicious(analysis, RECORD_ON_PERSON_ONLY)

                    if threat != state.last_threat_label:
                        enqueue_status(threat, detail)
                        state.last_threat_label = threat

                    # Start recording on suspicious person (during sweep or lock)
                    if suspicious and not recorder.recording:
                        path = recorder.start(threat, detail, state.sweep_angle, dist)
                        enqueue_status(threat, f"REC {path.name}")
                        send_telegram(
                            f"SENTINEL recording started\n{threat}: {detail}\n{path}"
                        )

                    # Live video on TFT: person detected or suspicious
                    show_live = (
                        suspicious
                        or (STREAM_ON_PERSON and person)
                        or analysis.get("should_stream", False)
                    )
                    if show_live:
                        stream_frame_to_display(frame, live_mode=(suspicious or recorder.recording))
                        if person and state.last_threat_label == "CLEAR":
                            enqueue_status("LOW", "LIVE")
                            state.last_threat_label = "LOW"

                    if threat in ("MEDIUM", "HIGH", "CRITICAL", "EMERGENCY"):
                        alert_high(threat, detail)
                        log.warning("THREAT %s — %s", threat, detail)
                else:
                    log.info("Ultrasonic trigger — not a person")
            elif not recorder.recording:
                if state.last_threat_label != "CLEAR":
                    enqueue_status("CLEAR", "Area clear")
                    state.last_threat_label = "CLEAR"

            time.sleep(0.03)

    except KeyboardInterrupt:
        log.info("Shutting down...")
    finally:
        _shutdown.set()
        if recorder.recording:
            recorder.stop()
        move_servo(0, force=True)
        if pwm:
            pwm.stop()
        picam2.stop()
        GPIO.cleanup()
        log.info("Stopped")


if __name__ == "__main__":
    main()
