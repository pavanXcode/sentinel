from typing import List

from sentinel.inference.base_detector import BaseDetector


class MaskDetector(BaseDetector):
    module_name = "mask"

    def model_path(self):
        return self.config.models.mask

    def class_names(self) -> List[str]:
        return ["masked_face", "balaclava", "partial_mask"]
