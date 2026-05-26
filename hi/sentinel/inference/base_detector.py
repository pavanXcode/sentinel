"""Base class for all YOLO inference modules."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import numpy as np

from sentinel.utils.config import SentinelConfig
from sentinel.utils.model_loader import load_yolo_model
from sentinel.utils.threat_scorer import DetectionEvent, ThreatScorer


class BaseDetector(ABC):
    module_name: str = "base"

    def __init__(self, config: SentinelConfig, scorer: ThreatScorer):
        self.config = config
        self.scorer = scorer
        self._model = None

    @property
    def enabled(self) -> bool:
        return self.config.enabled_modules.get(self.module_name, False)

    @abstractmethod
    def model_path(self):
        pass

    @abstractmethod
    def class_names(self) -> List[str]:
        pass

    def load(self):
        if self._model is None and self.enabled:
            self._model = load_yolo_model(self.model_path())

    def predict(self, frame: np.ndarray) -> Any:
        self.load()
        if self._model is None:
            return None
        conf = getattr(
            self.config.confidence,
            self.module_name,
            0.5,
        )
        return self._model(
            frame,
            imgsz=self.config.inference.imgsz,
            conf=conf,
            verbose=self.config.inference.verbose,
            device=self.config.inference.device,
            max_det=self.config.inference.max_det,
        )

    def parse_results(self, results) -> List[DetectionEvent]:
        events = []
        if results is None or len(results) == 0:
            return events
        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return events
        names = results[0].names
        for box in boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            label = names.get(cls_id, str(cls_id))
            events.append(
                self.scorer.score(self.module_name, label, conf)
            )
        return events

    def detect(self, frame: np.ndarray) -> List[DetectionEvent]:
        if not self.enabled:
            return []
        results = self.predict(frame)
        return self.parse_results(results)
