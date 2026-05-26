# Dataset collection and labeling

## 1. Collect

| Module | What to capture | Tips |
|--------|-----------------|------|
| Weapon | CCTV, movies (licensed), Roboflow exports | Include partial occlusion, hands-only gun |
| Fight | RWF-2000 clips, school yard scuffles (ethical/legal) | Short clips → frame extract 2 fps |
| Fire/Smoke | D-Fire, campfires, incense smoke | Day + night, indoor/outdoor |
| Mask | Balaclava, surgical mask pulled up, hood | Match your camera angle (Pi cam height) |
| Suspicious | Loiter at door, running, fence climb | Label ROI intrusion separately |

**Pi capture script idea:** when ultrasonic triggers, save `datasets/raw/YYYYMMDD/frame_%H%M%S.jpg` for later labeling on PC.

## 2. Label (YOLO format)

Tools:

- **Roboflow** (export YOLOv8) — fastest for teams
- **LabelImg** — offline, `Save as YOLO`
- **CVAT** — video, export YOLO 1.1

Each image `img001.jpg` needs `img001.txt`:

```
<class_id> <x_center> <y_center> <width> <height>
```

All coordinates normalized 0–1.

## 3. Split

- 80% train / 20% val (stratified by class)
- No duplicate frames from same video in both splits

## 4. Recommended public datasets

### Weapon
- Roboflow Universe: "Weapons Detection", "Gun Detection"
- OD-WeaponDetection dataset
- Custom: 500+ images per class minimum

### Fight
- **RWF-2000** (real-world fights)
- Hockey Fight Dataset
- UCF-Crime (Fight category) — frame extract

### Fire / Smoke
- **D-Fire**
- FLAME dataset
- Roboflow "Fire and Smoke Detection"

### Masked face
- Kaggle "Medical Mask Detection" (adapt classes)
- WIDER FACE + synthetic masks
- Roboflow "Masked Face"

### Suspicious activity
- CUHK Avenue (abnormal event) — weak labels
- Custom loitering/running from your site CCTV
- COCO person + your behavior boxes

## 5. Copy into project

```bash
datasets/weapon/images/train/*.jpg
datasets/weapon/labels/train/*.txt
```

Copy `training/<module>/dataset.yaml.example` → `dataset.yaml` and fix `path:`.
