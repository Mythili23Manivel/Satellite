"""Generate reproducible sample telemetry and labelled fault-injection CSV datasets.

Usage:
    python -m src.telemetry.generate_datasets
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.telemetry.fault_injection import FaultInjector, FaultSpec
from src.telemetry.schema import ALL_FAULTS, OperatingMode
from src.telemetry.simulator import CubeSatTelemetrySimulator

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def generate_sample_datasets(output_dir: Path = DATA_DIR, seed: int = 2026) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Sample nominal telemetry across all 4 operating modes (3 reproducible runs)
    nominal_frames = []
    init_modes = [OperatingMode.NORMAL, OperatingMode.HIGH_COMM, OperatingMode.ECLIPSE]
    for i, mode in enumerate(init_modes):
        sim = CubeSatTelemetrySimulator(
            seed=seed + i * 101,
            run_id=f"sample_nominal_{i+1:02d}",
            initial_mode=mode,
            auto_cycle_modes=True,
        )
        nominal_frames.append(sim.generate_run(num_steps=180))
    nominal_df = pd.concat(nominal_frames, ignore_index=True)

    # 2. Sample labelled fault-injection runs covering all 8 fault scenarios
    fault_frames = []
    for idx, ft in enumerate(ALL_FAULTS):
        fault = FaultSpec(
            fault_type=ft,
            start_step=45,
            duration_steps=40,
            severity=0.95 + (idx % 3) * 0.12,
        )
        sim = CubeSatTelemetrySimulator(
            seed=seed + 500 + idx * 43,
            run_id=f"sample_fault_{ft.value}",
            initial_mode=init_modes[idx % len(init_modes)],
            auto_cycle_modes=True,
            fault_injector=FaultInjector([fault]),
        )
        fault_frames.append(sim.generate_run(num_steps=140))
    faults_df = pd.concat(fault_frames, ignore_index=True)

    telemetry_path = output_dir / "sample_telemetry.csv"
    faults_path = output_dir / "sample_faults.csv"
    nominal_df.to_csv(telemetry_path, index=False)
    faults_df.to_csv(faults_path, index=False)

    print(f"Saved {len(nominal_df)} nominal rows -> {telemetry_path}")
    print(f"Saved {len(faults_df)} labelled fault rows -> {faults_path}")
    return telemetry_path, faults_path


if __name__ == "__main__":
    generate_sample_datasets()
