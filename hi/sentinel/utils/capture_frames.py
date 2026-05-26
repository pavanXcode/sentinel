#!/usr/bin/env python3
"""
Pi helper: save frames when ultrasonic triggers for offline labeling.
Run separately from base loop to avoid modifying production script.

  python -m sentinel.utils.capture_frames --out datasets/raw
"""

import argparse
import time
from pathlib import Path

# Only import on Pi
try:
    import RPi.GPIO as GPIO
    from picamera2 import Picamera2
except ImportError:
    GPIO = None
    Picamera2 = None

TRIG = 27
ECHO = 22
DETECT_DISTANCE = 100


def get_distance(GPIO):
    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)
    timeout = time.time() + 0.04
    while GPIO.input(ECHO) == 0:
        if time.time() > timeout:
            return 999
    start = time.time()
    while GPIO.input(ECHO) == 1:
        if time.time() > timeout:
            return 999
    return (time.time() - start) * 17150


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("datasets/raw"))
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()

    if GPIO is None:
        print("RPi.GPIO and picamera2 required (run on Raspberry Pi).")
        return

    args.out.mkdir(parents=True, exist_ok=True)

    GPIO.setmode(GPIO.BCM)
    GPIO.setup(TRIG, GPIO.OUT)
    GPIO.setup(ECHO, GPIO.IN)

    picam2 = Picamera2()
    picam2.configure(picam2.create_still_configuration(main={"size": (640, 480)}))
    picam2.start()
    time.sleep(2)

    last_save = 0
    try:
        while True:
            d = get_distance(GPIO)
            if d < DETECT_DISTANCE and time.time() - last_save >= args.interval:
                frame = picam2.capture_array()
                from PIL import Image

                path = args.out / f"frame_{int(time.time())}.jpg"
                Image.fromarray(frame).save(path)
                print("Saved", path)
                last_save = time.time()
            time.sleep(0.05)
    except KeyboardInterrupt:
        picam2.stop()
        GPIO.cleanup()


if __name__ == "__main__":
    main()
