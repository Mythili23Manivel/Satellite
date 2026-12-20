# Visual Documentation & Screenshots

> **Honesty & Labeling Policy**:
> - Conceptual engineering diagrams are explicitly labeled **"Illustrative Prototype Concept"**.
> - Dashboard captures are explicitly labeled **"Software-in-the-Loop Demonstration"**.
> - No fabricated hardware photographs or stock satellite images are used as evidence of a completed physical prototype.

| Image | Label | Caption |
| --- | --- | --- |
| `architecture.png` | SIL Research Architecture | End-to-end 3-zone FDIR architecture highlighting the strict boundary between Advisory AI and Deterministic Safety-Constrained Recovery. |
| `recovery_workflow.png` | Software-in-the-Loop Demonstration | Six-gate deterministic recovery policy workflow with post-recovery verification and `SAFE_MODE` escalation. |
| `hardware_concept.png` | Illustrative Prototype Concept | Planned STM32 OBC + ESP32 subsystem emulator + I²C sensor laboratory testbed (Months 3–5; not yet assembled). |
| `cubesat_internal_concept.png` | Illustrative Prototype Concept | Logical 1U CubeSat internal stack mapping subsystems to the 10 simulated telemetry channels. |
| `hardware_comm_architecture.png` | Illustrative Prototype Concept | 33-byte framed binary telemetry packet with CRC-16-CCITT and UART/I²C/SPI/GPIO bus layout. |
| `dashboard_demo.png` | Software-in-the-Loop Demonstration | Actual screenshot/render of the Streamlit SIL mission console during nominal spacecraft operation. |
| `fault_detection_demo.png` | Software-in-the-Loop Demonstration | Actual screenshot/render showing an injected fault detected by Isolation Forest and isolated by Random Forest + rules. |
| `recovery_demo.png` | Software-in-the-Loop Demonstration | Actual screenshot/render showing deterministic recovery approval, post-recovery verification, and safe-mode escalation log. |
