"""Train and evaluate the Random Forest fault isolation classifier.

Prevents train/test leakage by separating complete simulation runs (`run_id`).

Usage:
    python -m src.isolation.train_classifier
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

from src.isolation.fault_classifier import FaultIsolator
from src.telemetry.schema import FAULT_SUBSYSTEM_MAP, FaultType
from src.telemetry.simulator import generate_dataset_splits

ROOT_DIR = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT_DIR / "models"
REPORTS_DIR = ROOT_DIR / "reports"


def _fault_to_subsystem(label: str) -> str:
    ft = FaultType(label)
    if ft == FaultType.NOMINAL:
        return "None"
    return FAULT_SUBSYSTEM_MAP[ft].value


def train_and_evaluate(seed: int = 2026) -> Dict[str, object]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating strictly separated train / test simulation runs for fault isolation...")
    splits = generate_dataset_splits(base_seed=seed, steps_per_run=180)

    train_nom = splits["train_nominal"]
    train_df = pd.concat([train_nom, splits["train_faults"]], ignore_index=True)
    test_df = pd.concat([splits["test_nominal"], splits["test_faults"]], ignore_index=True)

    assert not (
        set(train_df["run_id"].unique()) & set(test_df["run_id"].unique())
    ), "Data leakage detected between train and test run_ids!"

    isolator = FaultIsolator(n_estimators=220, random_state=42)
    isolator.fit(train_df, nominal_df_for_stats=train_nom, window=5)

    y_true = test_df["fault_type"].astype(str).values
    y_pred, _ = isolator.predict_dataframe(test_df)

    # Overall metrics (including nominal)
    overall_acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    # Fault-only metrics
    fault_mask = y_true != FaultType.NOMINAL.value
    fault_acc = float(accuracy_score(y_true[fault_mask], y_pred[fault_mask]))

    # Subsystem-level isolation accuracy on fault rows
    sub_true = np.asarray([_fault_to_subsystem(x) for x in y_true[fault_mask]])
    sub_pred = np.asarray([_fault_to_subsystem(x) for x in y_pred[fault_mask]])
    subsystem_acc = float(accuracy_score(sub_true, sub_pred))

    labels_ordered = [FaultType.NOMINAL.value] + [
        ft.value for ft in FaultType if ft != FaultType.NOMINAL
    ]
    cm = confusion_matrix(y_true, y_pred, labels=labels_ordered)
    cm_df = pd.DataFrame(cm, index=labels_ordered, columns=labels_ordered)
    cm_path = REPORTS_DIR / "classifier_confusion_matrix.csv"
    cm_df.to_csv(cm_path)

    report = classification_report(
        y_true, y_pred, labels=labels_ordered, output_dict=True, zero_division=0
    )
    report_path = REPORTS_DIR / "classifier_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    metrics: Dict[str, object] = {
        "overall_accuracy": round(overall_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "fault_only_accuracy": round(fault_acc, 4),
        "subsystem_isolation_accuracy": round(subsystem_acc, 4),
        "train_runs": int(train_df["run_id"].nunique()),
        "test_runs": int(test_df["run_id"].nunique()),
        "test_samples": int(len(test_df)),
    }

    model_path = MODELS_DIR / "fault_classifier.joblib"
    isolator.save(model_path)
    isolator.save_metadata(MODELS_DIR / "classifier_metadata.json", metrics)

    print(f"Isolation metrics (unseen test runs): {metrics}")
    print(f"Saved model -> {model_path}")
    print(f"Saved confusion matrix -> {cm_path}")
    return metrics


if __name__ == "__main__":
    train_and_evaluate()
