"""Deterministic, safety-constrained CubeSat recovery decision manager.

CRITICAL SAFETY ARCHITECTURE:
- Machine Learning models NEVER directly command subsystems or hardware.
- Only this deterministic, rule-based policy engine can approve a predefined recovery action.
- Every action in this prototype executes strictly in SIMULATION_DRY_RUN mode.
- No physical reset, power-switching, or bus commands are ever sent to connected hardware.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

from src.detection.anomaly_detector import AnomalyResult
from src.isolation.fault_classifier import IsolationResult
from src.telemetry.schema import FaultType, HealthStatus, Subsystem


class SafetyGateError(RuntimeError):
    """Raised if any caller attempts non-simulated hardware actuation in SIL prototype."""


class RecoveryAction(str, Enum):
    NONE = "NONE"
    SUBSYSTEM_RESET = "SUBSYSTEM_RESET"
    COMM_REINIT = "COMM_REINIT"
    SENSOR_REINIT = "SENSOR_REINIT"
    CONFIG_RESTORE = "CONFIG_RESTORE"
    SAFE_MODE = "SAFE_MODE"


APPROVED_ACTIONS = {
    RecoveryAction.NONE,
    RecoveryAction.SUBSYSTEM_RESET,
    RecoveryAction.COMM_REINIT,
    RecoveryAction.SENSOR_REINIT,
    RecoveryAction.CONFIG_RESTORE,
    RecoveryAction.SAFE_MODE,
}

# Predefined, validated deterministic recovery policy mapping
# (FaultType -> primary approved recovery action)
RECOVERY_POLICY_TABLE: Dict[FaultType, RecoveryAction] = {
    FaultType.VOLTAGE_DROP: RecoveryAction.SAFE_MODE,  # Brownout protection first
    FaultType.EXCESSIVE_CURRENT: RecoveryAction.SUBSYSTEM_RESET,
    FaultType.TEMPERATURE_EXCURSION: RecoveryAction.CONFIG_RESTORE,  # Heater/duty-cycle restore
    FaultType.SENSOR_DRIFT: RecoveryAction.SENSOR_REINIT,
    FaultType.COMM_INTERRUPTION: RecoveryAction.COMM_REINIT,
    FaultType.PROCESSOR_HANG: RecoveryAction.SUBSYSTEM_RESET,
    FaultType.MEMORY_ANOMALY: RecoveryAction.CONFIG_RESTORE,
    FaultType.UNRESPONSIVE_NODE: RecoveryAction.SUBSYSTEM_RESET,
}


@dataclass
class RecoveryPolicyConfig:
    execution_mode: str = "SIMULATION_DRY_RUN"
    persistence_threshold: int = 3
    confidence_threshold: float = 0.55
    max_retries_per_subsystem: int = 2
    cooldown_steps: int = 6
    verification_window_steps: int = 6
    escalate_on_critical_voltage: float = 6.25


@dataclass
class RecoveryDecision:
    step: int
    action: RecoveryAction
    target_subsystem: Optional[Subsystem]
    fault_type: FaultType
    confidence: float
    persistence_count: int
    approved: bool
    reason: str
    gate_checks: Dict[str, bool] = field(default_factory=dict)
    execution_mode: str = "SIMULATION_DRY_RUN"


class RecoveryManager:
    """Deterministic safety policy engine governing simulated FDIR recovery actions."""

    def __init__(self, config: Optional[RecoveryPolicyConfig] = None) -> None:
        self.config = config or RecoveryPolicyConfig()
        if self.config.execution_mode != "SIMULATION_DRY_RUN":
            raise SafetyGateError(
                "Hardware actuation is disabled in this SIL research prototype. "
                "execution_mode must remain 'SIMULATION_DRY_RUN'."
            )
        self.consecutive_anomalies: int = 0
        self.retry_counts: Dict[str, int] = {}
        self.last_action_step: Dict[str, int] = {}
        self.safe_mode_active: bool = False
        self.awaiting_verification: bool = False
        self.decision_log: List[RecoveryDecision] = []

    def reset(self) -> None:
        self.consecutive_anomalies = 0
        self.retry_counts.clear()
        self.last_action_step.clear()
        self.safe_mode_active = False
        self.awaiting_verification = False
        self.decision_log.clear()

    def register_verification_outcome(
        self,
        subsystem: Optional[Subsystem],
        succeeded: bool,
        step: int,
    ) -> Optional[RecoveryDecision]:
        """Update internal retry state after recovery verification completes."""
        self.awaiting_verification = False
        key = subsystem.value if subsystem else "GLOBAL"
        if succeeded:
            self.retry_counts[key] = 0
            self.consecutive_anomalies = 0
            return None

        # Failed verification: check if retry budget is exhausted -> escalate to SAFE_MODE
        retries = self.retry_counts.get(key, 0)
        if retries >= self.config.max_retries_per_subsystem:
            self.safe_mode_active = True
            decision = RecoveryDecision(
                step=step,
                action=RecoveryAction.SAFE_MODE,
                target_subsystem=subsystem,
                fault_type=FaultType.NOMINAL,
                confidence=1.0,
                persistence_count=self.consecutive_anomalies,
                approved=True,
                reason=(
                    f"Verification FAILED after {retries} retry attempt(s) on {key}; "
                    "escalating spacecraft simulation to SAFE_MODE."
                ),
                gate_checks={
                    "retry_limit_exhausted": True,
                    "policy_whitelist": True,
                    "dry_run_only": True,
                },
                execution_mode=self.config.execution_mode,
            )
            self.decision_log.append(decision)
            return decision
        return None

    def evaluate(
        self,
        step: int,
        sample: Dict[str, float],
        anomaly: AnomalyResult,
        isolation: Optional[IsolationResult],
    ) -> RecoveryDecision:
        """Apply deterministic safety gates and return an approved (or withheld) action."""
        if self.config.execution_mode != "SIMULATION_DRY_RUN":
            raise SafetyGateError("Non-simulated hardware execution is prohibited.")

        # Hold state if already in safe mode (requires operator reset in SIL)
        if self.safe_mode_active:
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=None,
                fault_type=FaultType.NOMINAL,
                confidence=0.0,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason="System is latched in simulated SAFE_MODE; awaiting operator review/reset.",
                gate_checks={"safe_mode_hold": True},
            )

        # Do not issue overlapping recovery actions while verifying the previous action
        if self.awaiting_verification:
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=isolation.affected_subsystem if isolation else None,
                fault_type=isolation.predicted_fault if isolation else FaultType.NOMINAL,
                confidence=isolation.confidence if isolation else 0.0,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason="Previous recovery action is under post-recovery verification.",
                gate_checks={"verification_in_progress": True},
            )

        # Update fault persistence counter
        if anomaly.is_anomaly:
            self.consecutive_anomalies += 1
        else:
            self.consecutive_anomalies = 0
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=None,
                fault_type=FaultType.NOMINAL,
                confidence=1.0,
                persistence_count=0,
                approved=False,
                reason="Telemetry within nominal envelope.",
                gate_checks={"anomaly_detected": False},
            )

        # Safety Gate 1: Fault persistence check
        persistence_ok = self.consecutive_anomalies >= self.config.persistence_threshold
        if not persistence_ok:
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=isolation.affected_subsystem if isolation else None,
                fault_type=isolation.predicted_fault if isolation else FaultType.NOMINAL,
                confidence=isolation.confidence if isolation else 0.0,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason=(
                    f"Persistence check pending ({self.consecutive_anomalies}/"
                    f"{self.config.persistence_threshold} consecutive anomalies)."
                ),
                gate_checks={"persistence_ok": False},
            )

        # Safety Gate 2: Direct hardware-safety precondition for severe brownout
        if sample.get("bus_voltage_v", 8.0) <= self.config.escalate_on_critical_voltage:
            self.safe_mode_active = True
            decision = RecoveryDecision(
                step=step,
                action=RecoveryAction.SAFE_MODE,
                target_subsystem=Subsystem.EPS,
                fault_type=FaultType.VOLTAGE_DROP,
                confidence=1.0,
                persistence_count=self.consecutive_anomalies,
                approved=True,
                reason=(
                    f"Critical bus voltage ({sample['bus_voltage_v']:.2f}V <= "
                    f"{self.config.escalate_on_critical_voltage:.2f}V); immediate SAFE_MODE."
                ),
                gate_checks={
                    "persistence_ok": True,
                    "critical_brownout_guard": True,
                    "policy_whitelist": True,
                    "dry_run_only": True,
                },
            )
            self.decision_log.append(decision)
            return decision

        # Safety Gate 3: Isolation confidence threshold
        if (
            isolation is None
            or isolation.predicted_fault == FaultType.NOMINAL
            or isolation.affected_subsystem is None
        ):
            # Persistent severe unisolated anomaly -> escalate conservatively
            if self.consecutive_anomalies >= self.config.persistence_threshold * 3:
                self.safe_mode_active = True
                decision = RecoveryDecision(
                    step=step,
                    action=RecoveryAction.SAFE_MODE,
                    target_subsystem=None,
                    fault_type=FaultType.NOMINAL,
                    confidence=0.0,
                    persistence_count=self.consecutive_anomalies,
                    approved=True,
                    reason=(
                        "Unisolated persistent anomaly exceeded safe escalation limit; "
                        "entering simulated SAFE_MODE."
                    ),
                    gate_checks={"persistence_ok": True, "unisolated_escalation": True},
                )
                self.decision_log.append(decision)
                return decision
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=None,
                fault_type=FaultType.NOMINAL,
                confidence=isolation.confidence if isolation else 0.0,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason="Anomaly persistent, awaiting confident fault isolation.",
                gate_checks={"persistence_ok": True, "isolation_ok": False},
            )

        confidence_ok = isolation.confidence >= self.config.confidence_threshold
        if not confidence_ok:
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=isolation.affected_subsystem,
                fault_type=isolation.predicted_fault,
                confidence=isolation.confidence,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason=(
                    f"Confidence below safety threshold ({isolation.confidence:.2f} < "
                    f"{self.config.confidence_threshold:.2f}); holding action."
                ),
                gate_checks={"persistence_ok": True, "confidence_ok": False},
            )

        sub_key = isolation.affected_subsystem.value

        # Safety Gate 4: Cooldown check
        last_step = self.last_action_step.get(sub_key)
        cooldown_ok = (
            last_step is None or (step - last_step) >= self.config.cooldown_steps
        )
        if not cooldown_ok:
            remaining = self.config.cooldown_steps - (step - last_step)  # type: ignore[operator]
            return RecoveryDecision(
                step=step,
                action=RecoveryAction.NONE,
                target_subsystem=isolation.affected_subsystem,
                fault_type=isolation.predicted_fault,
                confidence=isolation.confidence,
                persistence_count=self.consecutive_anomalies,
                approved=False,
                reason=f"Cooldown active on {sub_key} ({remaining} step(s) remaining).",
                gate_checks={
                    "persistence_ok": True,
                    "confidence_ok": True,
                    "cooldown_ok": False,
                },
            )

        # Safety Gate 5: Retry limit check
        retries = self.retry_counts.get(sub_key, 0)
        if retries >= self.config.max_retries_per_subsystem:
            self.safe_mode_active = True
            decision = RecoveryDecision(
                step=step,
                action=RecoveryAction.SAFE_MODE,
                target_subsystem=isolation.affected_subsystem,
                fault_type=isolation.predicted_fault,
                confidence=isolation.confidence,
                persistence_count=self.consecutive_anomalies,
                approved=True,
                reason=(
                    f"Retry limit ({self.config.max_retries_per_subsystem}) reached for "
                    f"{sub_key}; escalating to simulated SAFE_MODE."
                ),
                gate_checks={
                    "persistence_ok": True,
                    "confidence_ok": True,
                    "cooldown_ok": True,
                    "retry_limit_exhausted": True,
                    "policy_whitelist": True,
                },
            )
            self.decision_log.append(decision)
            return decision

        # Safety Gate 6: Policy whitelist lookup (deterministic only!)
        action = RECOVERY_POLICY_TABLE.get(
            isolation.predicted_fault, RecoveryAction.SAFE_MODE
        )
        # Never reset EPS blindly under critical voltage drop — enforce SAFE_MODE
        if (
            isolation.predicted_fault == FaultType.VOLTAGE_DROP
            and isolation.severity == HealthStatus.CRITICAL
        ):
            action = RecoveryAction.SAFE_MODE

        policy_ok = action in APPROVED_ACTIONS
        if not policy_ok:
            raise SafetyGateError(f"Unapproved recovery action requested: {action}")

        self.last_action_step[sub_key] = step
        if action == RecoveryAction.SAFE_MODE:
            self.safe_mode_active = True
        else:
            self.retry_counts[sub_key] = retries + 1
            self.awaiting_verification = True

        decision = RecoveryDecision(
            step=step,
            action=action,
            target_subsystem=isolation.affected_subsystem,
            fault_type=isolation.predicted_fault,
            confidence=isolation.confidence,
            persistence_count=self.consecutive_anomalies,
            approved=True,
            reason=(
                f"Policy approved {action.value} for {isolation.predicted_fault.value} "
                f"on {sub_key} (attempt {self.retry_counts.get(sub_key, 1)}/"
                f"{self.config.max_retries_per_subsystem}, dry-run simulation)."
            ),
            gate_checks={
                "persistence_ok": True,
                "confidence_ok": True,
                "cooldown_ok": True,
                "retry_limit_ok": True,
                "policy_whitelist": True,
                "dry_run_only": True,
            },
            execution_mode=self.config.execution_mode,
        )
        self.decision_log.append(decision)
        return decision
