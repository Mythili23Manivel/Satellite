"""Generate honest, publication-grade engineering diagrams for CubeSat-AI-FDIR.

Generates:
- images/architecture.png              (System architecture with 3 zones & safety boundary)
- images/recovery_workflow.png         (Deterministic recovery & safe-mode state machine)
- images/hardware_concept.png          (Illustrative STM32/ESP32 lab prototype concept)
- images/cubesat_internal_concept.png  (Illustrative 1U CubeSat internal stack concept)
- images/hardware_comm_architecture.png (UART/I2C/SPI/GPIO + CRC-16 packet architecture)

Usage:
    python scripts/generate_diagrams.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT_DIR = Path(__file__).resolve().parents[1] / "images"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DARK_BG = "#0B1220"
PANEL = "#131F35"
BORDER = "#334155"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"
BLUE = "#38BDF8"
GREEN = "#22C55E"
YELLOW = "#EAB308"
RED = "#EF4444"
PURPLE = "#A78BFA"
ORANGE = "#F97316"


def _box(ax, x, y, w, h, title, subtitle="", fc=PANEL, ec=BLUE, lw=1.8, title_fs=10, sub_fs=7.8, title_color=TEXT):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.002,rounding_size=0.014",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        zorder=3,
    )
    ax.add_patch(patch)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color=title_color, zorder=4)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=sub_fs, color=MUTED, zorder=4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color=title_color, zorder=4)


def _arrow(ax, x1, y1, x2, y2, color=BLUE, ls="-", lw=1.8, label="", lx=None, ly=None, label_color=MUTED):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=6,head_width=3.8",
        color=color, linewidth=lw, linestyle=ls, zorder=2
    )
    ax.add_patch(arr)
    if label:
        tx = lx if lx is not None else (x1 + x2) / 2
        ty = ly if ly is not None else (y1 + y2) / 2
        ax.text(tx, ty, label, ha="center", va="center", fontsize=7.5, color=label_color,
                bbox=dict(boxstyle="round,pad=0.18", facecolor=DARK_BG, edgecolor="none", alpha=0.85), zorder=5)


def make_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(14, 9.5), dpi=180)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.96, "CubeSat-AI-FDIR — End-to-End System Architecture", ha="center", va="center", fontsize=17, fontweight="bold", color=TEXT)
    ax.text(0.5, 0.927, "Separation of Advisory AI Analytics vs. Deterministic Safety-Constrained Recovery  |  TNSCST Preliminary SIL Prototype", ha="center", va="center", fontsize=9.8, color=BLUE)

    # Zone backgrounds
    zones = [
        (0.03, 0.66, 0.27, 0.235, "ZONE A · Onboard Subsystems\n(Logical Telemetry Domains)", "#0E1C33", BLUE),
        (0.325, 0.66, 0.35, 0.235, "ZONE B · Lab Emulation (SIL / Planned HIL)", "#131C2E", PURPLE),
        (0.70, 0.66, 0.27, 0.235, "ZONE C · Ground Evaluation", "#101E2E", GREEN),
    ]
    for zx, zy, zw, zh, ztitle, zfc, zec in zones:
        ax.add_patch(FancyBboxPatch((zx, zy), zw, zh, boxstyle="round,pad=0.002,rounding_size=0.014",
                                    facecolor=zfc, edgecolor=zec, linewidth=1.3, linestyle="--", alpha=0.95, zorder=1))
        ax.text(zx + zw / 2, zy + zh - 0.025, ztitle, ha="center", va="center", fontsize=8.6, fontweight="bold", color=zec, zorder=2)

    # Zone A boxes
    _box(ax, 0.048, 0.768, 0.11, 0.062, "EPS", "V, I Bus", fc=PANEL, ec=BLUE, title_fs=9, sub_fs=7)
    _box(ax, 0.172, 0.768, 0.11, 0.062, "Thermal", "Bat & PCB T", fc=PANEL, ec=BLUE, title_fs=9, sub_fs=7)
    _box(ax, 0.048, 0.684, 0.11, 0.062, "Comm", "RSSI, Loss", fc=PANEL, ec=BLUE, title_fs=9, sub_fs=7)
    _box(ax, 0.172, 0.684, 0.11, 0.062, "Payload / OBC", "Sens, CPU, RAM", fc=PANEL, ec=BLUE, title_fs=8.4, sub_fs=6.7)

    # Zone B boxes
    _box(ax, 0.345, 0.768, 0.145, 0.064, "Telemetry Source", "Now: Python Sim\nNext: ESP32 Emulator", fc=PANEL, ec=PURPLE, title_fs=8.7, sub_fs=6.5)
    _box(ax, 0.515, 0.768, 0.14, 0.064, "Fault Injector", "8 Controlled Faults\n(SIL Test Engine)", fc="#291722", ec=RED, title_fs=8.7, sub_fs=6.5)
    _box(ax, 0.345, 0.684, 0.31, 0.062, "Telemetry Acquisition & Framing", "10 Channels · Rolling Buffer · Planned UART/I2C/SPI + CRC-16", fc=PANEL, ec=PURPLE, title_fs=8.6, sub_fs=6.7)
    _arrow(ax, 0.515, 0.80, 0.491, 0.80, color=RED, ls="--", lw=1.5)
    _arrow(ax, 0.418, 0.768, 0.418, 0.747, color=PURPLE)
    _arrow(ax, 0.30, 0.735, 0.345, 0.735, color=BLUE, ls=":", lw=1.5)

    # Zone C boxes
    _box(ax, 0.72, 0.768, 0.23, 0.064, "Streamlit SIL Console", "Live Plots · Fault Controls · Audit Logs", fc=PANEL, ec=GREEN, title_fs=8.7, sub_fs=6.7)
    _box(ax, 0.72, 0.684, 0.23, 0.062, "Evaluation & Reports", "Precision, Recall, F1, FPR, MTTR", fc=PANEL, ec=GREEN, title_fs=8.7, sub_fs=6.7)

    # Main vertical FDIR pipeline
    _box(ax, 0.26, 0.55, 0.48, 0.072, "1. Causal Feature Extraction", "Nominal Z-Scores  ·  Rolling Mean/Std (w=5)  ·  First-Difference Delta  (No Future Leakage)", fc=PANEL, ec=BLUE, title_fs=10.3, sub_fs=7.5)
    _arrow(ax, 0.50, 0.684, 0.50, 0.623, color=BLUE)

    # Advisory AI layer box
    ax.add_patch(FancyBboxPatch((0.10, 0.378), 0.80, 0.135, boxstyle="round,pad=0.002,rounding_size=0.014",
                                facecolor="#0F223A", edgecolor=BLUE, linewidth=1.6, linestyle="-", zorder=1))
    ax.text(0.50, 0.492, "ADVISORY AI LAYER  —  Generates Predictions Only (NEVER Directly Actuates Hardware)", ha="center", va="center", fontsize=8.6, fontweight="bold", color=BLUE, zorder=2)

    _box(ax, 0.13, 0.394, 0.31, 0.076, "2. AI Anomaly Detection", "Isolation Forest (Primary, 20 feats)\nBenchmarks: One-Class SVM & LOF", fc=PANEL, ec=BLUE, title_fs=9.8, sub_fs=7.2)
    _box(ax, 0.56, 0.394, 0.31, 0.076, "3. Fault Isolation & Classification", "Random Forest (Nominal + 8 Faults)\n+ Transparent Signature Rules", fc=PANEL, ec=BLUE, title_fs=9.8, sub_fs=7.2)

    _arrow(ax, 0.41, 0.55, 0.285, 0.471, color=BLUE)
    _arrow(ax, 0.442, 0.432, 0.558, 0.432, color=BLUE, label="Score / Flag", ly=0.452, label_color=BLUE)

    # Safety barrier line
    ax.plot([0.06, 0.94], [0.343, 0.343], color=YELLOW, linestyle="--", linewidth=2.0, zorder=2)
    ax.text(0.50, 0.343, "  STRICT SAFETY BOUNDARY: ML Output = Advisory Signal Only  ", ha="center", va="center", fontsize=8.1, fontweight="bold", color=YELLOW,
            bbox=dict(boxstyle="round,pad=0.22", facecolor=DARK_BG, edgecolor=YELLOW, lw=1.2), zorder=5)

    # Deterministic Safety & Recovery layer
    _box(ax, 0.07, 0.195, 0.34, 0.105, "4. Safety-Constrained Recovery Manager", "Deterministic Policy Engine:\n• Persistence (N=3)  • Confidence ≥ 0.55\n• Brownout Guard  • Cooldown & Retries (max 2)", fc="#2A2012", ec=YELLOW, lw=2.0, title_fs=9.4, sub_fs=7.0, title_color="#FEF08A")
    _box(ax, 0.47, 0.195, 0.20, 0.105, "5. Recovery Execution", "SIMULATION_DRY_RUN\nApproved Whitelist Only\n(No HW Commands)", fc="#261C12", ec=ORANGE, lw=1.8, title_fs=9.2, sub_fs=6.9, title_color="#FED7AA")
    _box(ax, 0.72, 0.195, 0.21, 0.105, "6. Verification Window", "Next 6 Telemetry Steps\nCheck Score & Thresholds\nLog MTTR & Outcome", fc="#142921", ec=GREEN, lw=1.8, title_fs=9.2, sub_fs=6.9, title_color="#BBF7D0")

    _arrow(ax, 0.285, 0.394, 0.25, 0.302, color=YELLOW, label="Advisory", lx=0.215, ly=0.36, label_color=YELLOW)
    _arrow(ax, 0.715, 0.394, 0.34, 0.302, color=YELLOW, label="Fault / Subsystem", lx=0.62, ly=0.362, label_color=YELLOW)
    _arrow(ax, 0.412, 0.247, 0.468, 0.247, color=ORANGE, label="Policy OK", ly=0.276, label_color=ORANGE)
    _arrow(ax, 0.672, 0.247, 0.718, 0.247, color=GREEN)

    # Outcomes
    _box(ax, 0.23, 0.06, 0.24, 0.078, "NORMAL OPERATION", "Resume Nominal Monitoring\nReset Subsystem Retry Counter", fc="#0E2C1D", ec=GREEN, lw=2.0, title_fs=10, sub_fs=7.2, title_color="#86EFAC")
    _box(ax, 0.57, 0.06, 0.25, 0.078, "SAFE MODE (SIMULATED)", "Minimal-Power Protective State\nAwait Operator Review / Reset", fc="#321419", ec=RED, lw=2.0, title_fs=10, sub_fs=7.2, title_color="#FECACA")

    _arrow(ax, 0.80, 0.194, 0.41, 0.14, color=GREEN, label="VERIFIED_SUCCESS", lx=0.60, ly=0.172, label_color="#86EFAC")
    _arrow(ax, 0.84, 0.194, 0.73, 0.14, color=RED, label="FAILED / RETRIES EXHAUSTED", lx=0.845, ly=0.165, label_color="#FCA5A5")
    _arrow(ax, 0.24, 0.194, 0.60, 0.14, color=RED, ls="--", lw=1.4, label="Critical Brownout", lx=0.35, ly=0.16, label_color="#FCA5A5")

    # Monitoring side arrows to Zone C
    _arrow(ax, 0.87, 0.47, 0.895, 0.684, color=GREEN, ls=":", lw=1.4)

    ax.text(0.50, 0.02, "Diagram Label: Software-in-the-Loop (SIL) Research Architecture  |  Kongu Engineering College — Dept. of IT", ha="center", va="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "architecture.png", bbox_inches="tight", facecolor=DARK_BG)
    plt.close(fig)


def make_recovery_workflow_diagram() -> None:
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=180)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.93, "Deterministic Safety-Constrained Recovery & Verification Workflow", ha="center", va="center", fontsize=14.5, fontweight="bold", color=TEXT)
    ax.text(0.5, 0.88, "All recovery actions execute strictly in SIMULATION_DRY_RUN mode — Retries bounded to prevent reset loops", ha="center", va="center", fontsize=9, color=YELLOW)

    steps = [
        (0.04, 0.56, 0.15, 0.18, "Gate 1\nPersistence", "Consecutive\nanomalies ≥ 3?", BLUE),
        (0.22, 0.56, 0.15, 0.18, "Gate 2\nBrownout Guard", "Bus V ≤ 6.25V?\n→ Immediate\nSAFE_MODE", RED),
        (0.40, 0.56, 0.15, 0.18, "Gate 3\nConfidence", "Hybrid Isolation\nConf ≥ 0.55?", BLUE),
        (0.58, 0.56, 0.15, 0.18, "Gate 4–5\nCooldown / Retry", "Cooldown ≥ 6s\nRetries < 2?", YELLOW),
        (0.76, 0.56, 0.19, 0.18, "Gate 6\nPolicy Whitelist", "Execute Approved\nAction (DRY-RUN)\nStart 6s Verify", ORANGE),
    ]
    for x, y, w, h, title, sub, ec in steps:
        _box(ax, x, y, w, h, title, sub, fc=PANEL, ec=ec, title_fs=9.3, sub_fs=7.3)
    for i in range(4):
        _arrow(ax, steps[i][0] + steps[i][2], 0.65, steps[i + 1][0], 0.65, color=GREEN)

    # Bottom outcomes
    _box(ax, 0.10, 0.18, 0.24, 0.17, "HOLD / MONITOR", "No action issued yet;\nlog safety gate reason", fc=PANEL, ec=MUTED, title_fs=9.5, sub_fs=7.5)
    _box(ax, 0.40, 0.18, 0.24, 0.17, "VERIFIED_SUCCESS", "Score & subsystem\nhealthy in tail window;\nreset retry counter", fc="#0E2C1D", ec=GREEN, title_fs=9.5, sub_fs=7.4, title_color="#86EFAC")
    _box(ax, 0.70, 0.18, 0.25, 0.17, "SAFE_MODE ESCALATION", "Retries exhausted or\ncritical brownout;\nminimal-power latch", fc="#321419", ec=RED, title_fs=9.5, sub_fs=7.4, title_color="#FECACA")

    _arrow(ax, 0.115, 0.56, 0.18, 0.35, color=MUTED, ls="--", label="No", lx=0.125, ly=0.45)
    _arrow(ax, 0.475, 0.56, 0.27, 0.35, color=MUTED, ls="--", label="No", lx=0.35, ly=0.47)
    _arrow(ax, 0.295, 0.56, 0.78, 0.35, color=RED, ls="--", label="Yes (Critical V)", lx=0.52, ly=0.44, label_color="#FCA5A5")
    _arrow(ax, 0.655, 0.56, 0.80, 0.35, color=RED, ls="--", label="Retries = 2", lx=0.73, ly=0.46, label_color="#FCA5A5")
    _arrow(ax, 0.855, 0.56, 0.54, 0.35, color=GREEN, label="Tail Window OK", lx=0.68, ly=0.42, label_color="#86EFAC")
    _arrow(ax, 0.875, 0.56, 0.86, 0.35, color=RED, label="Failed", lx=0.905, ly=0.45, label_color="#FCA5A5")

    ax.text(0.5, 0.06, "Software-in-the-Loop Demonstration  |  Matches src/recovery/recovery_manager.py & hardware/stm32_obc/fdir_policy.c", ha="center", va="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "recovery_workflow.png", bbox_inches="tight", facecolor=DARK_BG)
    plt.close(fig)


def make_hardware_concept_diagram() -> None:
    fig, ax = plt.subplots(figsize=(13, 6.8), dpi=180)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.93, "STM32 / ESP32 Laboratory Hardware-in-the-Loop (HIL) Concept", ha="center", va="center", fontsize=15, fontweight="bold", color=TEXT)
    ax.text(0.5, 0.885, "ILLUSTRATIVE PROTOTYPE CONCEPT — Planned Months 3–5 Integration (Physical Circuit Not Yet Assembled)", ha="center", va="center", fontsize=9.2, fontweight="bold", color=YELLOW)

    # ESP32 Emulator
    _box(ax, 0.05, 0.34, 0.25, 0.42, "ESP32 DevKit\nSubsystem Emulator", "Emulates:\n• EPS (V/I profiles)\n• Thermal (Bat/PCB T)\n• Comm (RSSI/Loss)\n• Payload & Heartbeat\n\nBench Fault Cmds:\nf0..f8 via USB Serial", fc="#17233B", ec=PURPLE, lw=2.2, title_fs=10.5, sub_fs=7.6)

    # Sensors
    _box(ax, 0.37, 0.13, 0.26, 0.18, "Local Reference Sensors (I²C)", "INA219 (Power) · TMP117 (Temp)\nMPU6050 / HMC5883L (Payload)", fc="#132638", ec=BLUE, lw=1.8, title_fs=9.3, sub_fs=7.3)

    # STM32 OBC
    _box(ax, 0.37, 0.38, 0.26, 0.38, "STM32 Nucleo\nPrimary OBC", "Runs C Firmware:\n• CRC-16 Frame Parser\n• Hardware Watchdog\n• Deterministic FDIR\n  Safety Policy\n• DRY_RUN_RECOVERY=1\n• Status LEDs (GPIO)", fc="#162936", ec=GREEN, lw=2.2, title_fs=10.5, sub_fs=7.6)

    # Host PC
    _box(ax, 0.71, 0.38, 0.24, 0.38, "Host PC / Ground Station\n(Python 3.10+)", "Current Working SIL:\n• Isolation Forest\n• Random Forest\n• Streamlit Console\n• Experiment Logger\n\nReceives USB-UART\nTelemetry Mirror", fc="#142336", ec=BLUE, lw=2.2, title_fs=10.2, sub_fs=7.5)

    # Status LEDs
    _box(ax, 0.71, 0.13, 0.24, 0.18, "GPIO / Optional SPI", "Green: NORMAL\nYellow: WARNING\nRed: SAFE_MODE\nSPI: SD Log / RF Link", fc="#241E14", ec=YELLOW, lw=1.6, title_fs=9.3, sub_fs=7.3)

    # Connections
    _arrow(ax, 0.30, 0.58, 0.37, 0.58, color=PURPLE, lw=2.2, label="UART1\n115200\nCRC-16", ly=0.65, label_color=PURPLE)
    _arrow(ax, 0.37, 0.50, 0.30, 0.50, color=ORANGE, ls="--", lw=1.6, label="Dry-Run\nAdvisory", ly=0.43, label_color=ORANGE)
    _arrow(ax, 0.50, 0.31, 0.50, 0.38, color=BLUE, lw=2.0, label="I²C1 (400 kHz)", lx=0.58, ly=0.345, label_color=BLUE)
    _arrow(ax, 0.63, 0.58, 0.71, 0.58, color=GREEN, lw=2.2, label="USB VCP\n(UART2)", ly=0.64, label_color=GREEN)
    _arrow(ax, 0.71, 0.50, 0.63, 0.50, color=BLUE, ls="--", lw=1.6, label="AI Flag", ly=0.44, label_color=BLUE)
    _arrow(ax, 0.63, 0.42, 0.71, 0.24, color=YELLOW, lw=1.6, label="GPIO / SPI", lx=0.68, ly=0.31, label_color=YELLOW)

    ax.text(0.5, 0.04, "Illustrative Prototype Concept · Provisional pin assignments documented in hardware/hardware_architecture.md (verify board schematic before wiring)", ha="center", va="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "hardware_concept.png", bbox_inches="tight", facecolor=DARK_BG)
    plt.close(fig)


def make_cubesat_internal_concept() -> None:
    fig, ax = plt.subplots(figsize=(11, 6.8), dpi=180)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.935, "1U CubeSat Internal Electronics Stack — Functional Concept", ha="center", va="center", fontsize=15, fontweight="bold", color=TEXT)
    ax.text(0.5, 0.89, "ILLUSTRATIVE PROTOTYPE CONCEPT — Logical Mapping of Subsystems to Telemetry Channels", ha="center", va="center", fontsize=9.2, fontweight="bold", color=YELLOW)

    # Outer chassis frame
    ax.add_patch(FancyBboxPatch((0.20, 0.14), 0.34, 0.69, boxstyle="round,pad=0.01,rounding_size=0.02",
                                facecolor="#0F172A", edgecolor="#64748B", linewidth=3.0, zorder=1))
    ax.text(0.37, 0.85, "1U Structural Frame (10 × 10 × 10 cm)", ha="center", va="center", fontsize=8.5, color=MUTED)

    # Standoffs
    for sx in (0.225, 0.515):
        ax.plot([sx, sx], [0.16, 0.81], color="#475569", linewidth=4, zorder=2)

    layers = [
        (0.24, 0.68, 0.26, 0.105, "Payload / Sensor Board", "Magnetometer / IMU / Env", PURPLE),
        (0.24, 0.55, 0.26, 0.105, "Communication Board", "UHF / RF Transceiver & Antenna", ORANGE),
        (0.24, 0.42, 0.26, 0.105, "OBC / Data Handling (STM32)", "FDIR Policy + Watchdog + SRAM", GREEN),
        (0.24, 0.29, 0.26, 0.105, "EPS & Power Dist.", "2S Li-Ion Bus, Solar Regulation", BLUE),
        (0.24, 0.17, 0.26, 0.095, "Battery & Thermal Pack", "Thermistors & Heater Control", RED),
    ]
    for x, y, w, h, title, sub, ec in layers:
        _box(ax, x, y, w, h, title, sub, fc="#131F35", ec=ec, lw=2.0, title_fs=9.3, sub_fs=7.2)

    # Right side callouts mapped to channels
    notes = [
        (0.60, 0.73, "sensor_reading (µT)\nnode_heartbeat_ms (ms)", PURPLE),
        (0.60, 0.60, "comm_rssi_dbm (dBm)\npacket_loss_pct (%)", ORANGE),
        (0.60, 0.47, "cpu_utilization_pct (%)\nmemory_usage_pct (%)\nboard_temp_c (°C)", GREEN),
        (0.60, 0.34, "bus_voltage_v (V)\nbus_current_a (A)", BLUE),
        (0.60, 0.215, "battery_temp_c (°C)\nHeater/Thermal Guard", RED),
    ]
    for nx, ny, txt, col in notes:
        _arrow(ax, 0.505, ny, nx - 0.01, ny, color=col, lw=1.6)
        ax.text(nx, ny, txt, ha="left", va="center", fontsize=8.8, color=TEXT,
                bbox=dict(boxstyle="round,pad=0.35", facecolor=PANEL, edgecolor=col, lw=1.4))

    ax.text(0.5, 0.06, "Illustrative Prototype Concept · Does NOT represent a fabricated flight unit or completed hardware assembly", ha="center", va="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "cubesat_internal_concept.png", bbox_inches="tight", facecolor=DARK_BG)
    plt.close(fig)


def make_comm_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(12.5, 5.4), dpi=180)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.91, "Framed Telemetry Packet & Bus Communication Architecture", ha="center", va="center", fontsize=14.5, fontweight="bold", color=TEXT)
    ax.text(0.5, 0.85, "ILLUSTRATIVE PROTOTYPE CONCEPT — Binary Frame (33 Bytes) Defined in hardware/communication_protocol/packet_codec.h", ha="center", va="center", fontsize=8.8, color=BLUE)

    fields = [
        ("SOF\n0xAA55", "2 B", 0.08, "#1E293B", YELLOW),
        ("HDR\nVer/Type\nSeq/TS", "8 B", 0.14, PANEL, BLUE),
        ("MODE &\nFLAGS", "2 B", 0.09, PANEL, PURPLE),
        ("EPS\nV / I", "4 B", 0.09, PANEL, BLUE),
        ("THERM\nBat/PCB", "4 B", 0.10, PANEL, RED),
        ("COMM\nRSSI/Loss", "4 B", 0.10, PANEL, ORANGE),
        ("PAY/OBC\nSens/CPU\nRAM/HB", "6 B", 0.14, PANEL, GREEN),
        ("CRC-16\nCCITT", "2 B", 0.09, "#2A2012", YELLOW),
        ("EOF\n0x55", "1 B", 0.07, "#1E293B", YELLOW),
    ]
    x = 0.05
    for title, sz, w, fc, ec in fields:
        _box(ax, x, 0.45, w - 0.008, 0.27, title, sz, fc=fc, ec=ec, lw=1.7, title_fs=8.5, sub_fs=7.5)
        x += w

    # Bracket note under CRC covered range
    ax.plot([0.13, 0.782], [0.39, 0.39], color=YELLOW, lw=1.8)
    ax.plot([0.13, 0.13], [0.39, 0.43], color=YELLOW, lw=1.8)
    ax.plot([0.782, 0.782], [0.39, 0.43], color=YELLOW, lw=1.8)
    ax.text(0.456, 0.34, "CRC-16-CCITT Coverage (poly=0x1021, init=0xFFFF) — Corrupt frames discarded before AI inference", ha="center", va="center", fontsize=8.3, color=YELLOW)

    # Bottom bus badges
    buses = [
        (0.06, 0.11, 0.20, 0.14, "UART1 (115200 8N1)", "ESP32 ↔ STM32\n3.3V TTL + Common GND", PURPLE),
        (0.29, 0.11, 0.20, 0.14, "UART2 / USB VCP", "STM32 ↔ Host PC\nJSONL / Binary Mirror", GREEN),
        (0.52, 0.11, 0.20, 0.14, "I²C1 (400 kHz)", "Local Sensors:\nINA219, TMP117, IMU", BLUE),
        (0.75, 0.11, 0.20, 0.14, "SPI1 & GPIO", "SD Log / RF Option\nStatus LEDs & Watchdog", ORANGE),
    ]
    for bx, by, bw, bh, bt, bs, ec in buses:
        _box(ax, bx, by, bw, bh, bt, bs, fc=PANEL, ec=ec, lw=1.5, title_fs=8.8, sub_fs=7.1)

    fig.savefig(OUT_DIR / "hardware_comm_architecture.png", bbox_inches="tight", facecolor=DARK_BG)
    plt.close(fig)


if __name__ == "__main__":
    make_architecture_diagram()
    make_recovery_workflow_diagram()
    make_hardware_concept_diagram()
    make_cubesat_internal_concept()
    make_comm_architecture_diagram()
    print(f"Generated 5 diagrams in {OUT_DIR}")
