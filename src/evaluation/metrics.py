"""End-to-end FDIR evaluation suite and automated experiment report generator.

Runs actual closed-loop software-in-the-loop (SIL) experiments across all 8 fault
types (both recoverable and unrecoverable cases) and aggregates real ML metrics
alongside closed-loop detection latency, isolation accuracy, recovery success rate,
mean time to recover (MTTR), and safe-mode escalation accuracy.

Usage:
    python -m src.evaluation.metrics
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import pandas as pd

from src.detection.anomaly_detector import AnomalyDetector
from src.isolation.fault_classifier import FaultIsolator
from src.pipeline import FDIRPipeline
from src.recovery.recovery_manager import RecoveryAction, RecoveryPolicyConfig
from src.recovery.verification import VerificationStatus
from src.telemetry.fault_injection import FaultSpec
from src.telemetry.schema import ALL_FAULTS, FAULT_SUBSYSTEM_MAP, FaultType

ROOT_DIR = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT_DIR / "models"
REPORTS_DIR = ROOT_DIR / "reports"


def run_closed_loop_scenario(
    fault_type: FaultType,
    seed: int,
    severity: float = 1.0,
    unrecoverable: bool = False,
    total_steps: int = 85,
    inject_step: int = 25,
    detector: AnomalyDetector | None = None,
    isolator: FaultIsolator | None = None,
) -> Dict[str, object]:
    """Execute one complete closed-loop FDIR scenario and measure outcomes."""
    pipe = FDIRPipeline(
        detector=detector,
        isolator=isolator,
        policy_config=RecoveryPolicyConfig(),
        seed=seed,
        run_id=f"eval_{fault_type.value}_{'unrec' if unrecoverable else 'rec'}_{seed}",
        auto_cycle_modes=True,
        enable_auto_recovery=True,
    )
    pipe.inject_fault(
        FaultSpec(
            fault_type=fault_type,
            start_step=inject_step,
            duration_steps=50,
            severity=severity,
            persistent=True,
            unrecoverable=unrecoverable,
        )
    )

    first_detect_step = None
    first_action = RecoveryAction.NONE
    first_action_step = None
    isolated_sub = "None"
    isolated_fault = "nominal"
    expected_sub = FAULT_SUBSYSTEM_MAP[fault_type].value

    for _ in range(total_steps):
        out = pipe.step()
        s = int(out.telemetry["step"])  # type: ignore[arg-type]
        if s >= inject_step and out.anomaly.is_anomaly and first_detect_step is None:
            first_detect_step = s
        if out.executed_action is not None and first_action_step is None:
            first_action = out.executed_action
            first_action_step = s
            isolated_sub = (
                out.isolation.affected_subsystem.value
                if (out.isolation and out.isolation.affected_subsystem)
                else "None"
            )
            isolated_fault = (
                out.isolation.predicted_fault.value if out.isolation else "nominal"
            )

    last_ver = pipe.verifier.history[-1] if pipe.verifier.history else None
    verified_status = last_ver.status.value if last_ver else (
        "SAFE_MODE_DIRECT" if pipe.recovery_manager.safe_mode_active else "NONE"
    )
    mttr = (
        last_ver.recovery_time_steps
        if (last_ver and last_ver.status == VerificationStatus.VERIFIED_SUCCESS)
        else None
    )

    return {
        "fault_type": fault_type.value,
        "expected_subsystem": expected_sub,
        "unrecoverable": unrecoverable,
        "seed": seed,
        "severity": severity,
        "detected": first_detect_step is not None,
        "detection_latency_steps": (
            (first_detect_step - inject_step) if first_detect_step is not None else None
        ),
        "isolated_subsystem": isolated_sub,
        "isolated_fault": isolated_fault,
        "subsystem_correct": isolated_sub == expected_sub,
        "fault_class_correct": isolated_fault == fault_type.value,
        "first_action": first_action.value,
        "verification_status": verified_status,
        "recovery_time_steps": mttr,
        "safe_mode_entered": pipe.recovery_manager.safe_mode_active,
        "total_recovery_actions": len(pipe.recovery_manager.decision_log),
    }


def run_full_benchmark() -> pd.DataFrame:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    detector = AnomalyDetector.load(MODELS_DIR / "isolation_forest.joblib")
    isolator = FaultIsolator.load(MODELS_DIR / "fault_classifier.joblib")

    rows: List[Dict[str, object]] = []
    # Recoverable runs: 3 seeds per fault type (24 runs)
    for i, ft in enumerate(ALL_FAULTS):
        for r in range(3):
            rows.append(
                run_closed_loop_scenario(
                    fault_type=ft,
                    seed=9000 + i * 50 + r * 7,
                    severity=1.0,
                    unrecoverable=False,
                    detector=detector,
                    isolator=isolator,
                )
            )
    # Unrecoverable runs: 1 seed per fault type (8 runs) to verify safe-mode escalation
    for i, ft in enumerate(ALL_FAULTS):
        rows.append(
            run_closed_loop_scenario(
                fault_type=ft,
                seed=9800 + i * 19,
                severity=1.1,
                unrecoverable=True,
                detector=detector,
                isolator=isolator,
            )
        )

    df = pd.DataFrame(rows)
    out_csv = REPORTS_DIR / "evaluation_results.csv"
    df.to_csv(out_csv, index=False)
    print(f"Saved closed-loop evaluation results ({len(df)} scenarios) -> {out_csv}")

    _write_markdown_report(df)
    return df


def _write_markdown_report(eval_df: pd.DataFrame) -> None:
    det_comp_path = REPORTS_DIR / "detector_comparison.csv"
    cls_meta_path = MODELS_DIR / "classifier_metadata.json"

    det_table = (
        pd.read_csv(det_comp_path).to_markdown(index=False)
        if det_comp_path.exists()
        else "_Run `python -m src.detection.train_detector` to generate._"
    )
    cls_metrics = (
        json.loads(cls_meta_path.read_text(encoding="utf-8")).get("metrics_test_set", {})
        if cls_meta_path.exists()
        else {}
    )

    rec_df = eval_df[~eval_df["unrecoverable"]]
    unrec_df = eval_df[eval_df["unrecoverable"]]

    det_rate = float(eval_df["detected"].mean()) * 100.0
    sub_acc = float(eval_df["subsystem_correct"].mean()) * 100.0
    rec_success_non_safe = rec_df[rec_df["first_action"] != "SAFE_MODE"]
    ver_success_rate = (
        float((rec_success_non_safe["verification_status"] == "VERIFIED_SUCCESS").mean()) * 100.0
        if len(rec_success_non_safe) > 0
        else 0.0
    )
    avg_latency = float(eval_df["detection_latency_steps"].dropna().mean())
    avg_mttr = float(rec_df["recovery_time_steps"].dropna().mean()) if rec_df["recovery_time_steps"].notna().any() else 0.0
    unrec_safe_mode_rate = float(unrec_df["safe_mode_entered"].mean()) * 100.0

    # Safe per-fault summary
    summary = (
        rec_df.groupby("fault_type")
        .agg(
            detect_rate=("detected", "mean"),
            avg_latency_s=("detection_latency_steps", "mean"),
            sub_accuracy=("subsystem_correct", "mean"),
            action=("first_action", "first"),
            safe_mode_rate=("safe_mode_entered", "mean"),
        )
        .reset_index()
    )
    summary["detect_rate"] = (summary["detect_rate"] * 100).round(1).astype(str) + "%"
    summary["sub_accuracy"] = (summary["sub_accuracy"] * 100).round(1).astype(str) + "%"
    summary["safe_mode_rate"] = (summary["safe_mode_rate"] * 100).round(1).astype(str) + "%"
    summary["avg_latency_s"] = summary["avg_latency_s"].round(2)

    report_md = f"""# CubeSat-AI-FDIR Experiment & Evaluation Report

