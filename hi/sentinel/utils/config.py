"""
Central configuration for modular SENTINEL AI.
Override via environment variables or sentinel_config.yaml on Pi.
"""

from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Dict, Optional
import os


class PipelineTier(IntEnum):
    """Max pipeline depth on Pi (lower = faster)."""
    TRACKING_ONLY = 0      # Tier 0 only
    BEHAVIORAL = 1         # Tier 0 + 1
    FULL = 2               # Tier 0 + 1 + 2 (advanced YOLO)


# Project root: sentinel/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
INFERENCE_DIR = PROJECT_ROOT / "inference"


@dataclass
class ModelPaths:
    """Expected paths after training/export. Place .pt or .onnx here."""
    weapon: Path = MODELS_DIR / "weapon" / "best.pt"
    fight: Path = MODELS_DIR / "fight" / "best.pt"
    fire: Path = MODELS_DIR / "fire" / "best.pt"
    mask: Path = MODELS_DIR / "mask" / "best.pt"
    suspicious: Path = MODELS_DIR / "suspicious" / "best.pt"
    person: Path = MODELS_DIR / "person" / "yolov8n.pt"
    crowd: Path = MODELS_DIR / "crowd" / "best.pt"
    # Pose model for fight (optional second stage)
    pose: Path = MODELS_DIR / "fight" / "yolov8n-pose.pt"


@dataclass
class ConfidenceThresholds:
    weapon: float = 0.55
    fight: float = 0.50
    fire: float = 0.60
    mask: float = 0.50
    suspicious: float = 0.45
    person_baseline: float = 0.50  # existing SENTINEL YOLO
    crowd: float = 0.45


@dataclass
class InferenceSettings:
    """Raspberry Pi deployment defaults."""
    imgsz: int = 160  # 160-320; lower = faster
    device: str = "cpu"  # Pi has no CUDA
    half: bool = False
    max_det: int = 10
    verbose: bool = False
    # Conditional execution: only run heavy models when triggered
    run_weapon_on_person: bool = True
    run_fight_on_person: bool = True
    run_mask_on_person: bool = True
    run_suspicious_on_person: bool = True
    run_fire_always: bool = True  # fire/smoke visible without person
    # Rate limits (seconds between full pipeline runs per module)
    weapon_cooldown: float = 0.5
    fight_cooldown: float = 0.4
    fire_cooldown: float = 1.0
    mask_cooldown: float = 0.5
    suspicious_cooldown: float = 1.0
    track_cooldown: float = 0.15
    behavioral_cooldown: float = 0.2


@dataclass
class BehaviorSettings:
    """Kinematic / crowd thresholds (tune per camera & resolution)."""
    history_frames: int = 20
    tracker_type: str = "bytetrack.yaml"
    # Crowd
    crowd_min_people: int = 3
    crowd_density_threshold: float = 0.25
    crowd_gathering_min: int = 4
    crowd_gathering_max_speed: float = 25.0
    # Running
    run_speed_threshold: float = 100.0
    panic_accel_threshold: float = 180.0
    panic_min_people: int = 2
    flee_speed_threshold: float = 70.0
    # Loitering
    loiter_time_seconds: float = 25.0
    loiter_max_speed: float = 18.0
    # Following
    following_distance_px: float = 200.0
    following_frames: int = 8
    # Servo follow (human_tracking)
    servo_min: float = -80.0
    servo_max: float = 80.0


@dataclass
class PipelineSettings:
    max_tier: PipelineTier = PipelineTier.FULL
    # When to run Tier 2 (weapon, fight, mask)
    advanced_trigger: str = "conditional"  # conditional | always | person_only | ultrasonic_only
    advanced_on_person: bool = True
    advanced_min_people: int = 2


@dataclass
class SentinelConfig:
    models: ModelPaths = field(default_factory=ModelPaths)
    confidence: ConfidenceThresholds = field(default_factory=ConfidenceThresholds)
    inference: InferenceSettings = field(default_factory=InferenceSettings)
    behavior: BehaviorSettings = field(default_factory=BehaviorSettings)
    pipeline: PipelineSettings = field(default_factory=PipelineSettings)
    enabled_modules: Dict[str, bool] = field(default_factory=lambda: {
        # Object (Tier 2)
        "weapon": False,
        "fight": False,
        "fire": False,
        "mask": False,
        "suspicious": False,
        # Behavioral (Tier 1) — no extra YOLO per module
        "crowd": False,
        "running": False,
        "loitering": False,
        "following": False,
        # Tracking + servo (Tier 0)
        "human_tracking": False,
    })

    @classmethod
    def from_env(cls) -> "SentinelConfig":
        cfg = cls()
        prefix = "SENTINEL_"
        for key in cfg.enabled_modules:
            env = os.getenv(f"{prefix}ENABLE_{key.upper()}")
            if env is not None:
                cfg.enabled_modules[key] = env.lower() in ("1", "true", "yes")
        imgsz = os.getenv(f"{prefix}IMGSZ")
        if imgsz:
            cfg.inference.imgsz = int(imgsz)
        return cfg
