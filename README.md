# CubeSat-AI-FDIR

**Design and Development of an AI-Enabled Autonomous Fault Detection, Isolation and Recovery Subsystem for CubeSat On-Board Data Handling**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-38BDF8.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/pytest-15%20passed-22C55E.svg)](#16-testing-instructions)
[![Mode](https://img.shields.io/badge/Mode-SIL%20Dry--Run-EAB308.svg)](#important-scope-notice)
[![License: MIT](https://img.shields.io/badge/License-MIT-94A3B8.svg)](LICENSE)

> ## Important Scope Notice
> **This repository contains a preliminary software-in-the-loop research prototype. Physical STM32/ESP32 integration, hardware validation and satellite-environment qualification are planned development activities and must not be interpreted as completed work.**
>
> All recovery actions in this prototype execute strictly in **`SIMULATION_DRY_RUN`** mode. Machine learning models never directly command hardware or power switches.

---

## 1. Project Title

**Design and Development of an AI-Enabled Autonomous Fault Detection, Isolation and Recovery Subsystem for CubeSat On-Board Data Handling**

Submitted as preliminary technical feasibility evidence for the **Tamil Nadu State Council for Science and Technology (TNSCST) — Student Satellite Design Grant (VETRI TAMIZHAGAM)**.

## 2. Project Overview

CubeSat-AI-FDIR is a modular, reproducible software-in-the-loop (SIL) research prototype demonstrating the complete autonomous Fault Detection, Isolation, and Recovery (FDIR) cycle for CubeSat On-Board Data Handling (OBDH):

1. Acquire multi-subsystem CubeSat telemetry (10 channels, 5 operating modes).
2. Detect abnormal telemetry using unsupervised AI (`Isolation Forest`, benchmarked against `One-Class SVM` and `LOF`).
3. Isolate the fault class and likely affected subsystem (`Random Forest` + transparent physical signature rules).
4. Pass advisory predictions through a **deterministic, safety-constrained recovery manager** enforcing persistence, brownout guard, confidence threshold, cooldown, retry limit, and policy whitelist checks.
5. Execute only predefined, safety-approved recovery actions in **`SIMULATION_DRY_RUN`** mode.
6. Verify recovery using subsequent telemetry frames.
7. Escalate to simulated **`SAFE_MODE`** when recovery fails or critical brownout occurs.

## 3. Research Motivation

Small satellites (1U–3U CubeSats) operate with intermittent ground-station contact—often only a few short passes per day—leaving onboard electronics vulnerable to power brownouts, thermal excursions, sensor drift, lockups, and communication outages. Conventional static threshold alarms struggle with multi-mode operating shifts (e.g., eclipse vs. high-power downlink) and correlated faults. Lightweight, interpretable AI paired with deterministic safety gates offers a practical pathway toward resilient autonomous OBDH on resource-constrained microcontrollers.

## 4. Problem Statement

How can a resource-constrained CubeSat On-Board Data Handling subsystem autonomously detect, isolate, and safely respond to emerging multi-subsystem faults **without** allowing black-box machine learning models to trigger unsafe resets or hardware-switching commands?

## 5. Objectives

- Build a reproducible CubeSat telemetry simulator spanning EPS, Thermal, Communication, Sensor/Payload, and OBC resource channels across multiple operating modes.
- Implement controlled fault injection for 8 physically grounded fault scenarios.
- Train and evaluate lightweight anomaly detection and fault isolation models under a strict **zero-leakage (`run_id`-separated)** protocol.
- Enforce deterministic safety-constrained recovery policies with post-recovery verification and safe-mode escalation.
- Provide an interactive aerospace monitoring dashboard suitable for faculty and grant committee evaluation.
- Deliver an honest STM32/ESP32 hardware integration architecture and firmware scaffolding for the six-month grant execution phase.

## 6. System Architecture

![CubeSat-AI-FDIR System Architecture](images/architecture.png)
*Figure 1 (SIL Research Architecture): Three-zone architecture separating onboard subsystem domains, laboratory emulation, and ground evaluation, highlighting the strict safety boundary between advisory AI and deterministic recovery execution.*

Editable Mermaid source: [docs/architecture.mmd](docs/architecture.mmd) · Detailed notes: [docs/system_architecture.md](docs/system_architecture.md)

## 7. Technical Methodology

- **Anti-leakage splits**: Complete simulation runs (`run_id`) are disjoint across train, validation, and test sets with independent random seeds.
- **Causal feature extraction (`src/features.py`)**: Nominal z-scores (`z`), causal rolling mean (`rmean`), rolling std (`rstd`), and first difference (`delta`) over window `w = 5` with zero future look-ahead.
- **Feature subspace insight**: Unsupervised anomaly detectors operate on the compact 20-feature subspace (`z` + `rmean`) to avoid subspace dilution and mode-transition false alarms caused by `rstd`/`delta`. The supervised Random Forest isolator uses the full 40-feature vector.
- **Hybrid isolation**: Random Forest probabilities (`0.72` weight) are fused transparently with deterministic physical signature rule scores (`0.28` weight), outputting ranked supporting telemetry indicators.

Full write-up: [docs/methodology.md](docs/methodology.md)

## 8. AI Algorithms

| Stage | Primary Algorithm | Benchmarks / Supporting Logic | Output Type |
| --- | --- | --- | --- |
| Anomaly Detection | **Isolation Forest** (`n_estimators=300`, `max_samples=512`, `max_features=0.35`) | One-Class SVM (RBF), Local Outlier Factor (`novelty=True`) | Continuous anomaly score, calibrated threshold, severity tier (**Advisory only**) |
| Fault Isolation | **Random Forest Classifier** (`n_estimators=220`, `class_weight="balanced"`) | Transparent threshold/z-score signature rules | Fault class, affected subsystem, confidence, supporting indicators (**Advisory only**) |
| Recovery Decision | **Deterministic Policy State Machine** | Persistence, brownout guard, confidence, cooldown, retry limit | Predefined whitelisted action in `SIMULATION_DRY_RUN` |

## 9. Hardware Architecture (Planned Months 3–5)

![STM32 and ESP32 Laboratory Prototype Concept](images/hardware_concept.png)
*Figure 2 (Illustrative Prototype Concept): Planned STM32 Nucleo OBC + ESP32 subsystem emulator + I²C reference sensors testbed. Physical wiring and flashing have NOT yet been completed.*

- **Primary OBC (`hardware/stm32_obc/`)**: ANSI C99 deterministic safety policy (`fdir_policy.c`), CRC-16-CCITT framing validator, watchdog scaffold, and `DRY_RUN_RECOVERY=1` lock.
- **Subsystem Emulator (`hardware/esp32_emulator/`)**: Arduino/ESP32 sketch generating 1 Hz framed telemetry and bench fault commands (`f0`–`f8`).
- **Communication Protocol (`hardware/communication_protocol/`)**: 33-byte packed binary frame with `0xAA55` SOF, sequence number, timestamp, 10 telemetry fields, CRC-16-CCITT, and `0x55` EOF.
- See [hardware/hardware_architecture.md](hardware/hardware_architecture.md) for provisional pin assignment templates and [images/cubesat_internal_concept.png](images/cubesat_internal_concept.png) / [images/hardware_comm_architecture.png](images/hardware_comm_architecture.png).

## 10. Fault Scenarios

| # | Fault Type | Default Subsystem | Primary Affected Channels | Approved Recovery |
| - | --- | --- | --- | --- |
| 1 | `voltage_drop` | EPS | `bus_voltage_v` | `SAFE_MODE` (brownout protection) |
| 2 | `excessive_current` | EPS | `bus_current_a`, `bus_voltage_v` | `SUBSYSTEM_RESET` |
| 3 | `temperature_excursion` | Thermal | `battery_temp_c`, `board_temp_c` | `CONFIG_RESTORE` |
| 4 | `sensor_drift` | Sensor/Payload | `sensor_reading` (gradual ramp) | `SENSOR_REINIT` |
| 5 | `comm_interruption` | Communication | `comm_rssi_dbm`, `packet_loss_pct` | `COMM_REINIT` |
| 6 | `processor_hang` | Processor/OBC | `cpu_utilization_pct`, `node_heartbeat_ms` | `SUBSYSTEM_RESET` |
| 7 | `memory_anomaly` | Processor/OBC | `memory_usage_pct`, `cpu_utilization_pct` | `CONFIG_RESTORE` |
| 8 | `unresponsive_node` | Sensor/Payload | `node_heartbeat_ms`, stale `sensor_reading` | `SUBSYSTEM_RESET` |

Physical analogs and disclaimer: [docs/fault_scenarios.md](docs/fault_scenarios.md)

## 11. Recovery Logic & Safety Design

![Deterministic Recovery Workflow](images/recovery_workflow.png)
*Figure 3 (Software-in-the-Loop Demonstration): Six deterministic safety gates with 6-step post-recovery verification window and `SAFE_MODE` escalation.*

Details: [docs/safety_design.md](docs/safety_design.md)

## 12. Dashboard Screenshots (Software-in-the-Loop Demonstrations)

All figures below were generated directly by executing `src.pipeline.FDIRPipeline` with the trained models in `models/`.

| Nominal Operation | AI Fault Detection & Isolation | Recovery Verification & Safe-Mode Escalation |
| :---: | :---: | :---: |
| ![Nominal Dashboard](images/dashboard_demo.png) | ![Fault Detection Demo](images/fault_detection_demo.png) | ![Recovery Demo](images/recovery_demo.png) |
| *Software-in-the-Loop Demonstration: Nominal telemetry across subsystems.* | *Software-in-the-Loop Demonstration: Injected `comm_interruption` flagged by Isolation Forest & isolated by Random Forest + rules.* | *Software-in-the-Loop Demonstration: Recoverable fault verified healthy vs. unrecoverable fault escalating to `SAFE_MODE`.* |

Interactive Streamlit console: `streamlit run app/dashboard.py` · Committee walkthrough: [docs/demonstration_guide.md](docs/demonstration_guide.md)

## 13. Repository Structure

```text
CubeSat-AI-FDIR/
├── README.md
├── requirements.txt
├── LICENSE
├── .gitignore
├── app/
│   ├── dashboard.py
│   └── components/
│       ├── cards.py
│       └── charts.py
├── src/
│   ├── features.py
│   ├── pipeline.py
│   ├── telemetry/
│   │   ├── schema.py
│   │   ├── simulator.py
│   │   ├── fault_injection.py
│   │   └── generate_datasets.py
│   ├── detection/
│   │   ├── anomaly_detector.py
│   │   └── train_detector.py
│   ├── isolation/
│   │   ├── fault_classifier.py
│   │   └── train_classifier.py
│   ├── recovery/
│   │   ├── recovery_manager.py
│   │   └── verification.py
│   └── evaluation/
│       └── metrics.py
├── hardware/
│   ├── stm32_obc/
│   ├── esp32_emulator/
│   ├── communication_protocol/
│   └── hardware_architecture.md
├── data/
│   ├── sample_telemetry.csv
│   └── sample_faults.csv
├── models/
│   └── README.md (+ trained .joblib & metadata JSON)
├── docs/
│   ├── architecture.mmd
│   ├── system_architecture.md
│   ├── methodology.md
│   ├── fault_scenarios.md
│   ├── safety_design.md
│   ├── six_month_roadmap.md
│   └── demonstration_guide.md
├── images/
│   ├── README.md
│   ├── architecture.png
│   ├── recovery_workflow.png
│   ├── hardware_concept.png
│   ├── cubesat_internal_concept.png
│   ├── hardware_comm_architecture.png
│   ├── dashboard_demo.png
│   ├── fault_detection_demo.png
│   └── recovery_demo.png
├── reports/
│   ├── detector_comparison.csv
│   ├── classifier_confusion_matrix.csv
│   ├── evaluation_results.csv
│   └── sample_experiment_report.md
├── scripts/
│   ├── generate_diagrams.py
│   └── generate_demo_screenshots.py
└── tests/
    ├── test_telemetry.py
    ├── test_detection.py
    ├── test_isolation.py
    ├── test_recovery.py
    └── test_integration.py
```

## 14. Installation Instructions (Windows PowerShell)

```powershell
git clone https://github.com/<your-username>/CubeSat-AI-FDIR.git
cd CubeSat-AI-FDIR

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
```

## 15. Execution Instructions

No physical satellite hardware is required.

```powershell
# 1. Regenerate reproducible sample CSV datasets (optional — pre-generated in data/)
python -m src.telemetry.generate_datasets

# 2. Train & benchmark anomaly detectors (Isolation Forest, One-Class SVM, LOF)
python -m src.detection.train_detector

# 3. Train & evaluate Random Forest fault isolation classifier
python -m src.isolation.train_classifier

# 4. Run 32-scenario closed-loop FDIR benchmark & generate report
python -m src.evaluation.metrics

# 5. Launch interactive Streamlit SIL mission console
streamlit run app/dashboard.py
```

## 16. Testing Instructions

```powershell
python -m pytest -v
```

Latest verified test output: **`15 passed in 8.09s`** covering reproducible telemetry, all 8 fault scenarios, zero `run_id` leakage, joblib save/load, fault isolation metadata, safety gate enforcement (`SafetyGateError` blocking live hardware execution), retry/cooldown/brownout logic, recovery verification, and end-to-end recoverable + unrecoverable FDIR cycles.

## 17. Actual Experimental Results

All metrics below were measured on strictly separated, **unseen simulation runs** (`34` test runs, `6,120` samples) — nothing is hardcoded or fabricated. Full report: [reports/sample_experiment_report.md](reports/sample_experiment_report.md)

### Anomaly Detection Benchmark (Unseen Test Runs)

| Model | Threshold | Precision | Recall | F1-Score | False Alarm Rate | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `isolation_forest` *(primary)* | -0.00405 | 0.7157 | 0.5211 | 0.6031 | 0.0390 | 0.8829 |
| `one_class_svm` | 1.94098 | 0.9311 | 0.9598 | **0.9452** | 0.0134 | 0.9892 |
| `lof` | 0.55328 | **0.9322** | 0.9485 | 0.9403 | **0.0130** | **0.9903** |

*Research finding*: Moving Isolation Forest from 40 features to the compact 20-feature (`z` + `rmean`) subspace improved its F1-score from `0.2732` to `0.6031` (`ROC-AUC: 0.8291 → 0.8829`), though gradual single-channel faults (`sensor_drift`, low-severity `voltage_drop`) remain harder for axis-aligned isolation trees than for RBF `One-Class SVM` (`F1 = 0.9452`). Benchmarking inference latency vs. accuracy on STM32 is a planned Month 5 grant task.

### Fault Isolation (Random Forest, Unseen Test Runs)

| Metric | Measured Value |
| --- | ---: |
| Overall Accuracy (incl. nominal) | **99.74%** |
| Macro F1-Score | **99.35%** |
| Fault-Only Class Accuracy | **98.35%** |
| Subsystem Isolation Accuracy | **98.35%** |

### Closed-Loop End-to-End FDIR Benchmark (32 Scenarios: 24 Recoverable + 8 Unrecoverable)

| Metric | Measured Value |
| --- | ---: |
| Fault Detection Rate | **100.0%** (32/32) |
| Mean Detection Latency | **11.75 s** simulated (`comm_interruption`: 1.33 s, `processor_hang`: 5.33 s) |
| Subsystem Isolation Accuracy (at action time) | **100.0%** |
| Recoverable Verification Success (non-`SAFE_MODE`) | **100.0%** |
| Mean Recovery Verification Time | **6.00 s** simulated |
| Unrecoverable Fault `SAFE_MODE` Escalation Rate | **100.0%** (8/8) |

## 18. Limitations

- All results are from a **software-in-the-loop (SIL) simulation**; physical STM32/ESP32 hardware integration has not yet been performed.
- Simulated fault profiles are simplified analytical approximations and do **not** represent thermal-vacuum, radiation, vibration, or EMC flight qualification.
- The fault classifier can only recognize the 8 modeled fault classes; novel real-world spacecraft failures must be safely handled through conservative anomaly escalation to `SAFE_MODE`.
- `Isolation Forest` exhibits lower recall than `One-Class SVM` on subtle single-channel drifts in multi-mode operation; hybrid or lightweight edge models will be evaluated in Months 4–5.

## 19. Six-Month Future Development Roadmap

- **Month 1**: Requirements, CubeSat telemetry ICD, and board revision confirmation.
- **Month 2**: SIL prototype, AI baselines, dashboard, and evaluation (**this repository**).
- **Month 3**: ESP32 emulator & STM32 OBC firmware bring-up with UART/I²C/SPI & CRC-16-CCITT.
- **Month 4**: Hardware-in-the-loop (HIL) integration with physical reference sensors (INA219/TMP117/IMU).
- **Month 5**: Edge resource profiling (SRAM/Flash/latency), model trade-off study, and fault-injection stress tests.
- **Month 6**: Final repeatability validation, TNSCST technical report, and live demonstration.

Proposed grant budget: **₹4,00,000** · Full roadmap: [docs/six_month_roadmap.md](docs/six_month_roadmap.md)

## 20. Team & Faculty Guide

**Kongu Engineering College**, Perundurai, Erode District, Tamil Nadu, India  
**Department of Information Technology**

| Role | Name |
| --- | --- |
| Project Lead | **Mythili M** |
| Team Member | **Raghul P** |
| Team Member | **Priyanka K** |
| Faculty Guide | **Dr. V. Devisurya**, Assistant Professor, Dept. of Information Technology |

---

## Publishing to GitHub

```powershell
# Create an empty repository named "CubeSat-AI-FDIR" on GitHub, then run:
git remote add origin https://github.com/<your-username>/CubeSat-AI-FDIR.git
git branch -M main
git push -u origin main
```

**Suggested description**:  
`AI-enabled CubeSat Fault Detection, Isolation and Recovery research prototype integrating telemetry simulation, lightweight anomaly detection, fault classification and safety-constrained recovery.`

**Suggested topics**:  
`cubesat`, `satellite`, `FDIR`, `artificial-intelligence`, `machine-learning`, `STM32`, `ESP32`, `embedded-systems`, `telemetry`, `fault-detection`
