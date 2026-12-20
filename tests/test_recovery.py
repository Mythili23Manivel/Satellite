"""Unit tests for deterministic safety-constrained recovery and verification."""

from __future__ import annotations

import pytest

from src.detection.anomaly_detector import AnomalyResult
from src.isolation.fault_classifier import IsolationResult
from src.recovery.recovery_manager import (
    RecoveryAction,
    RecoveryManager,
    RecoveryPolicyConfig,
    SafetyGateError,
)
from src.recovery.verification import RecoveryVerifier, VerificationStatus
from src.telemetry.schema import FaultType, HealthStatus, Subsystem


def _anom(score: float = 0.25, is_anom: bool = True) -> AnomalyResult:
    return AnomalyResult(
        anomaly_score=score,
        threshold=0.05,
        is_anomaly=is_anom,
        severity_tier=HealthStatus.CRITICAL if is_anom else HealthStatus.NORMAL,
        model_name="isolation_forest",
        z_scores={},
    )


def _iso(ft: FaultType, sub: Subsystem, conf: float = 0.85) -> IsolationResult:
    return IsolationResult(
        predicted_fault=ft,
        ml_predicted_fault=ft,
        affected_subsystem=sub,
        confidence=conf,
        ml_confidence=conf,
        rule_match_score=0.8,
        severity=HealthStatus.WARNING,
        class_probabilities={},
        supporting_indicators=[],
        rule_notes=[],
    )


def test_hardware_execution_mode_is_blocked() -> None:
    with pytest.raises(SafetyGateError):
        RecoveryManager(RecoveryPolicyConfig(execution_mode="HARDWARE_LIVE"))


def test_persistence_confidence_cooldown_and_retry_gates() -> None:
    cfg = RecoveryPolicyConfig(
        persistence_threshold=3,
        confidence_threshold=0.6,
        max_retries_per_subsystem=2,
        cooldown_steps=5,
    )
    mgr = RecoveryManager(cfg)
    nom_sample = {"bus_voltage_v": 8.0}
    iso_ok = _iso(FaultType.COMM_INTERRUPTION, Subsystem.COMMUNICATION, conf=0.88)

    # Persistence gate blocks first 2 anomalies
    d1 = mgr.evaluate(1, nom_sample, _anom(), iso_ok)
    d2 = mgr.evaluate(2, nom_sample, _anom(), iso_ok)
    assert d1.action == RecoveryAction.NONE
    assert d2.action == RecoveryAction.NONE

    # Confidence gate blocks low-confidence prediction even when persistent
    d_low = mgr.evaluate(3, nom_sample, _anom(), _iso(FaultType.COMM_INTERRUPTION, Subsystem.COMMUNICATION, conf=0.3))
    assert d_low.action == RecoveryAction.NONE
    assert d_low.gate_checks.get("confidence_ok") is False

    # Passing all gates approves COMM_REINIT in SIMULATION_DRY_RUN
    d_ok = mgr.evaluate(4, nom_sample, _anom(), iso_ok)
    assert d_ok.approved is True
    assert d_ok.action == RecoveryAction.COMM_REINIT
    assert d_ok.execution_mode == "SIMULATION_DRY_RUN"

    # Simulate failed verification -> cooldown blocks step 6, allows attempt 2 at step 10
    esc = mgr.register_verification_outcome(Subsystem.COMMUNICATION, succeeded=False, step=9)
    assert esc is None  # 1 retry left
    d_cool = mgr.evaluate(6, nom_sample, _anom(), iso_ok)
    assert d_cool.action == RecoveryAction.NONE

    d_retry2 = mgr.evaluate(10, nom_sample, _anom(), iso_ok)
    assert d_retry2.action == RecoveryAction.COMM_REINIT

    # Second failed verification exhausts retries -> escalates to SAFE_MODE
    esc2 = mgr.register_verification_outcome(Subsystem.COMMUNICATION, succeeded=False, step=16)
    assert esc2 is not None
    assert esc2.action == RecoveryAction.SAFE_MODE
    assert mgr.safe_mode_active is True


def test_critical_brownout_triggers_immediate_safe_mode() -> None:
    mgr = RecoveryManager(RecoveryPolicyConfig(persistence_threshold=1, escalate_on_critical_voltage=6.25))
    d = mgr.evaluate(5, {"bus_voltage_v": 5.9}, _anom(), _iso(FaultType.VOLTAGE_DROP, Subsystem.EPS, 0.9))
    assert d.action == RecoveryAction.SAFE_MODE
    assert mgr.safe_mode_active is True


def test_recovery_verifier_success_and_failure() -> None:
    ver = RecoveryVerifier(window_steps=4)
    ver.start_verification(10, RecoveryAction.COMM_REINIT, Subsystem.COMMUNICATION, FaultType.COMM_INTERRUPTION, 0.25)
    healthy = {"comm_rssi_dbm": -70.0, "packet_loss_pct": 1.0}
    res = None
    for s in range(11, 15):
        res = ver.update(s, healthy, anomaly_score=-0.05, is_anomaly=False)
    assert res is not None
    assert res.status == VerificationStatus.VERIFIED_SUCCESS
    assert res.recovery_time_steps == 4

    ver.start_verification(20, RecoveryAction.COMM_REINIT, Subsystem.COMMUNICATION, FaultType.COMM_INTERRUPTION, 0.25)
    bad = {"comm_rssi_dbm": -105.0, "packet_loss_pct": 75.0}
    res_fail = None
    for s in range(21, 25):
        res_fail = ver.update(s, bad, anomaly_score=0.30, is_anomaly=True)
    assert res_fail is not None
    assert res_fail.status == VerificationStatus.VERIFIED_FAILED
