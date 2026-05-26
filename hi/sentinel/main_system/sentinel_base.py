#!/usr/bin/env python3
"""
REFERENCE: Working SENTINEL base system.
Do not add modular imports here until you follow docs/INTEGRATION.md.
Use integration_bridge.py for optional AI layers.
"""

import io
import time
import requests
import RPi.GPIO as GPIO

from picamera2 import Picamera2
from PIL import Image
from ultralytics import YOLO

# ==========================================
# CONFIG
# ==========================================

ESP32_IP = "10.195.216.139"

DISPLAY_W = 240
DISPLAY_H = 320

JPEG_QUALITY = 55

INTERVAL_SEC = 0.3

DETECT_DISTANCE = 100

TRIG = 27
ECHO = 22

SERVO_PIN = 12

SWEEP_STEP = 2
SERVO_MIN = -80
SERVO_MAX = 80

# ==========================================
# GPIO SETUP
# ==========================================

GPIO.setmode(GPIO.BCM)

GPIO.setup(TRIG, GPIO.OUT)
GPIO.setup(ECHO, GPIO.IN)

GPIO.setup(SERVO_PIN, GPIO.OUT)

pwm = GPIO.PWM(SERVO_PIN, 50)
pwm.start(0)

# ==========================================
# SERVO VARIABLES
# ==========================================

sweep_angle = 0
sweep_dir = 1
last_angle = 999

# ==========================================
# LOAD YOLO (person — base system)
# ==========================================

print("Loading YOLO...")

model = YOLO("/home/matejeshwar-16/yolov8n.pt")

print("YOLO loaded")

# ==========================================
# CAMERA SETUP
# ==========================================

picam2 = Picamera2()

picam2.configure(
    picam2.create_video_configuration(
        main={
            "size": (DISPLAY_W, DISPLAY_H),
            "format": "RGB888",
        }
    )
)

picam2.start()

time.sleep(2)

print("Camera ready")

# ==========================================
# SERVO FUNCTION
# ==========================================


def move_servo(angle):
    angle = max(SERVO_MIN, min(SERVO_MAX, angle))
    duty = 2.5 + ((angle + 90.0) / 180.0) * 10.0
    pwm.ChangeDutyCycle(duty)
    time.sleep(0.05)


# ==========================================
# ULTRASONIC DISTANCE
# ==========================================


def get_distance():
    readings = []

    for _ in range(3):
        GPIO.output(TRIG, False)
        time.sleep(0.005)

        GPIO.output(TRIG, True)
        time.sleep(0.00001)
        GPIO.output(TRIG, False)

        timeout = time.time() + 0.04

        pulse_start = time.time()

        while GPIO.input(ECHO) == 0:
            pulse_start = time.time()
            if time.time() > timeout:
                return 999

        pulse_end = time.time()

        while GPIO.input(ECHO) == 1:
            pulse_end = time.time()
            if time.time() > timeout:
                return 999

        dist = (pulse_end - pulse_start) * 17150

        readings.append(dist)

        time.sleep(0.005)

    avg = sum(readings) / len(readings)

    return round(avg, 2)


# ==========================================
# YOLO PERSON DETECTION
# ==========================================


def is_person(frame):
    results = model(
        frame,
        imgsz=160,
        classes=[0],
        conf=0.5,
        verbose=False,
    )

    return len(results[0].boxes) > 0


# ==========================================
# SEND FRAME TO ESP32
# ==========================================


def send_frame(frame):
    try:
        img = Image.fromarray(frame, "RGB")

        img = img.resize((DISPLAY_W, DISPLAY_H), Image.LANCZOS)

        buf = io.BytesIO()

        img.save(buf, format="JPEG", quality=JPEG_QUALITY)

        jpeg = buf.getvalue()

        requests.post(
            "http://" + ESP32_IP + "/frame",
            files={
                "frame": (
                    "f.jpg",
                    jpeg,
                    "image/jpeg",
                )
            },
            timeout=5,
        )

        print("FRAME SENT |", round(len(jpeg) / 1024, 1), "KB")

    except Exception as e:
        print("ESP32 ERROR:", str(e))


# ==========================================
# STARTUP
# ==========================================

move_servo(0)

print("SENTINEL STARTED")

last_frame_time = 0

# ==========================================
# MAIN LOOP — add modular AI via integration_bridge.py
# ==========================================

try:
    while True:
        sweep_angle += sweep_dir * SWEEP_STEP

        if sweep_angle >= SERVO_MAX:
            sweep_angle = SERVO_MAX
            sweep_dir = -1

        elif sweep_angle <= SERVO_MIN:
            sweep_angle = SERVO_MIN
            sweep_dir = 1

        if abs(sweep_angle - last_angle) >= 2:
            move_servo(sweep_angle)
            last_angle = sweep_angle

        dist = get_distance()

        print("DIST:", dist, "cm | SERVO:", sweep_angle)

        if dist < DETECT_DISTANCE:
            print("OBJECT DETECTED")

            frame = picam2.capture_array()

            if is_person(frame):
                print("PERSON CONFIRMED BY YOLO!")

                now = time.time()

                if now - last_frame_time >= INTERVAL_SEC:
                    send_frame(frame)
                    last_frame_time = now

            else:
                print("NOT A PERSON")

        else:
            print("CLEAR")

        time.sleep(0.03)

except KeyboardInterrupt:
    print("STOPPING...")

    move_servo(0)

    pwm.stop()

    GPIO.cleanup()

    picam2.stop()

    print("STOPPED")
