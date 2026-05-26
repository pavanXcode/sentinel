# SENTINEL firmware (ESP32)

## Files

| File | Purpose |
|------|---------|
| `esp32_sentinel/esp32_sentinel.ino` | Fixed display + HTTP server |
| `esp32_sentinel/secrets.h.example` | WiFi — copy to `secrets.h` |
| `esp32_sentinel/User_Setup_SENTINEL.h` | TFT_eSPI pin reference |

## ESP32 setup

1. Install libraries: **TFT_eSPI**, **TJpg_Decoder**, **ArduinoJson** (v6).
2. Configure TFT_eSPI `User_Setup.h` using `User_Setup_SENTINEL.h`.
3. `cp secrets.h.example secrets.h` — set WiFi (never commit `secrets.h`).
4. Upload `esp32_sentinel.ino`.
5. Note serial IP — put in Pi `config_local.py` as `ESP32_IP`.

## API

| Endpoint | Method | Body |
|----------|--------|------|
| `/frame` | POST | multipart JPEG field `frame` |
| `/status` | POST | JSON `{"threat":"HIGH","detail":"running"}` |
| `/ping` | GET | health check |

## Hardware fix: ECHO voltage divider

Your divider (two 1kΩ) gives **2.5V**. Pi GPIO wants **3.3V** logic.

**Recommended:** ECHO → **1kΩ** → GPIO22 node → **2kΩ** → GND (≈3.33V).

## TFT rotation

Use `tft.setRotation(0)` … `3` only. If image is sideways, change rotation in `.ino`.

## Change WiFi password

If credentials were ever in GitHub, **rotate the router password** and use `secrets.h` only.
