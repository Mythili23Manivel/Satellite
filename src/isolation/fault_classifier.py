"""Fault isolation combining Random Forest classification with transparent signature rules.

Provides:
- Predicted fault class
- Affected subsystem
- Prediction confidence
- Fault severity tier
- Supporting telemetry indicators (z-scores & physical readings)
- Explicit rule-vs-ML corroboration score

NOTE: A classifier trained on simulated faults cannot identify every possible real
in-orbit satellite failure. Unknown/low-confidence anomalies are safely escalated
through the deterministic recovery manager.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

from src.features import (
    FeatureStats,
    extract_features_dataframe,
    extract_single_sample_features,
    fit_feature_stats,
)
from src.telemetry.schema import (
    CHANNEL_SPECS,
    FAULT_SUBSYSTEM_MAP,
    FaultType,
    HealthStatus,
    Subsystem,
)


@dataclass
class IsolationResult:
    predicted_fault: FaultType
    ml_predicted_fault: FaultType
    affected_subsystem: Optional[Subsystem]
    confidence: float
    ml_confidence: float
    rule_match_score: float
    severity: HealthStatus
    class_probabilities: Dict[str, float]
    supporting_indicators: List[Dict[str, object]]
    rule_notes: List[str]


def evaluate_fault_signature_rules(
    sample: Dict[str, float],
    z_scores: Dict[str, float],
) -> Tuple[Dict[FaultType, float], Dict[FaultType, List[str]]]:
    """Compute transparent, deterministic rule-match scores (0..1) for each fault class."""
    scores: Dict[FaultType, float] = {}
    notes: Dict[FaultType, List[str]] = {}

    def _clamp(val: float) -> float:
        return round(float(np.clip(val, 0.0, 1.0)), 3)

    # 1. Voltage drop
    v = sample["bus_voltage_v"]
    v_score = 0.0
    v_notes: List[str] = []
    if v < 7.05:
        v_score += 0.65
        v_notes.append(f"bus_voltage_v={v:.2f}V below warning (7.05V)")
    if v < 6.60:
        v_score += 0.35
        v_notes.append(f"bus_voltage_v={v:.2f}V below critical (6.60V)")
    if z_scores.get("bus_voltage_v", 0.0) < -2.2 and z_scores.get("bus_current_a", 0.0) < 2.2:
        v_score = max(v_score, 0.72)
        v_notes.append("sustained negative voltage z-score without overcurrent spike")
    scores[FaultType.VOLTAGE_DROP] = _clamp(v_score)
    notes[FaultType.VOLTAGE_DROP] = v_notes

    # 2. Excessive current
    i = sample["bus_current_a"]
    i_score = 0.0
    i_notes: List[str] = []
    if i > 1.55:
        i_score += 0.65
        i_notes.append(f"bus_current_a={i:.2f}A above warning (1.55A)")
    if i > 2.05:
        i_score += 0.35
        i_notes.append(f"bus_current_a={i:.2f}A above critical (2.05A)")
    if z_scores.get("bus_current_a", 0.0) > 2.5:
        i_score = max(i_score, 0.75)
        i_notes.append(f"current z-score={z_scores['bus_current_a']:+.2f}")
    scores[FaultType.EXCESSIVE_CURRENT] = _clamp(i_score)
    notes[FaultType.EXCESSIVE_CURRENT] = i_notes

    # 3. Temperature excursion
    bt = sample["battery_temp_c"]
    pt = sample["board_temp_c"]
    t_score = 0.0
    t_notes: List[str] = []
    if bt > 34.0 or pt > 48.0:
        t_score += 0.55
        t_notes.append(f"battery_temp={bt:.1f}°C, board_temp={pt:.1f}°C elevated")
    if bt > 40.0 and pt > 50.0:
        t_score += 0.45
        t_notes.append("coupled battery & PCB thermal rise")
    scores[FaultType.TEMPERATURE_EXCURSION] = _clamp(t_score)
    notes[FaultType.TEMPERATURE_EXCURSION] = t_notes

    # 4. Sensor drift
    sr = sample["sensor_reading"]
    sr_z = abs(z_scores.get("sensor_reading", 0.0))
    sd_score = 0.0
    sd_notes: List[str] = []
    if (sr < 38.0 or sr > 57.0) and abs(z_scores.get("node_heartbeat_ms", 0.0)) < 2.0:
        sd_score += 0.65
        sd_notes.append(f"sensor_reading={sr:.2f}µT outside nominal band")
    if sr_z > 2.5 and abs(z_scores.get("node_heartbeat_ms", 0.0)) < 2.0:
        sd_score = max(sd_score, 0.85)
        sd_notes.append(f"payload sensor z-score={z_scores['sensor_reading']:+.2f}")
    scores[FaultType.SENSOR_DRIFT] = _clamp(sd_score)
    notes[FaultType.SENSOR_DRIFT] = sd_notes

    # 5. Communication interruption
    rssi = sample["comm_rssi_dbm"]
    pl = sample["packet_loss_pct"]
    c_score = 0.0
    c_notes: List[str] = []
    if rssi < -88.0:
        c_score += 0.5
        c_notes.append(f"comm_rssi_dbm={rssi:.1f} dBm degraded")
    if pl > 20.0:
        c_score += 0.5
        c_notes.append(f"packet_loss_pct={pl:.1f}% elevated")
    scores[FaultType.COMM_INTERRUPTION] = _clamp(c_score)
    notes[FaultType.COMM_INTERRUPTION] = c_notes

    # 6. Processor hang
    cpu = sample["cpu_utilization_pct"]
    mem = sample["memory_usage_pct"]
    hb = sample["node_heartbeat_ms"]
    p_score = 0.0
    p_notes: List[str] = []
    if cpu > 78.0:
        p_score += 0.55
        p_notes.append(f"cpu_utilization_pct={cpu:.1f}% high")
    if cpu > 88.0 and mem < 68.0:
        p_score += 0.40
        p_notes.append("CPU saturation without matching SRAM leak")
    if hb > 140.0 and cpu > 82.0:
        p_score += 0.05
        p_notes.append(f"heartbeat jitter={hb:.0f}ms under high CPU")
    scores[FaultType.PROCESSOR_HANG] = _clamp(p_score)
    notes[FaultType.PROCESSOR_HANG] = p_notes

    # 7. Memory anomaly
    m_score = 0.0
    m_notes: List[str] = []
    if mem > 64.0:
        m_score += 0.55
        m_notes.append(f"memory_usage_pct={mem:.1f}% above warning band")
    if mem > 74.0:
        m_score += 0.45
        m_notes.append(f"memory_usage_pct={mem:.1f}% critical heap pressure")
    scores[FaultType.MEMORY_ANOMALY] = _clamp(m_score)
    notes[FaultType.MEMORY_ANOMALY] = m_notes

    # 8. Unresponsive subsystem node
    u_score = 0.0
    u_notes: List[str] = []
    if hb > 180.0:
        u_score += 0.55
        u_notes.append(f"node_heartbeat_ms={hb:.0f}ms latency spike")
    if hb > 260.0 and pl > 8.0:
        u_score += 0.45
        u_notes.append(f"timeout paired with packet_loss={pl:.1f}%")
    scores[FaultType.UNRESPONSIVE_NODE] = _clamp(u_score)
    notes[FaultType.UNRESPONSIVE_NODE] = u_notes

    return scores, notes


class FaultIsolator:
    """Random Forest fault classifier fused transparently with domain signature rules."""

    def __init__(
        self,
        n_estimators: int = 220,
        random_state: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.random_state = random_state
        self.scaler = StandardScaler()
        self.feature_stats: Optional[FeatureStats] = None
        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=16,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=1,
        )
        self.classes_: List[str] = []
        self.is_fitted: bool = False

    def fit(
        self,
        train_df: pd.DataFrame,
        nominal_df_for_stats: Optional[pd.DataFrame] = None,
        window: int = 5,
    ) -> "FaultIsolator":
        """Fit baseline stats (strictly on nominal rows) and Random Forest classifier."""
        nom_source = (
            nominal_df_for_stats
            if nominal_df_for_stats is not None
            else train_df[train_df["fault_type"] == FaultType.NOMINAL.value]
        )
        self.feature_stats = fit_feature_stats(nom_source, window=window)
        feat_df = extract_features_dataframe(train_df, self.feature_stats)
        X = self.scaler.fit_transform(feat_df.values)
        y = train_df["fault_type"].astype(str).values
        self.model.fit(X, y)
        self.classes_ = list(self.model.classes_)
        self.is_fitted = True
        return self

    def predict_dataframe(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Return (predicted_labels, max_probabilities) for a DataFrame."""
        if not self.is_fitted or self.feature_stats is None:
            raise RuntimeError("FaultIsolator must be fitted before prediction.")
        feat_df = extract_features_dataframe(df, self.feature_stats)
        X = self.scaler.transform(feat_df.values)
        proba = self.model.predict_proba(X)
        idx = np.argmax(proba, axis=1)
        labels = np.asarray([self.classes_[i] for i in idx])
        confs = proba[np.arange(len(df)), idx]
        return labels, confs

    def isolate_sample(
        self,
        history_window: List[Dict[str, float]],
        anomaly_tier: HealthStatus = HealthStatus.WARNING,
    ) -> IsolationResult:
        """Classify active fault and isolate affected subsystem for the latest frame."""
        if not self.is_fitted or self.feature_stats is None:
            raise RuntimeError("FaultIsolator must be fitted before isolation.")

        latest = history_window[-1]
        x_raw, z_scores = extract_single_sample_features(history_window, self.feature_stats)
        x_scaled = self.scaler.transform(x_raw)
        proba = self.model.predict_proba(x_scaled)[0]
        class_probs = {
            cls_name: round(float(p), 4) for cls_name, p in zip(self.classes_, proba)
        }

        ml_best_cls = max(class_probs, key=class_probs.get)  # type: ignore[arg-type]
        ml_conf = class_probs[ml_best_cls]
        ml_fault = FaultType(ml_best_cls)

        rule_scores, rule_notes_map = evaluate_fault_signature_rules(latest, z_scores)

        # Transparent hybrid fusion across non-nominal classes:
        # 0.72 * ML probability + 0.28 * deterministic signature rule score
        fused_scores: Dict[FaultType, float] = {}
        for cls_name, p in class_probs.items():
            ft = FaultType(cls_name)
            if ft == FaultType.NOMINAL:
                fused_scores[ft] = p
            else:
                fused_scores[ft] = 0.72 * p + 0.28 * rule_scores.get(ft, 0.0)

        chosen_fault = max(fused_scores, key=fused_scores.get)  # type: ignore[arg-type]
        chosen_rule_score = rule_scores.get(chosen_fault, 0.0)
        combined_conf = float(np.clip(fused_scores[chosen_fault], 0.0, 1.0))

        # If anomaly detector flagged an abnormality and ML picked nominal weakly,
        # prefer the strongest rule-matched fault only when rule evidence is strong.
        if (
            anomaly_tier in (HealthStatus.WARNING, HealthStatus.CRITICAL)
            and chosen_fault == FaultType.NOMINAL
        ):
            best_rule_fault = max(rule_scores, key=rule_scores.get)  # type: ignore[arg-type]
            if rule_scores[best_rule_fault] >= 0.65:
                chosen_fault = best_rule_fault
                chosen_rule_score = rule_scores[best_rule_fault]
                combined_conf = round(0.55 * chosen_rule_score + 0.45 * class_probs.get(best_rule_fault.value, 0.0), 4)

        affected_subsystem = (
            FAULT_SUBSYSTEM_MAP.get(chosen_fault)
            if chosen_fault != FaultType.NOMINAL
            else None
        )

        # Derive top supporting telemetry indicators ranked by |z-score|
        ranked_channels = sorted(
            z_scores.items(), key=lambda kv: abs(kv[1]), reverse=True
        )[:4]
        indicators: List[Dict[str, object]] = []
        for ch, z in ranked_channels:
            spec = CHANNEL_SPECS[ch]
            indicators.append(
                {
                    "channel": ch,
                    "display_name": spec.display_name,
                    "value": round(float(latest[ch]), 3),
                    "unit": spec.unit,
                    "z_score": round(float(z), 2),
                    "subsystem": spec.subsystem.value,
                }
            )

        # Severity integrates anomaly tier and physical threshold breaches
        severity = anomaly_tier
        if chosen_fault != FaultType.NOMINAL and chosen_rule_score >= 0.85:
            severity = HealthStatus.CRITICAL

        return IsolationResult(
            predicted_fault=chosen_fault,
            ml_predicted_fault=ml_fault,
            affected_subsystem=affected_subsystem,
            confidence=round(combined_conf, 4),
            ml_confidence=round(ml_conf, 4),
            rule_match_score=round(chosen_rule_score, 3),
            severity=severity,
            class_probabilities=class_probs,
            supporting_indicators=indicators,
            rule_notes=rule_notes_map.get(chosen_fault, []),
        )

    def save(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "scaler": self.scaler,
            "feature_stats": self.feature_stats.to_dict() if self.feature_stats else None,
            "model": self.model,
            "classes_": self.classes_,
            "is_fitted": self.is_fitted,
        }
        joblib.dump(payload, out)
        return out

    @classmethod
    def load(cls, path: str | Path) -> "FaultIsolator":
        payload = joblib.load(path)
        iso = cls(
            n_estimators=int(payload["n_estimators"]),
            random_state=int(payload["random_state"]),
        )
        iso.scaler = payload["scaler"]
        iso.feature_stats = (
            FeatureStats.from_dict(payload["feature_stats"])
            if payload["feature_stats"]
            else None
        )
        iso.model = payload["model"]
        iso.classes_ = list(payload["classes_"])
        iso.is_fitted = bool(payload["is_fitted"])
        return iso

    def save_metadata(self, path: str | Path, metrics: Dict[str, object]) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "model_type": "random_forest",
            "n_estimators": self.n_estimators,
            "classes": self.classes_,
            "metrics_test_set": metrics,
        }
        out.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return out
