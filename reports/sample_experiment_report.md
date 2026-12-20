# CubeSat-AI-FDIR Experiment & Evaluation Report

> **Important Notice**: All results below were produced by running the actual software-in-the-loop (SIL) prototype on strictly separated simulated telemetry runs. They do **not** represent flight-hardware or space-environment qualification results.

## 1. Anomaly Detection Benchmark (Unseen Test Runs)

| model            |   threshold |   precision |   recall |   f1_score |   false_alarm_rate |   roc_auc |
|:-----------------|------------:|------------:|---------:|-----------:|-------------------:|----------:|
| isolation_forest |    -0.00405 |      0.7157 |   0.5211 |     0.6031 |             0.039  |    0.8829 |
| one_class_svm    |     1.94098 |      0.9311 |   0.9598 |     0.9452 |             0.0134 |    0.9892 |
| lof              |     0.55328 |      0.9322 |   0.9485 |     0.9403 |             0.013  |    0.9903 |

## 2. Fault Isolation Results (Random Forest, Unseen Test Runs)

| Metric | Measured Value |
| --- | --- |
| Overall Accuracy (incl. nominal) | 0.9974 |
| Macro F1-Score | 0.9935 |
| Fault-Only Class Accuracy | 0.9835 |
| Subsystem Isolation Accuracy | 0.9835 |
| Train Runs (disjoint `run_id`) | 52 |
| Test Runs (disjoint `run_id`) | 34 |
| Test Samples | 6120 |

## 3. Closed-Loop FDIR End-to-End Evaluation (32 Scenarios)

| Metric | Measured Value |
| --- | --- |
| Fault Detection Rate | 100.0% (32/32) |
| Mean Detection Latency | 11.75 step(s) (~11.75 s simulated) |
| Subsystem Isolation Accuracy (at action time) | 100.0% |
| Recoverable Fault Verification Success (non-SAFE_MODE actions) | 100.0% |
| Mean Verification / Recovery Time | 6.00 step(s) |
| Unrecoverable Fault Safe-Mode Escalation Rate | 100.0% (8/8) |

### Per-Fault Recoverable Scenario Summary (3 Seeds Each)

| fault_type            | detect_rate   |   avg_latency_s | sub_accuracy   | action          | safe_mode_rate   |
|:----------------------|:--------------|----------------:|:---------------|:----------------|:-----------------|
| comm_interruption     | 100.0%        |            1.33 | 100.0%         | COMM_REINIT     | 0.0%             |
| excessive_current     | 100.0%        |           12.33 | 100.0%         | SUBSYSTEM_RESET | 0.0%             |
| memory_anomaly        | 100.0%        |            5.67 | 100.0%         | CONFIG_RESTORE  | 0.0%             |
| processor_hang        | 100.0%        |            5.33 | 100.0%         | SUBSYSTEM_RESET | 0.0%             |
| sensor_drift          | 100.0%        |           20    | 100.0%         | SENSOR_REINIT   | 0.0%             |
| temperature_excursion | 100.0%        |           15.67 | 100.0%         | CONFIG_RESTORE  | 0.0%             |
| unresponsive_node     | 100.0%        |           10.67 | 100.0%         | SUBSYSTEM_RESET | 0.0%             |
| voltage_drop          | 100.0%        |           18.33 | 100.0%         | SAFE_MODE       | 100.0%           |

## 4. Interpretation & Known Limitations

- `voltage_drop` is intentionally routed directly to `SAFE_MODE` by the deterministic brownout safety guard because issuing an EPS reset during critical undervoltage risks losing the OBC.
- All recovery executions operated strictly in `SIMULATION_DRY_RUN` mode; no physical STM32/ESP32 hardware commands were executed.
- Real spacecraft telemetry exhibits radiation effects, sensor dropouts, temperature-dependent drift coupling, and eclipse transients that require hardware-in-the-loop validation during the six-month grant phase.
