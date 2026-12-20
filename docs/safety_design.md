# Safety-Constrained Recovery Design

## Core Principle

> **No Machine Learning model is ever permitted to directly actuate spacecraft subsystems or hardware.**

In safety-critical On-Board Data Handling (OBDH) systems, probabilistic ML classifiers can suffer from false alarms, distribution shift, or novel unmodeled faults. Therefore, **CubeSat-AI-FDIR** enforces a strict architectural separation between **advisory AI** and **deterministic authority**.

## Six Deterministic Safety Gates (`src/recovery/recovery_manager.py`)

Before any simulated recovery action is approved, **all** applicable gates must pass:

1. **Fault Persistence Check (`persistence_threshold = 3`)**: Single-sample transients and sensor spikes do not trigger resets.
2. **Critical Brownout Guard (`bus_voltage_v <= 6.25 V`)**: Immediate transition to `SAFE_MODE`, overriding subsystem reset actions to avoid losing OBC power.
3. **Isolation Confidence Threshold (`confidence >= 0.55`)**: Low-confidence predictions hold action; prolonged unisolated anomalies conservatively escalate to `SAFE_MODE`.
4. **Cooldown Period (`cooldown_steps = 6`)**: Prevents rapid reset loops ("ping-pong" cycling) on a subsystem.
5. **Retry Limit (`max_retries_per_subsystem = 2`)**: If recovery fails verification twice on the same subsystem, the spacecraft escalates to `SAFE_MODE`.
6. **Predefined Policy Whitelist**: Only actions explicitly present in `APPROVED_ACTIONS` (`SUBSYSTEM_RESET`, `COMM_REINIT`, `SENSOR_REINIT`, `CONFIG_RESTORE`, `SAFE_MODE`) can be selected.

## Prototype Dry-Run Guarantee

- `RecoveryPolicyConfig.execution_mode` is locked to `"SIMULATION_DRY_RUN"`.
- Passing any other mode raises a `SafetyGateError`.
- In the planned STM32 firmware (`hardware/stm32_obc/fdir_policy.h`), `DRY_RUN_RECOVERY` is similarly locked to `1` for initial bench bring-up.

## Verification & Safe-Mode Escalation

Every non-`SAFE_MODE` action triggers a `6`-step post-recovery observation window (`RecoveryVerifier`). Recovery is declared `VERIFIED_SUCCESS` only when the tail half of the observation window shows healthy subsystem thresholds and cleared anomaly flags. Otherwise, it is recorded as `VERIFIED_FAILED`, consuming retry budget and eventually escalating to `SAFE_MODE`.
