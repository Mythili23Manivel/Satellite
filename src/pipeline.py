"""Closed-loop FDIR software-in-the-loop (SIL) orchestration pipeline.

Connects:
    Telemetry Acquisition -> Feature Extraction -> AI Anomaly Detection ->
    Fault Isolation -> Safety-Constrained Recovery Manager ->
    Simulated Recovery Execution (dry-run) -> Recovery Verification -> Normal/Safe Mode
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Deque, Dict, List, Optional

from src.detection.anomaly_detector import AnomalyDetector, AnomalyResult
from src.isolation.fault_classifier import FaultIsolator, IsolationResult
from src.recovery.recovery_manager import (
    RecoveryAction,
    RecoveryDecision,
    RecoveryManager,
    RecoveryPolicyConfig,
)
from src.recovery.verification import RecoveryVerifier, VerificationRecord
from src.telemetry.fault_injection import FaultInjector, FaultSpec
from src.telemetry.schema import (
    CHANNEL_SPECS,
    FaultType,
    HealthStatus,
    OperatingMode,
    Subsystem,
    evaluate_channel_status,
)
from src.telemetry.simulator import CubeSatTelemetrySimulator

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"


@dataclass
class FDIRStepOutput:
    telemetry: Dict[str, object]
    anomaly: AnomalyResult
    isolation: Optional[IsolationResult]
    decision: RecoveryDecision
    verification_event: Optional[VerificationRecord]
    subsystem_health: Dict[str, HealthStatus]
    executed_action: Optional[RecoveryAction]
    safe_mode_active: bool


class FDIRPipeline:
    """Stateful closed-loop FDIR orchestrator for SIL demos, tests, and evaluation."""

    def __init__(
        self,
        detector: Optional[AnomalyDetector] = None,
        isolator: Optional[FaultIsolator] = None,
        policy_config: Optional[RecoveryPolicyConfig] = None,
        seed: int = 42,
        run_id: str = "sil_live_001",
        auto_cycle_modes: bool = True,
        enable_auto_recovery: bool = True,
    ) -> None:
        self.detector = detector or AnomalyDetector.load(
            MODELS_DIR / "isolation_forest.joblib"
        )
        self.isolator = isolator or FaultIsolator.load(
            MODELS_DIR / "fault_classifier.joblib"
        )
        self.policy_config = policy_config or RecoveryPolicyConfig()
        self.recovery_manager = RecoveryManager(self.policy_config)
        self.verifier = RecoveryVerifier(
            window_steps=self.policy_config.verification_window_steps
        )
        self.simulator = CubeSatTelemetrySimulator(
            seed=seed,
            run_id=run_id,
            initial_mode=OperatingMode.NORMAL,
            auto_cycle_modes=auto_cycle_modes,
            fault_injector=FaultInjector(),
        )
        self.enable_auto_recovery = enable_auto_recovery
        self._buffer: Deque[Dict[str, float]] = deque(maxlen=12)
        self.timeline: List[Dict[str, object]] = []
        self.event_log: List[Dict[str, object]] = []

    def reset(
        self,
        seed: Optional[int] = None,
        run_id: Optional[str] = None,
        initial_mode: OperatingMode = OperatingMode.NORMAL,
    ) -> None:
        self.simulator.reset(seed=seed, run_id=run_id, initial_mode=initial_mode, clear_faults=True)
        self.recovery_manager.reset()
        self.verifier.reset()
        self._buffer.clear()
        self.timeline.clear()
        self.event_log.clear()

    def inject_fault(self, spec: FaultSpec) -> None:
        self.simulator.fault_injector.add_fault(spec)
        self.event_log.append(
            {
                "step": self.simulator.state.step,
                "category": "FAULT_INJECTED",
                "subsystem": spec.subsystem.value if spec.subsystem else "None",
                "detail": (
                    f"Injected {spec.fault_type.value} "
                    f"(severity={spec.severity:.2f}, duration={spec.duration_steps}s, "
                    f"unrecoverable={spec.unrecoverable})"
                ),
            }
        )

    def _compute_subsystem_health(
        self,
        sample: Dict[str, object],
        isolation: Optional[IsolationResult],
        anomaly: AnomalyResult,
    ) -> Dict[str, HealthStatus]:
        rank = {
            HealthStatus.NORMAL: 0,
            HealthStatus.WARNING: 1,
            HealthStatus.CRITICAL: 2,
            HealthStatus.OFFLINE: 3,
        }
        health: Dict[str, HealthStatus] = {s.value: HealthStatus.NORMAL for s in Subsystem}
        for ch, spec in CHANNEL_SPECS.items():
            val = float(sample[ch])  # type: ignore[arg-type]
            st = evaluate_channel_status(ch, val)
            key = spec.subsystem.value
            if rank[st] > rank[health[key]]:
                health[key] = st
        if (
            anomaly.is_anomaly
            and isolation is not None
            and isolation.affected_subsystem is not None
        ):
            key = isolation.affected_subsystem.value
            if rank[isolation.severity] > rank[health[key]]:
                health[key] = isolation.severity
        return health

    def _execute_simulated_recovery(self, decision: RecoveryDecision, pre_score: float) -> None:
        """Execute a predefined recovery action strictly in simulation dry-run mode."""
        step = decision.step
        action = decision.action
        sub = decision.target_subsystem

        if action == RecoveryAction.SAFE_MODE:
            self.simulator.enter_safe_mode()
            self.event_log.append(
                {
                    "step": step,
                    "category": "SAFE_MODE",
                    "subsystem": sub.value if sub else "SPACECRAFT",
                    "detail": f"[SIM DRY-RUN] Entered SAFE_MODE: {decision.reason}",
                }
            )
            return

        if sub is None:
            return

        # Attempt to clear active simulated fault on targeted subsystem
        outcome = self.simulator.fault_injector.clear_for_subsystem(sub)
        status_note = (
            "fault cleared in simulation"
            if outcome["cleared"]
            else "fault resisted recovery (simulated unrecoverable/persistent)"
            if outcome["blocked_unrecoverable"]
            else "no matching active fault cleared"
        )
        self.event_log.append(
            {
                "step": step,
                "category": "RECOVERY_ACTION",
                "subsystem": sub.value,
                "detail": f"[SIM DRY-RUN] {action.value} -> {status_note}",
            }
        )
        self.verifier.start_verification(
            action_step=step,
            action=action,
            subsystem=sub,
            fault_type=decision.fault_type,
            pre_recovery_score=pre_score,
        )

    def step(self) -> FDIRStepOutput:
        # 1. Acquire simulated telemetry frame
        record = self.simulator.step()
        step_num = int(record["step"])  # type: ignore[arg-type]
        numeric_sample = {
            ch: float(record[ch]) for ch in CHANNEL_SPECS.keys()  # type: ignore[arg-type]
        }
        self._buffer.append(numeric_sample)
        window_list = list(self._buffer)

        # 2. AI Anomaly Detection (advisory only)
        anomaly = self.detector.predict_sample(window_list)

        # 3. Fault Isolation (run when anomalous or under active verification)
        isolation: Optional[IsolationResult] = None
        if anomaly.is_anomaly or self.verifier.active_record is not None:
            isolation = self.isolator.isolate_sample(
                window_list, anomaly_tier=anomaly.severity_tier
            )

        # 4. Recovery Verification update (for previously executed action)
        executed_action: Optional[RecoveryAction] = None
        verification_event = self.verifier.update(
            step=step_num,
            sample=numeric_sample,
            anomaly_score=anomaly.anomaly_score,
            is_anomaly=anomaly.is_anomaly,
        )
        if verification_event is not None:
            self.event_log.append(
                {
                    "step": step_num,
                    "category": f"VERIFICATION_{verification_event.status.value}",
                    "subsystem": (
                        verification_event.subsystem.value
                        if verification_event.subsystem
                        else "GLOBAL"
                    ),
                    "detail": verification_event.summary,
                }
            )
            esc_decision = self.recovery_manager.register_verification_outcome(
                subsystem=verification_event.subsystem,
                succeeded=verification_event.status.value == "VERIFIED_SUCCESS",
                step=step_num,
            )
            if esc_decision is not None and esc_decision.action == RecoveryAction.SAFE_MODE:
                executed_action = RecoveryAction.SAFE_MODE
                self._execute_simulated_recovery(esc_decision, anomaly.anomaly_score)

        # 5. Safety-Constrained Deterministic Recovery Decision
        if self.enable_auto_recovery:
            decision = self.recovery_manager.evaluate(
                step=step_num,
                sample=numeric_sample,
                anomaly=anomaly,
                isolation=isolation,
            )
            if decision.approved and decision.action != RecoveryAction.NONE:
                executed_action = decision.action
                self._execute_simulated_recovery(decision, anomaly.anomaly_score)
        else:
            decision = RecoveryDecision(
                step=step_num,
                action=RecoveryAction.NONE,
                target_subsystem=isolation.affected_subsystem if isolation else None,
                fault_type=isolation.predicted_fault if isolation else FaultType.NOMINAL,
                confidence=isolation.confidence if isolation else 0.0,
                persistence_count=0,
                approved=False,
                reason="Auto-recovery disabled (monitor-only mode).",
            )

        # 6. Compute subsystem health status map
        subsystem_health = self._compute_subsystem_health(record, isolation, anomaly)

        # Append flattened row for charts & reporting
        row = dict(record)
        row["anomaly_score"] = anomaly.anomaly_score
        row["anomaly_threshold"] = anomaly.threshold
        row["pred_anomaly"] = int(anomaly.is_anomaly)
        row["severity_tier"] = anomaly.severity_tier.value
        row["pred_fault"] = isolation.predicted_fault.value if isolation else "nominal"
        row["pred_subsystem"] = (
            isolation.affected_subsystem.value
            if (isolation and isolation.affected_subsystem)
            else "None"
        )
        row["isolation_confidence"] = isolation.confidence if isolation else 0.0
        row["recovery_action"] = executed_action.value if executed_action else "NONE"
        row["safe_mode_active"] = self.recovery_manager.safe_mode_active
        self.timeline.append(row)

        return FDIRStepOutput(
            telemetry=record,
            anomaly=anomaly,
            isolation=isolation,
            decision=decision,
            verification_event=verification_event,
            subsystem_health=subsystem_health,
            executed_action=executed_action,
            safe_mode_active=self.recovery_manager.safe_mode_active,
        )
