# Trained model weights

Copy `best.pt` from training runs here:

```
models/
├── person/yolov8n.pt      # Required for tracking modules 6–10
├── weapon/best.pt
├── fight/best.pt
├── fight/yolov8n-pose.pt   # optional pose
├── fire/best.pt
├── mask/best.pt
├── suspicious/best.pt
└── crowd/best.pt          # optional; crowd works without weights
```

Optional Pi export: `best.onnx` (see docs/DEPLOYMENT.md).

Do not commit large weights to git — use `.gitkeep` only.
