"""Controlled fault injection engine for CubeSat software-in-the-loop (SIL) testing.

IMPORTANT:
These fault profiles are simplified analytical approximations designed to test
software-in-the-loop FDIR logic. They do NOT represent space-environment qualification
or validated physical spacecraft failure models.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from src.telemetry.schema import (
    FAULT_SUBSYSTEM_MAP,
    FaultType,
    Subsystem,
)


@dataclass
class FaultMetadata:
    fault_type: FaultType
    default_subsystem: Subsystem
    physical_meaning: str
    primary_channels: List[str]
    secondary_channels: List[str]


FAULT_CATALOG: Dict[FaultType, FaultMetadata] = {
    FaultType.VOLTAGE_DROP: FaultMetadata(
        fault_type=FaultType.VOLTAGE_DROP,
        default_subsystem=Subsystem.EPS,
        physical_meaning=(
            "Battery cell sag, degraded solar charge path, or power distribution "
            "brownout causing primary bus voltage to fall below nominal 2S Li-Ion limits."
        ),
        primary_channels=["bus_voltage_v"],
        secondary_channels=["bus_current_a", "comm_rssi_dbm"],
    ),
    FaultType.EXCESSIVE_CURRENT: FaultMetadata(
        fault_type=FaultType.EXCESSIVE_CURRENT,
        default_subsystem=Subsystem.EPS,
        physical_meaning=(
            "Partial short circuit, load switch fault, or radiation-induced latch-up "
            "analog causing sustained overcurrent draw and resistive heating."
        ),
        primary_channels=["bus_current_a"],
        secondary_channels=["bus_voltage_v", "board_temp_c"],
    ),
    FaultType.TEMPERATURE_EXCURSION: FaultMetadata(
        fault_type=FaultType.TEMPERATURE_EXCURSION,
        default_subsystem=Subsystem.THERMAL,
        physical_meaning=(
            "Stuck battery heater, degraded thermal dissipation, or unexpected sun-soak "
            "producing sustained battery and PCB temperature rise."
        ),
        primary_channels=["battery_temp_c", "board_temp_c"],
        secondary_channels=["bus_current_a"],
    ),
    FaultType.SENSOR_DRIFT: FaultMetadata(
        fault_type=FaultType.SENSOR_DRIFT,
        default_subsystem=Subsystem.SENSOR_PAYLOAD,
        physical_meaning=(
            "Gradual calibration bias, thermal aging, or ADC reference offset causing "
            "payload sensor readings to diverge progressively from physical ground truth."
        ),
        primary_channels=["sensor_reading"],
        secondary_channels=[],
    ),
    FaultType.COMM_INTERRUPTION: FaultMetadata(
        fault_type=FaultType.COMM_INTERRUPTION,
        default_subsystem=Subsystem.COMMUNICATION,
        physical_meaning=(
            "RF transceiver lockup, antenna mismatch, or link outage causing sharp RSSI "
            "degradation and heavy packet loss."
        ),
        primary_channels=["comm_rssi_dbm", "packet_loss_pct"],
        secondary_channels=["node_heartbeat_ms"],
    ),
    FaultType.PROCESSOR_HANG: FaultMetadata(
        fault_type=FaultType.PROCESSOR_HANG,
        default_subsystem=Subsystem.PROCESSOR_OBC,
        physical_meaning=(
            "Runaway RTOS task, infinite loop, or interrupt storm saturating OBC CPU "
            "utilization, raising board temperature, and delaying watchdog/heartbeat replies."
        ),
        primary_channels=["cpu_utilization_pct"],
        secondary_channels=["board_temp_c", "node_heartbeat_ms"],
    ),
    FaultType.MEMORY_ANOMALY: FaultMetadata(
        fault_type=FaultType.MEMORY_ANOMALY,
        default_subsystem=Subsystem.PROCESSOR_OBC,
        physical_meaning=(
            "Dynamic allocation leak, buffer buildup, or single-event-upset-like memory "
            "corruption driving sustained SRAM pressure and moderate CPU retry overhead."
        ),
        primary_channels=["memory_usage_pct"],
        secondary_channels=["cpu_utilization_pct", "packet_loss_pct"],
    ),
    FaultType.UNRESPONSIVE_NODE: FaultMetadata(
        fault_type=FaultType.UNRESPONSIVE_NODE,
        default_subsystem=Subsystem.SENSOR_PAYLOAD,
        physical_meaning=(
            "Bus hang or hung peripheral MCU resulting in severe heartbeat timeout, "
            "elevated polling packet loss, and stale/flatlined sensor readings."
        ),
        primary_channels=["node_heartbeat_ms"],
        secondary_channels=["packet_loss_pct", "sensor_reading"],
    ),
}


@dataclass
class FaultSpec:
    """Configuration for a single controlled fault injection event."""

    fault_type: FaultType
    start_step: int
    duration_steps: int = 30
    severity: float = 1.0  # 0.3 (mild) .. 1.5 (severe)
    subsystem: Optional[Subsystem] = None
    persistent: bool = False  # If True, remains active until cleared by recovery
    unrecoverable: bool = False  # If True, simulated recovery fails (tests safe-mode escalation)
    _cleared: bool = field(default=False, init=False, repr=False)
    _stale_sensor_value: Optional[float] = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if isinstance(self.fault_type, str):
            self.fault_type = FaultType(self.fault_type)
        if self.subsystem is None and self.fault_type != FaultType.NOMINAL:
            self.subsystem = FAULT_SUBSYSTEM_MAP[self.fault_type]
        elif isinstance(self.subsystem, str):
            self.subsystem = Subsystem(self.subsystem)
        self.severity = float(np.clip(self.severity, 0.25, 1.8))
        self.duration_steps = max(1, int(self.duration_steps))

    @property
    def active_end_step(self) -> Optional[int]:
        if self.persistent:
            return None
        return self.start_step + self.duration_steps

    def is_active(self, step: int) -> bool:
        if self._cleared or self.fault_type == FaultType.NOMINAL:
            return False
        if step < self.start_step:
            return False
        if self.persistent:
            return True
        return step < self.start_step + self.duration_steps

    def clear(self) -> bool:
        """Attempt to clear the fault during simulated recovery.

        Returns True if the fault was cleared, False if it is unrecoverable.
        """
        if self.unrecoverable:
            return False
        self._cleared = True
        self._stale_sensor_value = None
        return True

    def progress(self, step: int) -> float:
        """Return normalized elapsed steps since fault onset (bounded)."""
        elapsed = max(0, step - self.start_step)
        return float(elapsed)


class FaultInjector:
    """Applies active fault signatures to clean telemetry sample dictionaries."""

    def __init__(self, faults: Optional[List[FaultSpec]] = None) -> None:
        self.faults: List[FaultSpec] = list(faults) if faults else []

    def add_fault(self, spec: FaultSpec) -> None:
        self.faults.append(spec)

    def clear_all(self) -> None:
        self.faults.clear()

    def clear_for_subsystem(
        self,
        subsystem: Subsystem,
        fault_type: Optional[FaultType] = None,
    ) -> Dict[str, bool]:
        """Attempt to clear active faults matching a subsystem (and optionally fault type).

        Returns summary dict with keys: matched, cleared, blocked_unrecoverable.
        """
        matched = 0
        cleared = 0
        blocked = 0
        for f in self.faults:
            if f._cleared:
                continue
            if f.subsystem == subsystem and (
                fault_type is None or f.fault_type == fault_type
            ):
                matched += 1
                if f.clear():
                    cleared += 1
                else:
                    blocked += 1
        return {
            "matched": matched > 0,
            "cleared": cleared > 0 and blocked == 0,
            "blocked_unrecoverable": blocked > 0,
        }

    def get_active_faults(self, step: int) -> List[FaultSpec]:
        return [f for f in self.faults if f.is_active(step)]

    def apply(
        self,
        sample: Dict[str, float],
        step: int,
        rng: np.random.Generator,
    ) -> tuple[Dict[str, float], FaultType, Optional[Subsystem], float]:
        """Apply any active faults at `step` and return modified sample and ground truth.

        Returns:
            (modified_sample, primary_fault_type, affected_subsystem, max_severity)
        """
        out = dict(sample)
        active = self.get_active_faults(step)
        if not active:
            return out, FaultType.NOMINAL, None, 0.0

        primary = max(active, key=lambda f: f.severity)
        for fault in active:
            self._apply_single(out, fault, step, rng)

        return out, primary.fault_type, primary.subsystem, float(primary.severity)

    def _apply_single(
        self,
        out: Dict[str, float],
        fault: FaultSpec,
        step: int,
        rng: np.random.Generator,
    ) -> None:
        s = fault.severity
        elapsed = fault.progress(step)
        ramp = min(1.0, (elapsed + 1) / 4.0)
        slow_ramp = min(1.0, (elapsed + 1) / 14.0)

        ft = fault.fault_type
        if ft == FaultType.VOLTAGE_DROP:
            drop = (1.35 * s + float(rng.normal(0.0, 0.12))) * ramp
            out["bus_voltage_v"] -= drop
            out["bus_current_a"] += 0.10 * s * ramp
            out["comm_rssi_dbm"] -= 3.5 * s * ramp

        elif ft == FaultType.EXCESSIVE_CURRENT:
            spike = (1.25 * s + float(rng.normal(0.0, 0.10))) * ramp
            out["bus_current_a"] += spike
            out["bus_voltage_v"] -= 0.42 * s * ramp
            out["board_temp_c"] += 4.5 * s * slow_ramp

        elif ft == FaultType.TEMPERATURE_EXCURSION:
            rise = (18.5 * s + float(rng.normal(0.0, 0.9))) * (0.35 + 0.65 * slow_ramp)
            out["battery_temp_c"] += rise
            out["board_temp_c"] += 0.85 * rise
            out["bus_current_a"] += 0.16 * s * ramp

        elif ft == FaultType.SENSOR_DRIFT:
            # Distinct monotonic calibration drift + small bias jump
            drift = (2.8 + 13.5 * min(1.3, (elapsed + 1) / 16.0)) * s
            direction = 1.0 if (fault.start_step % 2 == 0) else -1.0
            out["sensor_reading"] += direction * drift + float(rng.normal(0.0, 0.45))

        elif ft == FaultType.COMM_INTERRUPTION:
            out["comm_rssi_dbm"] -= (26.0 * s + float(rng.normal(0.0, 2.2))) * ramp
            out["packet_loss_pct"] += (58.0 * s + float(rng.normal(0.0, 5.5))) * ramp
            out["node_heartbeat_ms"] += 38.0 * s * ramp

        elif ft == FaultType.PROCESSOR_HANG:
            cpu_target = min(99.5, 92.0 + 6.5 * s + float(rng.normal(0.0, 1.5)))
            out["cpu_utilization_pct"] = (
                out["cpu_utilization_pct"] * (1.0 - ramp) + cpu_target * ramp
            )
            out["board_temp_c"] += 8.5 * s * (0.3 + 0.7 * slow_ramp)
            out["node_heartbeat_ms"] += (85.0 * s + float(rng.normal(0.0, 12.0))) * ramp

        elif ft == FaultType.MEMORY_ANOMALY:
            leak = (34.0 * s * (0.45 + 0.55 * slow_ramp)) + float(rng.normal(0.0, 1.6))
            out["memory_usage_pct"] += leak
            out["cpu_utilization_pct"] += (14.0 * s + float(rng.normal(0.0, 2.0))) * ramp
            out["packet_loss_pct"] += 5.5 * s * slow_ramp

        elif ft == FaultType.UNRESPONSIVE_NODE:
            if fault._stale_sensor_value is None:
                fault._stale_sensor_value = out["sensor_reading"]
            out["node_heartbeat_ms"] += (
                420.0 * s + float(rng.normal(0.0, 40.0))
            ) * ramp
            out["packet_loss_pct"] += (24.0 * s + float(rng.normal(0.0, 3.0))) * ramp
            # Frozen/stale sensor reading with tiny ADC jitter
            out["sensor_reading"] = fault._stale_sensor_value + float(
                rng.normal(0.0, 0.04)
            )
