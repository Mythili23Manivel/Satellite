"""Train and benchmark lightweight anomaly detection models with zero run leakage.

Evaluates:
- Isolation Forest (primary onboard candidate)
- One-Class SVM (comparison baseline)
- Local Outlier Factor (novelty mode comparison baseline)

Usage:
    python -m src.detection.train_detector
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import pandas as pd
from sklearn.metrics import (
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from src.detection.anomaly_detector import AnomalyDetector
from src.telemetry.simulator import generate_dataset_splits

ROOT_DIR = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT_DIR / "models"
REPORTS_DIR = ROOT_DIR / "reports"


def compute_detection_metrics(
    y_true,
    y_pred,
    scores,
) -> Dict[str, float]:
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())
    far = fp / max(fp + tn, 1)
    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_alarm_rate": round(float(far), 4),
        "roc_auc": round(float(roc_auc_score(y_true, scores)), 4),
    }


def train_and_evaluate(seed: int = 2026) -> List[Dict[str, object]]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating strictly separated train / validation / test simulation runs...")
    splits = generate_dataset_splits(base_seed=seed, steps_per_run=180)

    train_nom = splits["train_nominal"]
    val_df = pd.concat([splits["val_nominal"], splits["val_faults"]], ignore_index=True)
    test_df = pd.concat([splits["test_nominal"], splits["test_faults"]], ignore_index=True)

    # Verify zero run_id overlap
    train_ids = set(train_nom["run_id"].unique())
    val_ids = set(val_df["run_id"].unique())
    test_ids = set(test_df["run_id"].unique())
    assert not (train_ids & val_ids), "Data leakage between train and val runs!"
    assert not (train_ids & test_ids), "Data leakage between train and test runs!"
    assert not (val_ids & test_ids), "Data leakage between val and test runs!"

    print(
        f"Runs -> train_nom: {len(train_ids)} ({len(train_nom)} rows), "
        f"val: {len(val_ids)} ({len(val_df)} rows), "
        f"test: {len(test_ids)} ({len(test_df)} rows)"
    )

    y_test = test_df["is_fault"].astype(int).values
    results: List[Dict[str, object]] = []

    for model_type in ["isolation_forest", "one_class_svm", "lof"]:
        det = AnomalyDetector(model_type=model_type, random_state=42)
        det.fit(train_nom, window=5, threshold_quantile=0.985)
        det.calibrate_threshold(val_df, target_fpr_cap=0.04)

        scores = det.score_dataframe(test_df)
        y_pred = (scores >= det.threshold).astype(int)
        metrics = compute_detection_metrics(y_test, y_pred, scores)

        row: Dict[str, object] = {
            "model": model_type,
            "threshold": round(det.threshold, 5),
            **metrics,
        }
        results.append(row)
        print(f"[{model_type}] {row}")

        model_path = MODELS_DIR / f"{model_type}.joblib"
        det.save(model_path)
        if model_type == "isolation_forest":
            det.save_metadata(MODELS_DIR / "detector_metadata.json", metrics)

    comp_df = pd.DataFrame(results)
    comp_path = REPORTS_DIR / "detector_comparison.csv"
    comp_df.to_csv(comp_path, index=False)
    print(f"Saved detector benchmark -> {comp_path}")

    # Record per-fault recall for the primary Isolation Forest on the unseen test set
    primary = AnomalyDetector.load(MODELS_DIR / "isolation_forest.joblib")
    test_scores = primary.score_dataframe(test_df)
    test_df = test_df.copy()
    test_df["pred_anomaly"] = (test_scores >= primary.threshold).astype(int)
    per_fault = (
        test_df[test_df["is_fault"] == 1]
        .groupby("fault_type")["pred_anomaly"]
        .mean()
        .round(4)
        .to_dict()
    )
    (REPORTS_DIR / "detector_per_fault_recall.json").write_text(
        json.dumps(per_fault, indent=2), encoding="utf-8"
    )
    print(f"Per-fault detection recall (IF): {per_fault}")
    return results


if __name__ == "__main__":
    train_and_evaluate()
