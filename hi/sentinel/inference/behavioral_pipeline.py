"""
Tiered threat-analysis pipeline (Pi-optimized).

Tier 0 — Tracking (single YOLO track() per frame)
Tier 1 — Behavioral (crowd, running, loitering, following) — uses snapshot only
Tier 2 — Object YOLO (weapon, fight, mask, fire) — conditional on Tier 0/1 signals
"""

from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Dict, List, Optional
import numpy as np

from sentinel.inference.behavior.crowd_detector import CrowdDetector
from sentinel.inference.behavior.running_detector import RunningDetector
from sentinel.inference.behavior.loitering_detector import LoiteringDetector
from sentinel.inference.behavior.following_detector import FollowingDetector
from sentinel.inference.behavior.human_tracker import HumanTrackerController, ServoTarget
from sentinel.inference.weapon_detector import WeaponDetector
from sentinel.inference.fight_detector import FightDetector
from sentinel.inference.fire_detector import FireDetector
from sentinel.inference.mask_detector import MaskDetector
from sentinel.utils.config import SentinelConfig, PipelineTier
from sentinel.utils.fps_limiter import FPSLimiter
from sentinel.utils.threat_scorer import DetectionEvent, ThreatLevel, ThreatScorer
from sentinel.utils.tracking.person_tracker import PersonTracker
from sentinel.utils.tracking.track_state import TrackingSnapshot


class PipelineStage(IntEnum):
    TRACKING = 0
    BEHAVIORAL = 1
    ADVANCED = 2


@dataclass
class PipelineContext:
    snapshot: Optional[TrackingSnapshot] = None
    behavioral_escalated: bool = False
    person_count: int = 0
    stage_ran: List[str] = None

    def __post_init__(self):
        if self.stage_ran is None:
            self.stage_ran = []


