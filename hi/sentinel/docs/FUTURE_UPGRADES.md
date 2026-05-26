# Future upgrades

## Tracking
- ByteTrack / BoT-SORT via Ultralytics `model.track(frame)`
- Persistent person ID for loitering duration
- Cross-frame weapon handoff

## Telegram alerts
```python
# alerts/telegram_handler.py (stub)
def send_telegram(token, chat_id, alert: ThreatAlert):
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage", ...)
```
Register in `AlertManager.register(send_telegram)`.

## Video recording
- On `should_record`, spawn `rpicam-vid` or OpenCV `VideoWriter` 10 s clip
- Save to `/var/log/sentinel/clips/THREAT_<ts>.mp4`

## Threat logging
- Already supported: `AlertManager(log_path=Path("logs/threats.jsonl"))`
- Ship to InfluxDB / Grafana Loki for dashboard

## Remote dashboard
- Flask/FastAPI on Pi: `GET /api/threat` JSON from orchestrator
- WebSocket live threat level + last JPEG thumbnail
- ESP32 shows threat color border (red = EMERGENCY)

## Model upgrades
- YOLOv8n → YOLOv10n when stable on Pi
- TensorRT on Jetson variant
- Edge TPU Coral for int8

## Multi-camera
- One orchestrator per camera; shared alert bus
