# Research Methodology

## 1. Software-in-the-Loop (SIL) Data Generation

- A stateful physics-inspired telemetry generator (`src/telemetry/simulator.py`) produces 10 channels across 4 physical subsystems (EPS, Thermal, Communication, Sensor/Payload) plus OBC resource metrics (`cpu_utilization_pct`, `memory_usage_pct`).
- Orbital sinusoids, AR(1) temporal correlation, sensor noise, and 5 operating modes (`idle`, `normal`, `high_comm`, `eclipse`, `safe_mode`) prevent trivial constant-baseline detection.
- Fixed random seeds ensure reproducible sample datasets (`data/sample_telemetry.csv`, `data/sample_faults.csv`) and reproducible model training.

## 2. Strict Anti-Leakage Evaluation Protocol

To avoid optimistic bias from overlapping temporal windows:
- **Complete simulation runs (`run_id`)** are strictly partitioned across **train**, **validation**, and **test** sets with disjoint seeds.
- Feature scaling statistics (`mean`, `std` per channel) are fitted **exclusively on training nominal runs**.
- Rolling features are **strictly causal** (past and present samples only within each `run_id`).

## 3. Feature Engineering

For each telemetry channel `c` and causal window `w = 5`:
- `c_z`: Nominal standardized z-score `(x - μ_nom) / σ_nom`.
- `c_rmean`: Causal rolling mean of `c_z` over the last `w` frames.
- `c_rstd`: Causal rolling standard deviation of `c_z`.
- `c_delta`: First difference `c_z[t] - c_z[t-1]`.

Unsupervised anomaly detectors use the compact **20-feature** subspace (`z` + `rmean`) to avoid subspace dilution and false alarms caused by mode-transition spikes in `rstd`/`delta`. The supervised Random Forest fault isolator uses the full **40-feature** vector because tree ensembles naturally select discriminative transient features.

## 4. Anomaly Detection & Benchmarking

- Primary model: **Isolation Forest** (`n_estimators=300`, `max_samples=512`, `max_features=0.35`), trained strictly on nominal telemetry.
- Benchmark comparisons: **One-Class SVM** (`RBF kernel`) and **Local Outlier Factor** (`novelty=True`).
- Threshold calibration is performed on a separate held-out validation set (maximizing F1 under a `4%` false-alarm rate cap).
- Reported metrics on unseen test runs: Precision, Recall, F1-score, False Alarm Rate (FPR), and ROC-AUC.

## 5. Hybrid Fault Isolation

- **Random Forest Classifier** (`n_estimators=220`, `class_weight="balanced"`) outputs calibrated fault-class probabilities across `nominal` + 8 fault classes.
- **Deterministic Signature Rules** (`evaluate_fault_signature_rules`) provide interpretable corroboration based on physical limits (e.g., `bus_voltage_v < 7.05 V`, `packet_loss_pct > 20%`).
- Outputs are fused transparently (`0.72 * P_ML + 0.28 * S_rule`) and accompanied by ranked supporting telemetry indicators.

## 6. Closed-Loop Recovery & Verification

- Every approved action executes in `SIMULATION_DRY_RUN` mode.
- Post-recovery verification monitors 6 subsequent telemetry steps and evaluates both the anomaly score drop and subsystem threshold status.
- Repeated failed verifications automatically escalate the simulation to `SAFE_MODE`.
