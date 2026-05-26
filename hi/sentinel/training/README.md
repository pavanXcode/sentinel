# Training

Each subdirectory is **fully independent**.

```bash
cp weapon_detection/dataset.yaml.example weapon_detection/dataset.yaml
python weapon_detection/train.py
```

Fight module also offers `fight_detection/pose_train.py` for YOLOv8-pose.

Train on a GPU machine; copy `models/<module>/best.pt` to the Pi.
