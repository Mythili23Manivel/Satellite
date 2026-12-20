# System Architecture

The **CubeSat-AI-FDIR** architecture separates **AI-based advisory analytics** from **deterministic safety-constrained recovery execution**.

An editable Mermaid source file is provided at [architecture.mmd](architecture.mmd), and a rendered diagram is available at [../images/architecture.png](../images/architecture.png).

## Architectural Flow

```text
TELEMETRY SOURCES (Simulated / Future ESP32+Sensors)
        ↓
TELEMETRY ACQUISITION (Framing, Validation, Rolling Buffer)
        ↓
CAUSAL FEATURE EXTRACTION (Z-Scores + Rolling Mean / Std / Delta)
        ↓
AI ANOMALY DETECTION  [ADVISORY ONLY — Isolation Forest]
        ↓
FAULT ISOLATION       [ADVISORY ONLY — Random Forest + Signature Rules]
        ↓
SAFETY-CONSTRAINED RECOVERY MANAGER  [DETERMINISTIC POLICY ENGINE]
        ↓
RECOVERY EXECUTION    [SIMULATION_DRY_RUN ONLY]
        ↓
RECOVERY VERIFICATION [6-Step Post-Recovery Observation Window]
        ↓
NORMAL OPERATION  or  SAFE MODE
```

## Three-Zone Separation

1. **Zone A — Onboard CubeSat Subsystem Functions**: Logical representation of EPS, Thermal, Communication, Sensor/Payload, and Processor/OBC telemetry domains.
2. **Zone B — Laboratory Hardware Emulation**: Currently fulfilled by the reproducible Python simulator (`src/telemetry/simulator.py`); designed to migrate to an **ESP32 subsystem emulator + sensors** communicating with an **STM32 OBC** over UART/I²C/SPI during Months 3–5.
3. **Zone C — Ground-Based Evaluation & Visualization**: Streamlit mission control console, offline model training pipelines, and automated experiment evaluation reports.

## Key Safety Boundary

> **ML models never directly command subsystems or hardware.** Both the anomaly detector and fault classifier emit advisory signals (`is_anomaly`, `anomaly_score`, `predicted_fault`, `affected_subsystem`, `confidence`). Only the deterministic `RecoveryManager` policy table can approve a predefined recovery action after passing all safety gates.