class BehavioralPipeline:
    """
    Scalable analyzer: basic first, advanced only when needed.
    """

    def __init__(self, config: SentinelConfig, scorer: ThreatScorer):
        self.config = config
        self.scorer = scorer
        self.limiter = FPSLimiter()
        self.tracker = PersonTracker(config)
        self.crowd = CrowdDetector(config, scorer)
        self.running = RunningDetector(config, scorer)
        self.loitering = LoiteringDetector(config, scorer)
        self.following = FollowingDetector(config, scorer)
        self.human_track = HumanTrackerController(config)
        self.weapon = WeaponDetector(config, scorer)
        self.fight = FightDetector(config, scorer)
        self.fire = FireDetector(config, scorer)
        self.mask = MaskDetector(config, scorer)

    def _needs_tracking(self) -> bool:
        behavioral = (
            "crowd", "running", "loitering", "following", "human_tracking"
        )
        return any(
            self.config.enabled_modules.get(m, False) for m in behavioral
        )

    def _needs_behavioral(self) -> bool:
        return any(
            self.config.enabled_modules.get(m, False)
            for m in ("crowd", "running", "loitering", "following")
        )

    def _needs_advanced(self) -> bool:
        return any(
            self.config.enabled_modules.get(m, False)
            for m in ("weapon", "fight", "fire", "mask")
        )

    def _tier_allows(self, stage: PipelineStage) -> bool:
        max_tier = self.config.pipeline.max_tier
        return stage.value <= max_tier.value

    def process(
        self,
        frame: np.ndarray,
        person_confirmed: bool = False,
        ultrasonic_triggered: bool = False,
    ) -> Dict[str, Any]:
        events: List[DetectionEvent] = []
        ctx = PipelineContext()
        inf = self.config.inference
        servo_target: Optional[ServoTarget] = None

        # --- Tier 2 partial: fire (environmental, no person gate) ---
        if (
            self._tier_allows(PipelineStage.ADVANCED)
            and self.config.enabled_modules.get("fire")
            and inf.run_fire_always
            and self.limiter.should_run("fire", inf.fire_cooldown)
        ):
            events.extend(self.fire.detect(frame))
            ctx.stage_ran.append("fire")

        triggered = person_confirmed or ultrasonic_triggered
        if not triggered and not events:
            return self._package(events, ctx, servo_target)

        # --- Tier 0: tracking (one YOLO track call) ---
        snapshot = None
        if self._needs_tracking() and self._tier_allows(PipelineStage.TRACKING):
            if self.limiter.should_run("track", inf.track_cooldown):
                snapshot = self.tracker.update(frame)
                ctx.snapshot = snapshot
                ctx.person_count = snapshot.person_count
                ctx.stage_ran.append("tracking")

        # --- Tier 1: behavioral (no extra inference) ---
        if (
            snapshot
            and self._needs_behavioral()
            and self._tier_allows(PipelineStage.BEHAVIORAL)
            and self.limiter.should_run("behavioral", inf.behavioral_cooldown)
        ):
            events.extend(self.crowd.analyze(snapshot))
            events.extend(self.running.analyze(snapshot))
            events.extend(self.loitering.analyze(snapshot))
            events.extend(self.following.analyze(snapshot))
            ctx.stage_ran.append("behavioral")

            ctx.behavioral_escalated = any(
                e.threat >= ThreatLevel.MEDIUM for e in events
            )

        # Human tracking / servo target (uses snapshot)
        if snapshot and self.human_track.enabled:
            servo_target = self.human_track.select_target(snapshot)
            if servo_target:
                events.append(
                    self.scorer.score(
                        "human_tracking",
                        "target_locked",
                        servo_target.confidence,
                        ThreatLevel.LOW,
                    )
                )

        # --- Tier 2: advanced YOLO — conditional ---
        run_advanced = self._should_run_advanced(
            triggered, ctx, events, person_confirmed, ultrasonic_triggered
        )

        if run_advanced and self._tier_allows(PipelineStage.ADVANCED):
            if self.config.enabled_modules.get("weapon") and self.limiter.should_run(
                "weapon", inf.weapon_cooldown
            ):
                events.extend(self.weapon.detect(frame))
                ctx.stage_ran.append("weapon")

            if self.config.enabled_modules.get("fight") and self.limiter.should_run(
                "fight", inf.fight_cooldown
            ):
                events.extend(self.fight.detect_with_pose(frame))
                ctx.stage_ran.append("fight")

            if self.config.enabled_modules.get("mask") and self.limiter.should_run(
                "mask", inf.mask_cooldown
            ):
                events.extend(self.mask.detect(frame))
                ctx.stage_ran.append("mask")

        return self._package(events, ctx, servo_target)

    def _should_run_advanced(
        self,
        triggered: bool,
        ctx: PipelineContext,
        events: List[DetectionEvent],
        person_confirmed: bool,
        ultrasonic_triggered: bool,
    ) -> bool:
        if not self._needs_advanced():
            return False

        mode = self.config.pipeline.advanced_trigger

        if mode == "always" and triggered:
            return True
        if mode == "ultrasonic_only":
            return ultrasonic_triggered
        if mode == "person_only":
            return person_confirmed
        # conditional (default): ultrasonic OR behavioral escalation OR 2+ people
        if ultrasonic_triggered:
            return True
        if ctx.behavioral_escalated:
            return True
        if ctx.person_count >= self.config.pipeline.advanced_min_people:
            return True
        if person_confirmed and any(
            e.threat >= ThreatLevel.HIGH for e in events
        ):
            return True
        return person_confirmed and self.config.pipeline.advanced_on_person

    def _package(
        self,
        events: List[DetectionEvent],
        ctx: PipelineContext,
        servo_target: Optional[ServoTarget],
    ) -> Dict[str, Any]:
        level = self.scorer.aggregate(events) if events else ThreatLevel.CLEAR
        summary = self.scorer.latest_summary()

        tracking_info = {}
        if ctx.snapshot:
            tracking_info = {
                "person_count": ctx.snapshot.person_count,
                "crowd_density": round(ctx.snapshot.crowd_density, 4),
                "avg_speed": round(ctx.snapshot.avg_speed, 1),
                "max_speed": round(ctx.snapshot.max_speed, 1),
                "track_ids": list(ctx.snapshot.tracks.keys()),
            }

        servo = None
        if servo_target:
            servo = {
                "track_id": servo_target.track_id,
                "angle": round(servo_target.servo_angle, 1),
                "center": [round(servo_target.center_x, 1), round(servo_target.center_y, 1)],
            }

        return {
            "threat_level": int(level),
            "threat_label": summary.get("label", "CLEAR"),
            "events": summary.get("events", []),
            "should_stream": level >= ThreatLevel.HIGH,
            "should_record": level >= ThreatLevel.CRITICAL,
            "pipeline_stages": ctx.stage_ran,
            "tracking": tracking_info,
            "servo_target": servo,
        }