> **Important Notice**: All results below were produced by running the actual software-in-the-loop (SIL) prototype on strictly separated simulated telemetry runs. They do **not** represent flight-hardware or space-environment qualification results.

## 1. Anomaly Detection Benchmark (Unseen Test Runs)

{det_table}

## 2. Fault Isolation Results (Random Forest, Unseen Test Runs)

| Metric | Measured Value |
| --- | --- |
| Overall Accuracy (incl. nominal) | {cls_metrics.get('overall_accuracy', 'N/A')} |
| Macro F1-Score | {cls_metrics.get('macro_f1', 'N/A')} |
| Fault-Only Class Accuracy | {cls_metrics.get('fault_only_accuracy', 'N/A')} |
| Subsystem Isolation Accuracy | {cls_metrics.get('subsystem_isolation_accuracy', 'N/A')} |
| Train Runs (disjoint `run_id`) | {cls_metrics.get('train_runs', 'N/A')} |
| Test Runs (disjoint `run_id`) | {cls_metrics.get('test_runs', 'N/A')} |
| Test Samples | {cls_metrics.get('test_samples', 'N/A')} |

## 3. Closed-Loop FDIR End-to-End Evaluation ({len(eval_df)} Scenarios)

| Metric | Measured Value |
| --- | --- |
| Fault Detection Rate | {det_rate:.1f}% ({int(eval_df['detected'].sum())}/{len(eval_df)}) |
| Mean Detection Latency | {avg_latency:.2f} step(s) (~{avg_latency:.2f} s simulated) |
| Subsystem Isolation Accuracy (at action time) | {sub_acc:.1f}% |
| Recoverable Fault Verification Success (non-SAFE_MODE actions) | {ver_success_rate:.1f}% |
| Mean Verification / Recovery Time | {avg_mttr:.2f} step(s) |
| Unrecoverable Fault Safe-Mode Escalation Rate | {unrec_safe_mode_rate:.1f}% ({int(unrec_df['safe_mode_entered'].sum())}/{len(unrec_df)}) |

### Per-Fault Recoverable Scenario Summary (3 Seeds Each)

{summary.to_markdown(index=False)}

## 4. Interpretation & Known Limitations

- `voltage_drop` is intentionally routed directly to `SAFE_MODE` by the deterministic brownout safety guard because issuing an EPS reset during critical undervoltage risks losing the OBC.
- All recovery executions operated strictly in `SIMULATION_DRY_RUN` mode; no physical STM32/ESP32 hardware commands were executed.
- Real spacecraft telemetry exhibits radiation effects, sensor dropouts, temperature-dependent drift coupling, and eclipse transients that require hardware-in-the-loop validation during the six-month grant phase.
"""
    out_md = REPORTS_DIR / "sample_experiment_report.md"
    out_md.write_text(report_md, encoding="utf-8")
    print(f"Saved markdown evaluation report -> {out_md}")


if __name__ == "__main__":
    run_full_benchmark()
