"""AI-based anomaly detection pipeline for CubeSat telemetry.

Primary model: Isolation Forest trained strictly on nominal telemetry.
Optional benchmark models: One-Class SVM and Local Outlier Factor (novelty=True).

The anomaly detector is strictly ADVISORY. It never executes recovery or hardware
commands directly; its outputs feed the fault isolation and deterministic safety
recovery layers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from src.features import (
    FeatureStats,
    extract_features_dataframe,
    extract_single_sample_features,
    fit_feature_stats,
    get_feature_columns,
)
from src.telemetry.schema import HealthStatus, TELEMETRY_CHANNELS


def _compact_feature_indices() -> List[int]:
    """Indices for z-score and causal rolling-mean features (excludes noisy rstd/delta).

    Unsupervised detectors like Isolation Forest suffer from subspace dilution and
    mode-transition spikes when high-variance rolling std and first-difference
    features are included. Keeping z + rmean yields a compact 20-feature vector.
    """
    cols = get_feature_columns()
    keep = {f"{ch}_z" for ch in TELEMETRY_CHANNELS} | {
        f"{ch}_rmean" for ch in TELEMETRY_CHANNELS
    }
    return [i for i, c in enumerate(cols) if c in keep]


@dataclass
class AnomalyResult:
    anomaly_score: float
    threshold: float
    is_anomaly: bool
    severity_tier: HealthStatus
    model_name: str
    z_scores: Dict[str, float]


class AnomalyDetector:
    """Wrapper around lightweight unsupervised anomaly detectors trained on nominal runs."""

    def __init__(
        self,
        model_type: str = "isolation_forest",
        random_state: int = 42,
        contamination: float = 0.015,
        compact_features: bool = True,
    ) -> None:
        self.model_type = model_type
        self.random_state = random_state
        self.contamination = contamination
        self.compact_features = compact_features
        self._feat_idx: Optional[List[int]] = (
            _compact_feature_indices() if compact_features else None
        )
        self.scaler = StandardScaler()
        self.feature_stats: Optional[FeatureStats] = None
        self.model = self._build_model(model_type, random_state, contamination)
        self.threshold: float = 0.0
        self.critical_threshold: float = 0.15
        self.nominal_score_mean: float = 0.0
        self.nominal_score_std: float = 1.0
        self.is_fitted: bool = False

    def _select_features(self, arr: np.ndarray) -> np.ndarray:
        if self._feat_idx is None:
            return arr
        return arr[:, self._feat_idx]

    @staticmethod
    def _build_model(model_type: str, random_state: int, contamination: float):
        if model_type == "isolation_forest":
            return IsolationForest(
                n_estimators=300,
                max_samples=512,
                max_features=0.35,
                contamination=contamination,
                random_state=random_state,
                n_jobs=1,
            )
        if model_type == "one_class_svm":
            return OneClassSVM(kernel="rbf", nu=0.02, gamma="scale")
        if model_type == "lof":
            return LocalOutlierFactor(
                n_neighbors=25,
                novelty=True,
                contamination=contamination,
            )
        raise ValueError(f"Unsupported anomaly detector model_type: {model_type}")

    def fit(
        self,
        nominal_df: pd.DataFrame,
        window: int = 5,
        threshold_quantile: float = 0.985,
    ) -> "AnomalyDetector":
        """Fit scaler, feature baseline, and unsupervised detector on nominal telemetry."""
        self.feature_stats = fit_feature_stats(nominal_df, window=window)
        feat_df = extract_features_dataframe(nominal_df, self.feature_stats)
        X = self.scaler.fit_transform(self._select_features(feat_df.values))
        self.model.fit(X)

        # Positive score = more anomalous (negated sklearn decision_function)
        nom_scores = -self.model.decision_function(X)
        self.nominal_score_mean = float(np.mean(nom_scores))
        self.nominal_score_std = max(float(np.std(nom_scores, ddof=0)), 1e-6)
        self.threshold = float(np.quantile(nom_scores, threshold_quantile))
        self.critical_threshold = float(
            max(self.threshold * 1.45, self.threshold + 0.08)
        )
        self.is_fitted = True
        return self

    def calibrate_threshold(
        self,
        val_df: pd.DataFrame,
        target_fpr_cap: float = 0.04,
    ) -> float:
        """Select threshold on separate validation runs maximizing F1 under an FPR cap."""
        scores = self.score_dataframe(val_df)
        y_true = val_df["is_fault"].astype(int).values
        nom_scores = scores[y_true == 0]
        candidates = np.linspace(
            float(np.quantile(nom_scores, 0.90)),
            float(np.quantile(scores, 0.98)),
            80,
        )
        best_thr = self.threshold
        best_f1 = -1.0
        for thr in candidates:
            y_pred = (scores >= thr).astype(int)
            fp = int(np.sum((y_pred == 1) & (y_true == 0)))
            tn = int(np.sum((y_pred == 0) & (y_true == 0)))
            tp = int(np.sum((y_pred == 1) & (y_true == 1)))
            fn = int(np.sum((y_pred == 0) & (y_true == 1)))
            fpr = fp / max(fp + tn, 1)
            if fpr > target_fpr_cap:
                continue
            precision = tp / max(tp + fp, 1)
            recall = tp / max(tp + fn, 1)
            f1 = 2 * precision * recall / max(precision + recall, 1e-9)
            if f1 > best_f1:
                best_f1 = f1
                best_thr = float(thr)

        self.threshold = best_thr
        spread = max(float(np.std(nom_scores)), 0.04)
        self.critical_threshold = float(self.threshold + max(0.08, 1.8 * spread))
        return self.threshold

    def score_dataframe(self, df: pd.DataFrame) -> np.ndarray:
        """Return continuous anomaly score array (higher = more anomalous)."""
        if not self.is_fitted or self.feature_stats is None:
            raise RuntimeError("AnomalyDetector must be fitted before scoring.")
        feat_df = extract_features_dataframe(df, self.feature_stats)
        X = self.scaler.transform(self._select_features(feat_df.values))
        return -self.model.decision_function(X)

    def predict_dataframe(self, df: pd.DataFrame) -> np.ndarray:
        """Return binary anomaly predictions (1 = anomaly, 0 = normal)."""
        scores = self.score_dataframe(df)
        return (scores >= self.threshold).astype(int)

    def predict_sample(self, history_window: List[Dict[str, float]]) -> AnomalyResult:
        """Score the latest telemetry frame given its causal history buffer."""
        if not self.is_fitted or self.feature_stats is None:
            raise RuntimeError("AnomalyDetector must be fitted before prediction.")
        x_raw, z_scores = extract_single_sample_features(history_window, self.feature_stats)
        x_scaled = self.scaler.transform(self._select_features(x_raw))
        score = float(-self.model.decision_function(x_scaled)[0])
        is_anom = bool(score >= self.threshold)

        if score >= self.critical_threshold:
            tier = HealthStatus.CRITICAL
        elif is_anom:
            tier = HealthStatus.WARNING
        else:
            tier = HealthStatus.NORMAL

        return AnomalyResult(
            anomaly_score=round(score, 5),
            threshold=round(self.threshold, 5),
            is_anomaly=is_anom,
            severity_tier=tier,
            model_name=self.model_type,
            z_scores={k: round(v, 3) for k, v in z_scores.items()},
        )

    def save(self, path: str | Path) -> Path:
        """Persist trained detector artifact using Joblib."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model_type": self.model_type,
            "random_state": self.random_state,
            "contamination": self.contamination,
            "compact_features": self.compact_features,
            "scaler": self.scaler,
            "feature_stats": self.feature_stats.to_dict() if self.feature_stats else None,
            "model": self.model,
            "threshold": self.threshold,
            "critical_threshold": self.critical_threshold,
            "nominal_score_mean": self.nominal_score_mean,
            "nominal_score_std": self.nominal_score_std,
            "is_fitted": self.is_fitted,
        }
        joblib.dump(payload, out)
        return out

    @classmethod
    def load(cls, path: str | Path) -> "AnomalyDetector":
        """Load a trained detector saved via `save()`."""
        payload = joblib.load(path)
        det = cls(
            model_type=payload["model_type"],
            random_state=payload["random_state"],
            contamination=payload["contamination"],
            compact_features=bool(payload.get("compact_features", False)),
        )
        det.scaler = payload["scaler"]
        det.feature_stats = (
            FeatureStats.from_dict(payload["feature_stats"])
            if payload["feature_stats"]
            else None
        )
        det.model = payload["model"]
        det.threshold = float(payload["threshold"])
        det.critical_threshold = float(payload["critical_threshold"])
        det.nominal_score_mean = float(payload["nominal_score_mean"])
        det.nominal_score_std = float(payload["nominal_score_std"])
        det.is_fitted = bool(payload["is_fitted"])
        return det

    def save_metadata(self, path: str | Path, metrics: Dict[str, float]) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "model_type": self.model_type,
            "threshold": round(self.threshold, 6),
            "critical_threshold": round(self.critical_threshold, 6),
            "window": self.feature_stats.window if self.feature_stats else 5,
            "metrics_test_set": metrics,
        }
        out.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return out
