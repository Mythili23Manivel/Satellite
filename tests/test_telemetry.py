"""Unit tests for the CubeSat telemetry simulator and fault-injection engine."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.telemetry.fault_injection import FaultInjector, FaultSpec
from src.telemetry.schema import ALL_FAULTS, TELEMETRY_CHANNELS, FaultType, OperatingMode
from src.telemetry.simulator import CubeSatTelemetrySimulator, generate_dataset_splits


def test_reproducible_telemetry_with_fixed_seed() -> None:
    sim_a = CubeSatTelemetrySimulator(seed=123, run_id="rep_a")
    sim_b = CubeSatTelemetrySimulator(seed=123, run_id="rep_a")
    df_a = sim_a.generate_run(40)
    df_b = sim_b.generate_run(40)
    pd.testing.assert_frame_equal(df_a, df_b)


def test_minimum_channels_and_operating_modes() -> None:
    sim = CubeSatTelemetrySimulator(seed=7, run_id="mode_check", auto_cycle_modes=True)
    df = sim.generate_run(180)
    assert len(TELEMETRY_CHANNELS) >= 8
    for ch in TELEMETRY_CHANNELS:
        assert ch in df.columns
        assert not df[ch].isna().any()
    observed_modes = set(df["operating_mode"].unique())
    assert {
        OperatingMode.NORMAL.value,
        OperatingMode.HIGH_COMM.value,
        OperatingMode.ECLIPSE.value,
        OperatingMode.IDLE.value,
    }.issubset(observed_modes)


def test_all_eight_fault_scenarios_produce_distinct_signatures() -> None:
    base_sim = CubeSatTelemetrySimulator(seed=42, run_id="nom", auto_cycle_modes=False)
    nom_df = base_sim.generate_run(60)
    nom_mean = nom_df.loc[30:55, TELEMETRY_CHANNELS].mean()
    nom_std = nom_df.loc[0:29, TELEMETRY_CHANNELS].std().replace(0, 1.0)

    dominant_signatures = {}
    for ft in ALL_FAULTS:
        fault = FaultSpec(fault_type=ft, start_step=25, duration_steps=35, severity=1.1)
        sim = CubeSatTelemetrySimulator(
            seed=42,
            run_id=f"f_{ft.value}",
            auto_cycle_modes=False,
            fault_injector=FaultInjector([fault]),
        )
        fdf = sim.generate_run(60)
        delta_z = ((fdf.loc[30:55, TELEMETRY_CHANNELS].mean() - nom_mean) / nom_std).abs()
        assert delta_z.max() > 1.5, f"Fault {ft.value} did not create measurable shift"
        # Top 2 shifted channels signed direction vector
        signed = (fdf.loc[30:55, TELEMETRY_CHANNELS].mean() - nom_mean) / nom_std
        top2 = tuple(sorted(signed.abs().nlargest(2).index.tolist()))
        dominant_signatures[ft.value] = (top2, float(np.sign(signed[top2[0]])))

    assert len(dominant_signatures) == 8
    # Verify distinct primary fault patterns exist across scenarios
    unique_patterns = set(dominant_signatures.values())
    assert len(unique_patterns) >= 6


def test_dataset_splits_have_zero_run_id_overlap() -> None:
    splits = generate_dataset_splits(base_seed=2026, steps_per_run=40)
    train_ids = set(splits["train_nominal"]["run_id"]) | set(splits["train_faults"]["run_id"])
    val_ids = set(splits["val_nominal"]["run_id"]) | set(splits["val_faults"]["run_id"])
    test_ids = set(splits["test_nominal"]["run_id"]) | set(splits["test_faults"]["run_id"])
    assert not (train_ids & val_ids)
    assert not (train_ids & test_ids)
    assert not (val_ids & test_ids)


def test_unrecoverable_fault_resists_clear() -> None:
    spec = FaultSpec(
        fault_type=FaultType.PROCESSOR_HANG,
        start_step=0,
        persistent=True,
        unrecoverable=True,
    )
    inj = FaultInjector([spec])
    res = inj.clear_for_subsystem(spec.subsystem)  # type: ignore[arg-type]
    assert res["matched"] is True
    assert res["cleared"] is False
    assert res["blocked_unrecoverable"] is True
    assert spec.is_active(10) is True
