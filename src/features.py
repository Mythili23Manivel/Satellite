"""Causal feature engineering shared across anomaly detection and fault isolation.

All rolling features are strictly causal (using past and current samples only within
each `run_id`) to preserve real-time onboard deployability and avoid look-ahead leakage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from src.telemetry.schema import TELEMETRY_CHANNELS


@dataclass
class FeatureStats:
    """Nominal channel statistics fitted strictly on training nominal runs."""

    means: Dict[str, float]
    stds: Dict[str, float]
    window: int = 5

    def to_dict(self) -> Dict[str, object]:
        return {"means": self.means, "stds": self.stds, "window": self.window}

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "FeatureStats":
        return cls(
            means={k: float(v) for k, v in data["means"].items()},  # type: ignore[union-attr]
            stds={k: float(v) for k, v in data["stds"].items()},  # type: ignore[union-attr]
            window=int(data.get("window", 5)),
        )


def fit_feature_stats(nominal_df: pd.DataFrame, window: int = 5) -> FeatureStats:
    """Compute nominal mean and std per telemetry channel on training nominal data."""
    means: Dict[str, float] = {}
    stds: Dict[str, float] = {}
    for ch in TELEMETRY_CHANNELS:
        means[ch] = float(nominal_df[ch].mean())
        s = float(nominal_df[ch].std(ddof=0))
        stds[ch] = s if s > 1e-6 else 1.0
    return FeatureStats(means=means, stds=stds, window=window)


def get_feature_columns() -> List[str]:
    """Ordered list of engineered feature column names."""
    cols: List[str] = []
    for ch in TELEMETRY_CHANNELS:
        cols.extend(
            [
                f"{ch}_z",
                f"{ch}_rmean",
                f"{ch}_rstd",
                f"{ch}_delta",
            ]
        )
    return cols


def extract_features_dataframe(
    df: pd.DataFrame,
    stats: FeatureStats,
) -> pd.DataFrame:
    """Extract causal per-run rolling and z-score features from a telemetry DataFrame."""
    w = stats.window
    work = df.sort_values(["run_id", "step"]).copy() if "run_id" in df.columns else df.copy()
    group_key = "run_id" if "run_id" in work.columns else None

    feat_dict: Dict[str, pd.Series] = {}
    for ch in TELEMETRY_CHANNELS:
        mean = stats.means[ch]
        std = stats.stds[ch]
        z = (work[ch] - mean) / std
        if group_key is not None:
            grouped = z.groupby(work[group_key], sort=False)
            rmean = grouped.transform(lambda s: s.rolling(w, min_periods=1).mean())
            rstd = grouped.transform(
                lambda s: s.rolling(w, min_periods=1).std(ddof=0).fillna(0.0)
            )
            delta = grouped.transform(lambda s: s.diff().fillna(0.0))
        else:
            rmean = z.rolling(w, min_periods=1).mean()
            rstd = z.rolling(w, min_periods=1).std(ddof=0).fillna(0.0)
            delta = z.diff().fillna(0.0)

        feat_dict[f"{ch}_z"] = z
        feat_dict[f"{ch}_rmean"] = rmean
        feat_dict[f"{ch}_rstd"] = rstd
        feat_dict[f"{ch}_delta"] = delta

    features = pd.DataFrame(feat_dict, index=work.index)
    # Restore original row order to stay aligned with caller labels
    return features.loc[df.index, get_feature_columns()]


def extract_single_sample_features(
    history_window: List[Dict[str, float]],
    stats: FeatureStats,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Extract causal feature vector for the latest sample in a rolling buffer."""
    w = stats.window
    recent = history_window[-w:]
    row_vals: List[float] = []
    z_scores: Dict[str, float] = {}

    for ch in TELEMETRY_CHANNELS:
        mean = stats.means[ch]
        std = stats.stds[ch]
        zs = [(float(s[ch]) - mean) / std for s in recent]
        z_now = zs[-1]
        z_mean = float(np.mean(zs))
        z_std = float(np.std(zs, ddof=0))
        z_delta = float(zs[-1] - zs[-2]) if len(zs) >= 2 else 0.0
        z_scores[ch] = z_now
        row_vals.extend([z_now, z_mean, z_std, z_delta])

    return np.asarray(row_vals, dtype=float).reshape(1, -1), z_scores
