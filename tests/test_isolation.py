"""Unit tests for fault classification and subsystem isolation."""

from __future__ import annotations

from pathlib import Path

from src.isolation.fault_classifier import FaultIsolator
from src.telemetry.fault_injection import FaultInjector, FaultSpec
from src.telemetry.schema import FAULT_SUBSYSTEM_MAP, FaultType, HealthStatus, Subsystem
from src.telemetry.simulator import CubeSatTelemetrySimulator

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "fault_classifier.joblib"


def test_isolator_returns_complete_metadata() -> None:
    iso = FaultIsolator.load(MODEL_PATH)
    sim = CubeSatTelemetrySimulator(
        seed=301,
        run_id="iso_check",
        fault_injector=FaultInjector(
            [FaultSpec(FaultType.EXCESSIVE_CURRENT, start_step=5, duration_steps=25, severity=1.2)]
        ),
    )
    df = sim.generate_run(20)
    window = df.to_dict(orient="records")
    res = iso.isolate_sample(window, anomaly_tier=HealthStatus.CRITICAL)

    assert res.predicted_fault == FaultType.EXCESSIVE_CURRENT
    assert res.affected_subsystem == Subsystem.EPS
    assert 0.0 <= res.confidence <= 1.0
    assert 0.0 <= res.rule_match_score <= 1.0
    assert len(res.supporting_indicators) >= 3
    assert isinstance(res.rule_notes, list)


def test_isolator_subsystem_accuracy_across_sample_faults() -> None:
    iso = FaultIsolator.load(MODEL_PATH)
    correct = 0
    for idx, ft in enumerate(FAULT_SUBSYSTEM_MAP.keys()):
        sim = CubeSatTelemetrySimulator(
            seed=700 + idx * 11,
            run_id=f"iso_{ft.value}",
            fault_injector=FaultInjector(
                [FaultSpec(ft, start_step=5, duration_steps=25, severity=1.1)]
            ),
        )
        df = sim.generate_run(25)
        res = iso.isolate_sample(df.to_dict(orient="records"), anomaly_tier=HealthStatus.WARNING)
        if res.affected_subsystem == FAULT_SUBSYSTEM_MAP[ft]:
            correct += 1
    assert correct >= 7  # At least 7/8 exact subsystem isolations on single snapshot
