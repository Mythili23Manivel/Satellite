"""Unit tests for the AI anomaly detection pipeline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.detection.anomaly_detector import AnomalyDetector
from src.telemetry.fault_injection import FaultInjector, FaultSpec
from src.telemetry.schema import FaultType
from src.telemetry.simulator import CubeSatTelemetrySimulator


def test_isolation_forest_train_save_load_and_score(tmp_path: Path) -> None:
    train_frames = [
        CubeSatTelemetrySimulator(seed=10 + i, run_id=f"tr_{i}").generate_run(80)
        for i in range(6)
    ]
    train_nom = pd.concat(train_frames, ignore_index=True)

    det = AnomalyDetector(model_type="isolation_forest", random_state=42)
    det.fit(train_nom, window=5, threshold_quantile=0.97)

    model_file = tmp_path / "if_test.joblib"
    det.save(model_file)
    loaded = AnomalyDetector.load(model_file)

    assert loaded.is_fitted is True
    assert abs(loaded.threshold - det.threshold) < 1e-9

    # Test on unseen nominal vs severe comm interruption fault run
    nom_test = CubeSatTelemetrySimulator(seed=999, run_id="te_nom").generate_run(60)
    fault_test = CubeSatTelemetrySimulator(
        seed=998,
        run_id="te_flt",
        fault_injector=FaultInjector(
            [FaultSpec(FaultType.COMM_INTERRUPTION, start_step=20, duration_steps=35, severity=1.2)]
        ),
    ).generate_run(60)

    nom_scores = loaded.score_dataframe(nom_test)
    flt_scores = loaded.score_dataframe(fault_test.iloc[25:50])

    assert np.isfinite(nom_scores).all()
    assert float(np.mean(flt_scores)) > float(np.mean(nom_scores))
    assert float(np.mean(flt_scores >= loaded.threshold)) > 0.6


def test_predict_sample_output_structure() -> None:
    det_path = Path(__file__).resolve().parents[1] / "models" / "isolation_forest.joblib"
    det = AnomalyDetector.load(det_path)
    df = CubeSatTelemetrySimulator(seed=55, run_id="samp").generate_run(10)
    window = df.to_dict(orient="records")
    res = det.predict_sample(window)
    assert isinstance(res.anomaly_score, float)
    assert isinstance(res.is_anomaly, bool)
    assert len(res.z_scores) == 10
