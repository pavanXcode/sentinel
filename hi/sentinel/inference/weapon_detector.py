from typing import List

from sentinel.inference.base_detector import BaseDetector
from sentinel.utils.config import SentinelConfig
from sentinel.utils.threat_scorer import ThreatScorer


class WeaponDetector(BaseDetector):
    module_name = "weapon"

    def model_path(self):
        return self.config.models.weapon

    def class_names(self) -> List[str]:
        return ["gun", "pistol", "rifle", "knife"]
