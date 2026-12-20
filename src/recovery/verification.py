"""Post-recovery verification tracker for simulated CubeSat FDIR actions."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

from src.recovery.recovery_manager import RecoveryAction
from src.telemetry.schema import (
    CHANNEL_SPECS,
    FaultType,
    HealthStatus,
    Subsystem,
    evaluate_channel_status,
)


class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    VERIFIED_FAILED = "VERIFIED_FAILED"


@dataclass
class VerificationRecord:
    action_step: int
    action: RecoveryAction
    subsystem: Optional[Subsystem]
    fault_type: FaultType
    pre_recovery_score: float
    window_steps: int
    status: VerificationStatus = VerificationStatus.PENDING
    completed_step: Optional[int] = None
    recovery_time_steps: Optional[int] = None
    observed_scores: List[float] = field(default_factory=list)
    observed_anomalies: List[bool] = field(default_factory=list)
    observed_sub_statuses: List[HealthStatus] = field(default_factory=list)
    summary: str = "Awaiting post-recovery telemetry..."


class RecoveryVerifier:
    """Monitors post-recovery telemetry windows and logs recovery success/failure."""

    def __init__(self, window_steps: int = 6) -> None:
        self.window_steps = max(3, int(window_steps))
        self.active_record: Optional[VerificationRecord] = None
        self.history: List[VerificationRecord] = []

    def reset(self) -> None:
        self.active_record = None
        self.history.clear()

    def start_verification(
        self,
        action_step: int,
        action: RecoveryAction,
        subsystem: Optional[Subsystem],
        fault_type: FaultType,
        pre_recovery_score: float,
    ) -> VerificationRecord:
        record = VerificationRecord(
            action_step=action_step,
            action=action,
            subsystem=subsystem,
            fault_type=fault_type,
            pre_recovery_score=round(float(pre_recovery_score), 5),
            window_steps=self.window_steps,
        )
        self.active_record = record
        return record

    def _subsystem_status(
        self,
        sample: Dict[str, float],
        subsystem: Optional[Subsystem],
    ) -> HealthStatus:
        if subsystem is None:
            return HealthStatus.NORMAL
        worst = HealthStatus.NORMAL
        order = {
            HealthStatus.NORMAL: 0,
            HealthStatus.WARNING: 1,
            HealthStatus.CRITICAL: 2,
            HealthStatus.OFFLINE: 3,
        }
        for ch, spec in CHANNEL_SPECS.items():
            if spec.subsystem == subsystem:
                st = evaluate_channel_status(ch, float(sample[ch]))
                if order[st] > order[worst]:
                    worst = st
        return worst

    def update(
        self,
        step: int,
        sample: Dict[str, float],
        anomaly_score: float,
        is_anomaly: bool,
    ) -> Optional[VerificationRecord]:
        """Consume one subsequent telemetry frame; return finished record if complete."""
        rec = self.active_record
        if rec is None:
            return None

        sub_status = self._subsystem_status(sample, rec.subsystem)
        rec.observed_scores.append(round(float(anomaly_score), 5))
        rec.observed_anomalies.append(bool(is_anomaly))
        rec.observed_sub_statuses.append(sub_status)

        if len(rec.observed_scores) < rec.window_steps:
            return None

        # Evaluate the tail half of the observation window to allow transient settling
        tail_n = max(2, rec.window_steps // 2)
        tail_anomalies = rec.observed_anomalies[-tail_n:]
        tail_statuses = rec.observed_sub_statuses[-tail_n:]
        tail_avg_score = sum(rec.observed_scores[-tail_n:]) / tail_n

        no_critical = all(s != HealthStatus.CRITICAL for s in tail_statuses)
        anomaly_cleared = sum(tail_anomalies) == 0
        improved_score = tail_avg_score < max(rec.pre_recovery_score * 0.72, 0.01)

        succeeded = bool(no_critical and (anomaly_cleared or improved_score and all(s == HealthStatus.NORMAL for s in tail_statuses)))
        rec.completed_step = step
        rec.recovery_time_steps = step - rec.action_step

        if succeeded:
            rec.status = VerificationStatus.VERIFIED_SUCCESS
            rec.summary = (
                f"Recovery VERIFIED in {rec.recovery_time_steps} step(s): "
                f"score {rec.pre_recovery_score:.3f} → {tail_avg_score:.3f}, "
                f"subsystem healthy."
            )
        else:
            rec.status = VerificationStatus.VERIFIED_FAILED
            rec.summary = (
                f"Recovery FAILED after {rec.recovery_time_steps} step(s): "
                f"abnormal telemetry persisted (avg score {tail_avg_score:.3f})."
            )

        self.history.append(rec)
        self.active_record = None
        return rec
