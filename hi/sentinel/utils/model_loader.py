"""Lazy YOLO model loading for Pi memory constraints."""

from pathlib import Path
from typing import Optional

_model_cache = {}


def load_yolo_model(path: Path, task: str = "detect"):
    """
    Load Ultralytics YOLO once and cache.
    task: 'detect' | 'pose' | 'segment'
    """
    key = (str(path.resolve()), task)
    if key in _model_cache:
        return _model_cache[key]

    if not path.exists():
        raise FileNotFoundError(
            f"Model not found: {path}\n"
            "Train module first, then copy best.pt to models/<module>/"
        )

    from ultralytics import YOLO

    model = YOLO(str(path), task=task)
    _model_cache[key] = model
    return model


def clear_model_cache():
    _model_cache.clear()
