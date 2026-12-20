# Six-Month Development Roadmap & Grant Allocation

**Institution**: Kongu Engineering College, Perundurai, Erode District, Tamil Nadu  
**Department**: Information Technology  
**Grant Program**: TNSCST Student Satellite Design Grant – *VETRI TAMIZHAGAM*  
**Duration**: 6 Months | **Proposed Budget**: ₹4,00,000  

## Phased Schedule

| Phase | Timeline | Key Milestones | Primary Deliverable |
| --- | --- | --- | --- |
| **Month 1** | Requirements & Architecture | Literature survey, OBDH telemetry spec, finalize CubeSat fault taxonomy, confirm lab board revisions (STM32/ESP32) | System Requirements & ICD Document |
| **Month 2** | SIL Prototype & AI Baseline | Complete telemetry simulator, 8 fault profiles, Isolation Forest / OCSVM / LOF benchmarks, Random Forest isolator, Streamlit SIL dashboard | **Preliminary SIL Prototype (this repository)** |
| **Month 3** | Embedded Firmware & Protocol Bring-Up | Flash ESP32 emulator & STM32 OBC scaffold, validate UART/I²C/SPI buses and CRC-16-CCITT framing in `DRY_RUN_RECOVERY` mode | Benchtop UART Telemetry Link |
| **Month 4** | Hardware-in-the-Loop (HIL) Integration | Connect INA219/TMP117/IMU reference sensors, stream live ESP32/STM32 frames to host dashboard, run physical fault injection | Working HIL Testbed (Bench Level) |
| **Month 5** | Optimization, Edge Profiling & Robustness | Profile STM32 SRAM/Flash & inference latency, test quantized/tree-based C export vs host-PC advisory mode, validate safe-mode escalation | HIL Evaluation & Latency Report |
| **Month 6** | Validation, Documentation & Demo | Repeatability stress tests, final TNSCST technical report, poster/video demo, open-source repository cleanup | Final Grant Report & Live Demo |

## High-Level Proposed Budget Mapping (₹4,00,000)

| Category | Indicative Purpose | Status |
| --- | --- | --- |
| Embedded Hardware & Sensors | Supplementary STM32/ESP32 spares, precision INA219/TMP117/IMU sensors, RF modules, power supplies, logic analyzer | Planned |
| Fabrication & Test Fixtures | Custom interface PCB/shield, connectors, enclosures, ESD-safe test rig | Planned |
| Consumables & Instrumentation | Wiring, breadboards, calibration probes, battery safety packs | Planned |
| Compute, Cloud & Documentation | Benchmarking accessories, technical printing, presentation material | Planned |
| Contingency & Review Logistics | Replacement components, workshop/demo travel & review compliance | Planned |

> Note: Existing STM32 and ESP32 development boards, baseline sensors, and 6-month laboratory access are already confirmed available at Kongu Engineering College.
