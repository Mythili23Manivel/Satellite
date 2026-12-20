# Simulated Fault Scenarios

> **Disclaimer**: These analytical fault profiles are designed solely for preliminary software-in-the-loop (SIL) FDIR testing. They do **not** represent space-environment qualification or validated spacecraft failure physics.

| # | Fault ID | Default Subsystem | Primary Channels | Physical Meaning (Analog) | Approved Recovery Action |
| - | --- | --- | --- | --- | --- |
| 1 | `voltage_drop` | EPS | `bus_voltage_v` (↓), `bus_current_a`, `comm_rssi_dbm` | Battery cell sag, degraded solar charge path, or brownout | `SAFE_MODE` (brownout guard) |
| 2 | `excessive_current` | EPS | `bus_current_a` (↑), `bus_voltage_v` (↓), `board_temp_c` (↑) | Partial short circuit, load switch fault, or latch-up analog | `SUBSYSTEM_RESET` |
| 3 | `temperature_excursion` | Thermal | `battery_temp_c` (↑), `board_temp_c` (↑) | Stuck heater, thermal dissipation loss, or sun-soak | `CONFIG_RESTORE` |
| 4 | `sensor_drift` | Sensor/Payload | `sensor_reading` (ramp ±) | Calibration drift, thermal aging, or ADC reference offset | `SENSOR_REINIT` |
| 5 | `comm_interruption` | Communication | `comm_rssi_dbm` (↓↓), `packet_loss_pct` (↑↑) | RF transceiver lockup, antenna mismatch, or link outage | `COMM_REINIT` |
| 6 | `processor_hang` | Processor/OBC | `cpu_utilization_pct` (→95–100%), `board_temp_c`, `node_heartbeat_ms` | Runaway RTOS task or interrupt storm | `SUBSYSTEM_RESET` |
| 7 | `memory_anomaly` | Processor/OBC | `memory_usage_pct` (↑↑), `cpu_utilization_pct` (↑) | Heap/buffer leak or SEU-like memory corruption analog | `CONFIG_RESTORE` |
| 8 | `unresponsive_node` | Sensor/Payload | `node_heartbeat_ms` (↑↑), `packet_loss_pct`, stale `sensor_reading` | Hung peripheral MCU / bus timeout with flatlined sensor value | `SUBSYSTEM_RESET` |

## Configurable Parameters (`FaultSpec`)

- `fault_type`: One of the 8 faults above.
- `start_step`: Simulation step at which injection begins.
- `duration_steps`: Active duration when `persistent=False`.
- `severity`: Scaling factor in `[0.25, 1.8]` (default `1.0`).
- `subsystem`: Defaults to the mapping above; configurable for cross-subsystem tests.
- `persistent`: When `True`, remains active until cleared by a verified recovery action.
- `unrecoverable`: When `True`, resists simulated recovery to deterministically test retry exhaustion and `SAFE_MODE` escalation.
