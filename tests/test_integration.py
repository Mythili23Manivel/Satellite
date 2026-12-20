"""End-to-end integration tests for the complete closed-loop FDIR workflow."""

from __future__ import annotations

from src.pipeline import FDIRPipeline
from src.recovery.recovery_manager import RecoveryAction, RecoveryPolicyConfig
from src.recovery.verification import VerificationStatus
from src.telemetry.fault_injection import FaultSpec
from src.telemetry.schema import FaultType


def test_end_to_end_recoverable_fault_cycle() -> None:
    pipe = FDIRPipeline(
        policy_config=RecoveryPolicyConfig(),
        seed=2026,
        run_id="int_rec_comm",
        auto_cycle_modes=True,
        enable_auto_recovery=True,
    )
    # 1. Nominal operation warm-up
    for _ in range(20):
        out = pipe.step()
    assert not out.safe_mode_active

    # 2. Inject recoverable communication interruption
    pipe.inject_fault(
        FaultSpec(
            fault_type=FaultType.COMM_INTERRUPTION,
            start_step=20,
            duration_steps=50,
            severity=1.1,
            persistent=True,
            unrecoverable=False,
        )
    )

    actions = []
    for _ in range(40):
        out = pipe.step()
        if out.executed_action is not None:
            actions.append(out.executed_action)

    # 3. Verify complete cycle: detected -> isolated -> recovered -> verified
    assert RecoveryAction.COMM_REINIT in actions
    assert any(v.status == VerificationStatus.VERIFIED_SUCCESS for v in pipe.verifier.history)
    assert not pipe.recovery_manager.safe_mode_active


def test_end_to_end_unrecoverable_fault_escalates_to_safe_mode() -> None:
    pipe = FDIRPipeline(
        policy_config=RecoveryPolicyConfig(max_retries_per_subsystem=2, cooldown_steps=6),
        seed=2027,
        run_id="int_unrec_proc",
        auto_cycle_modes=True,
        enable_auto_recovery=True,
    )
    for _ in range(20):
        pipe.step()

    pipe.inject_fault(
        FaultSpec(
            fault_type=FaultType.PROCESSOR_HANG,
            start_step=20,
            duration_steps=80,
            severity=1.2,
            persistent=True,
            unrecoverable=True,
        )
    )

    for _ in range(60):
        pipe.step()

    assert pipe.recovery_manager.safe_mode_active is True
    assert any(v.status == VerificationStatus.VERIFIED_FAILED for v in pipe.verifier.history)
    assert any(d.action == RecoveryAction.SAFE_MODE for d in pipe.recovery_manager.decision_log)
