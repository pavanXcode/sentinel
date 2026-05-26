from typing import List

from sentinel.inference.base_detector import BaseDetector


class FireDetector(BaseDetector):
    module_name = "fire"

    def model_path(self):
        return self.config.models.fire

    def class_names(self) -> List[str]:
        return ["fire", "smoke"]
