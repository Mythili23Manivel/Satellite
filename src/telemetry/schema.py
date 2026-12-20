"""Shared schema, constants, subsystem definitions, and nominal limits for CubeSat-AI-FDIR.

All values represent a simplified 1U/3U CubeSat laboratory software-in-the-loop (SIL)
model and do NOT represent flight-qualified spacecraft hardware specifications.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List


class Subsystem(str, Enum):
    EPS = "EPS"
    THERMAL = "Thermal"
    COMMUNICATION = "Communication"
    SENSOR_PAYLOAD = "Sensor/Payload"
    PROCESSOR_OBC = "Processor/OBC"


class OperatingMode(str, Enum):
    IDLE = "idle"
    NORMAL = "normal"
    HIGH_COMM = "high_comm"
    ECLIPSE = "eclipse"
    SAFE_MODE = "safe_mode"


class FaultType(str, Enum):
    NOMINAL = "nominal"
    VOLTAGE_DROP = "voltage_drop"
    EXCESSIVE_CURRENT = "excessive_current"
    TEMPERATURE_EXCURSION = "temperature_excursion"
    SENSOR_DRIFT = "sensor_drift"
    COMM_INTERRUPTION = "comm_interruption"
    PROCESSOR_HANG = "processor_hang"
    MEMORY_ANOMALY = "memory_anomaly"
    UNRESPONSIVE_NODE = "unresponsive_node"


class HealthStatus(str, Enum):
    NORMAL = "normal"
    WARNING = "warning"
    CRITICAL = "critical"
    OFFLINE = "offline"


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    display_name: str
    unit: str
    subsystem: Subsystem
    nominal_min: float
    nominal_max: float
    warn_low: float | None
    warn_high: float | None
    crit_low: float | None
    crit_high: float | None
    phys_min: float
    phys_max: float
    description: str


CHANNEL_SPECS: Dict[str, ChannelSpec] = {
    "bus_voltage_v": ChannelSpec(
        name="bus_voltage_v",
        display_name="Bus Voltage",
        unit="V",
        subsystem=Subsystem.EPS,
        nominal_min=7.25,
        nominal_max=8.45,
        warn_low=7.05,
        warn_high=8.65,
        crit_low=6.60,
        crit_high=9.00,
        phys_min=4.50,
        phys_max=9.50,
        description="Primary unregulated 2S Li-Ion EPS bus voltage.",
    ),
    "bus_current_a": ChannelSpec(
        name="bus_current_a",
        display_name="Bus Current",
        unit="A",
        subsystem=Subsystem.EPS,
        nominal_min=0.22,
        nominal_max=1.35,
        warn_low=None,
        warn_high=1.55,
        crit_low=None,
        crit_high=2.05,
        phys_min=0.05,
        phys_max=3.80,
        description="Total spacecraft bus draw across active subsystems.",
    ),
    "battery_temp_c": ChannelSpec(
        name="battery_temp_c",
        display_name="Battery Temperature",
        unit="°C",
        subsystem=Subsystem.THERMAL,
        nominal_min=4.0,
        nominal_max=31.0,
        warn_low=1.0,
        warn_high=36.0,
        crit_low=-5.0,
        crit_high=44.0,
        phys_min=-15.0,
        phys_max=72.0,
        description="Battery pack thermistor temperature.",
    ),
    "board_temp_c": ChannelSpec(
        name="board_temp_c",
        display_name="OBC Board Temperature",
        unit="°C",
        subsystem=Subsystem.THERMAL,
        nominal_min=10.0,
        nominal_max=45.0,
        warn_low=2.0,
        warn_high=50.0,
        crit_low=-8.0,
        crit_high=58.0,
        phys_min=-15.0,
        phys_max=88.0,
        description="Main On-Board Computer PCB temperature sensor.",
    ),
    "comm_rssi_dbm": ChannelSpec(
        name="comm_rssi_dbm",
        display_name="Comm Signal (RSSI)",
        unit="dBm",
        subsystem=Subsystem.COMMUNICATION,
        nominal_min=-84.0,
        nominal_max=-58.0,
        warn_low=-90.0,
        warn_high=None,
        crit_low=-98.0,
        crit_high=None,
        phys_min=-125.0,
        phys_max=-45.0,
        description="RF transceiver received signal strength indicator.",
    ),
    "packet_loss_pct": ChannelSpec(
        name="packet_loss_pct",
        display_name="Packet Loss",
        unit="%",
        subsystem=Subsystem.COMMUNICATION,
        nominal_min=0.0,
        nominal_max=4.5,
        warn_low=None,
        warn_high=10.0,
        crit_low=None,
        crit_high=25.0,
        phys_min=0.0,
        phys_max=100.0,
        description="Downlink/inter-subsystem packet loss percentage.",
    ),
    "sensor_reading": ChannelSpec(
        name="sensor_reading",
        display_name="Payload Sensor",
        unit="µT",
        subsystem=Subsystem.SENSOR_PAYLOAD,
        nominal_min=40.0,
        nominal_max=55.0,
        warn_low=36.0,
        warn_high=59.0,
        crit_low=30.0,
        crit_high=66.0,
        phys_min=0.0,
        phys_max=120.0,
        description="Calibrated magnetometer/payload reference reading.",
    ),
    "cpu_utilization_pct": ChannelSpec(
        name="cpu_utilization_pct",
        display_name="Processor Utilization",
        unit="%",
        subsystem=Subsystem.PROCESSOR_OBC,
        nominal_min=10.0,
        nominal_max=68.0,
        warn_low=None,
        warn_high=78.0,
        crit_low=None,
        crit_high=88.0,
        phys_min=2.0,
        phys_max=100.0,
        description="OBC microcontroller CPU duty cycle utilization.",
    ),
    "memory_usage_pct": ChannelSpec(
        name="memory_usage_pct",
        display_name="Memory Usage",
        unit="%",
        subsystem=Subsystem.PROCESSOR_OBC,
        nominal_min=24.0,
        nominal_max=58.0,
        warn_low=None,
        warn_high=68.0,
        crit_low=None,
        crit_high=78.0,
        phys_min=10.0,
        phys_max=99.5,
        description="OBC SRAM/heap allocation ratio.",
    ),
    "node_heartbeat_ms": ChannelSpec(
        name="node_heartbeat_ms",
        display_name="Node Heartbeat Latency",
        unit="ms",
        subsystem=Subsystem.SENSOR_PAYLOAD,
        nominal_min=85.0,
        nominal_max=125.0,
        warn_low=None,
        warn_high=165.0,
        crit_low=None,
        crit_high=250.0,
        phys_min=50.0,
        phys_max=1200.0,
        description="Round-trip polling latency to monitored subsystem node.",
    ),
}

TELEMETRY_CHANNELS: List[str] = list(CHANNEL_SPECS.keys())

FAULT_SUBSYSTEM_MAP: Dict[FaultType, Subsystem] = {
    FaultType.VOLTAGE_DROP: Subsystem.EPS,
    FaultType.EXCESSIVE_CURRENT: Subsystem.EPS,
    FaultType.TEMPERATURE_EXCURSION: Subsystem.THERMAL,
    FaultType.SENSOR_DRIFT: Subsystem.SENSOR_PAYLOAD,
    FaultType.COMM_INTERRUPTION: Subsystem.COMMUNICATION,
    FaultType.PROCESSOR_HANG: Subsystem.PROCESSOR_OBC,
    FaultType.MEMORY_ANOMALY: Subsystem.PROCESSOR_OBC,
    FaultType.UNRESPONSIVE_NODE: Subsystem.SENSOR_PAYLOAD,
}

FAULT_DISPLAY_NAMES: Dict[FaultType, str] = {
    FaultType.NOMINAL: "Nominal Operation",
    FaultType.VOLTAGE_DROP: "Voltage Drop",
    FaultType.EXCESSIVE_CURRENT: "Excessive Current",
    FaultType.TEMPERATURE_EXCURSION: "Temperature Excursion",
    FaultType.SENSOR_DRIFT: "Sensor Drift",
    FaultType.COMM_INTERRUPTION: "Communication Interruption",
    FaultType.PROCESSOR_HANG: "Processor Hang",
    FaultType.MEMORY_ANOMALY: "Memory-Related Anomaly",
    FaultType.UNRESPONSIVE_NODE: "Unresponsive Subsystem Node",
}

ALL_FAULTS: List[FaultType] = [
    f for f in FaultType if f != FaultType.NOMINAL
]

ALL_SUBSYSTEMS: List[Subsystem] = list(Subsystem)

MODE_BASELINES: Dict[OperatingMode, Dict[str, float]] = {
    OperatingMode.IDLE: {
        "bus_voltage_v": 8.20,
        "bus_current_a": 0.32,
        "battery_temp_c": 19.0,
        "board_temp_c": 24.5,
        "comm_rssi_dbm": -73.0,
        "packet_loss_pct": 0.8,
        "sensor_reading": 47.0,
        "cpu_utilization_pct": 18.0,
        "memory_usage_pct": 33.0,
        "node_heartbeat_ms": 98.0,
    },
    OperatingMode.NORMAL: {
        "bus_voltage_v": 8.05,
        "bus_current_a": 0.62,
        "battery_temp_c": 22.0,
        "board_temp_c": 31.0,
        "comm_rssi_dbm": -70.0,
        "packet_loss_pct": 1.2,
        "sensor_reading": 47.5,
        "cpu_utilization_pct": 36.0,
        "memory_usage_pct": 42.0,
        "node_heartbeat_ms": 102.0,
    },
    OperatingMode.HIGH_COMM: {
        "bus_voltage_v": 7.85,
        "bus_current_a": 1.05,
        "battery_temp_c": 25.5,
        "board_temp_c": 38.5,
        "comm_rssi_dbm": -66.0,
        "packet_loss_pct": 2.0,
        "sensor_reading": 48.0,
        "cpu_utilization_pct": 54.0,
        "memory_usage_pct": 48.0,
        "node_heartbeat_ms": 108.0,
    },
    OperatingMode.ECLIPSE: {
        "bus_voltage_v": 7.52,
        "bus_current_a": 0.50,
        "battery_temp_c": 10.5,
        "board_temp_c": 17.5,
        "comm_rssi_dbm": -75.0,
        "packet_loss_pct": 1.6,
        "sensor_reading": 46.5,
        "cpu_utilization_pct": 28.0,
        "memory_usage_pct": 38.0,
        "node_heartbeat_ms": 104.0,
    },
    OperatingMode.SAFE_MODE: {
        "bus_voltage_v": 7.85,
        "bus_current_a": 0.24,
        "battery_temp_c": 16.0,
        "board_temp_c": 21.0,
        "comm_rssi_dbm": -78.0,
        "packet_loss_pct": 1.5,
        "sensor_reading": 47.0,
        "cpu_utilization_pct": 14.0,
        "memory_usage_pct": 29.0,
        "node_heartbeat_ms": 100.0,
    },
}

CHANNEL_NOISE_STD: Dict[str, float] = {
    "bus_voltage_v": 0.045,
    "bus_current_a": 0.032,
    "battery_temp_c": 0.45,
    "board_temp_c": 0.65,
    "comm_rssi_dbm": 1.8,
    "packet_loss_pct": 0.55,
    "sensor_reading": 0.75,
    "cpu_utilization_pct": 2.4,
    "memory_usage_pct": 1.4,
    "node_heartbeat_ms": 3.5,
}


def evaluate_channel_status(channel: str, value: float) -> HealthStatus:
    """Return threshold-based health status for a single telemetry reading."""
    spec = CHANNEL_SPECS[channel]
    if value is None or value != value:  # NaN check
        return HealthStatus.OFFLINE
    if (spec.crit_low is not None and value <= spec.crit_low) or (
        spec.crit_high is not None and value >= spec.crit_high
    ):
        return HealthStatus.CRITICAL
    if (spec.warn_low is not None and value <= spec.warn_low) or (
        spec.warn_high is not None and value >= spec.warn_high
    ):
        return HealthStatus.WARNING
    return HealthStatus.NORMAL
