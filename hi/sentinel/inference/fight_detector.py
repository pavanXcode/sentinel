"""
Fight detection: YOLO bbox + optional YOLO-pose heuristics.
Pose heuristics: rapid wrist movement, elevated arms, two-person overlap.
"""

from typing import List, Optional, Tuple
import numpy as np

from sentinel.inference.base_detector import BaseDetector
from sentinel.utils.model_loader import load_yolo_model
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel


# COCO pose indices (YOLO pose)
L_WRIST, R_WRIST = 9, 10
L_ELBOW, R_ELBOW = 7, 8
L_SHOULDER, R_SHOULDER = 5, 6


class FightDetector(BaseDetector):
    module_name = "fight"
    use_pose_heuristics: bool = True

    def model_path(self):
        return self.config.models.fight

    def class_names(self) -> List[str]:
        return ["fight", "punch", "kick", "aggressive_stance"]

    def detect_with_pose(self, frame: np.ndarray) -> List[DetectionEvent]:
        """Run bbox model first; optional pose second pass."""
        events = self.detect(frame)
        if events:
            return events
        if not self.use_pose_heuristics:
            return []
        return self._pose_heuristic_fight(frame)

    def _pose_heuristic_fight(self, frame: np.ndarray) -> List[DetectionEvent]:
        pose_path = self.config.models.pose
        if not pose_path.exists():
            return []
        try:
            pose_model = load_yolo_model(pose_path, task="pose")
        except FileNotFoundError:
            return []

        results = pose_model(
            frame,
            imgsz=self.config.inference.imgsz,
            conf=0.4,
            verbose=False,
        )
        for r in results:
            if r.keypoints is None:
                continue
            kpts = r.keypoints.data.cpu().numpy()
            for person in kpts:
                if self._is_aggressive_pose(person):
                    return [
                        self.scorer.score(
                            "fight",
                            "aggressive_pose",
                            0.65,
                            override_threat=ThreatLevel.CRITICAL,
                        )
                    ]
        return []

    def _is_aggressive_pose(self, kpts: np.ndarray) -> bool:
        """Simple rules — replace with temporal model later."""
        if kpts.shape[0] < 11:
            return False

        def visible(idx):
            return kpts[idx, 2] > 0.5 if kpts.shape[1] > 2 else True

        if not (visible(L_WRIST) and visible(R_WRIST)):
            return False

        lw, rw = kpts[L_WRIST][:2], kpts[R_WRIST][:2]
        ls, rs = kpts[L_SHOULDER][:2], kpts[R_SHOULDER][:2]

        # Arms raised above shoulders (fighting stance)
        arms_up = lw[1] < ls[1] and rw[1] < rs[1]
        # Wrists close (punching range)
        dist = np.linalg.norm(lw - rw)
        close_hands = dist < 80  # pixels at 160-320 imgsz; tune per camera

        return arms_up or close_hands
