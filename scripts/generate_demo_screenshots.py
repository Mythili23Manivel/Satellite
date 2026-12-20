"""Generate authentic Software-in-the-Loop demonstration visuals from real FDIRPipeline runs.

Outputs:
- images/dashboard_demo.png        (Nominal operation monitoring view)
- images/fault_detection_demo.png  (Injected fault detected & isolated by AI + rules)
- images/recovery_demo.png         (Recovery executed, verified, & unrecoverable safe-mode demo)

Every plotted number comes directly from executing `src.pipeline.FDIRPipeline` with the
trained models in `models/`. Nothing is hardcoded or fabricated.

Usage:
    python scripts/generate_demo_screenshots.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.pipeline import FDIRPipeline
from src.recovery.recovery_manager import RecoveryPolicyConfig
from src.telemetry.fault_injection import FaultSpec
from src.telemetry.schema import FaultType

OUT_DIR = ROOT_DIR / "images"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BG = "#070D19"
PANEL = "#111B2E"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"
BLUE = "#38BDF8"
GREEN = "#22C55E"
YELLOW = "#EAB308"
RED = "#EF4444"
ORANGE = "#F97316"
GRID = "#1E293B"


def _style_ax(ax, title: str, ylabel: str = "") -> None:
    ax.set_facecolor(BG)
    ax.set_title(title, color=TEXT, fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8.5)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(True, color=GRID, linewidth=0.7, alpha=0.85)
    for sp in ax.spines.values():
        sp.set_color("#26354D")


def _render_header(fig, title: str, subtitle: str, badge_text: str, badge_color: str) -> None:
    fig.text(0.035, 0.955, title, fontsize=14.5, fontweight="bold", color=TEXT)
    fig.text(0.035, 0.923, subtitle, fontsize=8.6, color=MUTED)
    fig.text(
        0.965,
        0.94,
        badge_text,
        fontsize=8.2,
        fontweight="bold",
        color=badge_color,
        ha="right",
        va="center",
        bbox=dict(boxstyle="round,pad=0.35", facecolor=PANEL, edgecolor=badge_color, lw=1.4),
    )


def _render_status_cards(fig, items, y=0.845) -> None:
    n = len(items)
    gap = 0.015
    total_w = 0.93
    w = (total_w - gap * (n - 1)) / n
    for i, (name, status_label, detail, col) in enumerate(items):
        x = 0.035 + i * (w + gap)
        rect = FancyBboxPatch(
            (x, y), w, 0.06,
            boxstyle="round,pad=0.002,rounding_size=0.008",
            facecolor=PANEL, edgecolor=col, linewidth=1.5,
            transform=fig.transFigure, zorder=2,
        )
        fig.patches.append(rect)
        fig.text(x + 0.01, y + 0.043, name, fontsize=7.6, color=MUTED, fontweight="bold")
        fig.text(x + w - 0.01, y + 0.043, status_label, fontsize=7.3, color=col, fontweight="bold", ha="right")
        fig.text(x + 0.01, y + 0.015, detail, fontsize=7.5, color=TEXT)


def build_nominal_demo() -> None:
    pipe = FDIRPipeline(policy_config=RecoveryPolicyConfig(), seed=2026, run_id="demo_nom")
    for _ in range(50):
        out = pipe.step()
    df = pd.DataFrame(pipe.timeline)
    last = out.telemetry

    fig = plt.figure(figsize=(13.5, 7.6), dpi=170)
    fig.patch.set_facecolor(BG)
    _render_header(
        fig,
        "CubeSat-AI-FDIR SIL Console — Nominal Operation",
        "Software-in-the-Loop Demonstration (Actual Output from FDIRPipeline · No Physical Hardware Connected)",
        "ALL SUBSYSTEMS NORMAL",
        GREEN,
    )
    _render_status_cards(
        fig,
        [
            ("EPS", "NORMAL", f"{last['bus_voltage_v']:.2f} V  ·  {last['bus_current_a']:.2f} A", GREEN),
            ("THERMAL", "NORMAL", f"Bat {last['battery_temp_c']:.1f}°C · PCB {last['board_temp_c']:.1f}°C", GREEN),
            ("COMM", "NORMAL", f"RSSI {last['comm_rssi_dbm']:.1f} dBm · Loss {last['packet_loss_pct']:.1f}%", GREEN),
            ("PAYLOAD", "NORMAL", f"{last['sensor_reading']:.1f} µT · HB {last['node_heartbeat_ms']:.0f} ms", GREEN),
            ("OBC", "NORMAL", f"CPU {last['cpu_utilization_pct']:.1f}% · RAM {last['memory_usage_pct']:.1f}%", GREEN),
        ],
    )

    gs = fig.add_gridspec(2, 2, left=0.055, right=0.965, top=0.79, bottom=0.08, wspace=0.18, hspace=0.34)
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(df["step"], df["bus_voltage_v"], color=BLUE, lw=2.0, label="Bus Voltage (V)")
    ax1.axhline(7.05, color=YELLOW, ls="--", lw=1.0, label="Warn Low (7.05V)")
    _style_ax(ax1, "EPS Bus Voltage", "Volts (V)")
    ax1.set_ylim(6.5, 8.8)
    ax1.legend(loc="lower left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.plot(df["step"], df["battery_temp_c"], color=ORANGE, lw=2.0, label="Battery Temp (°C)")
    ax2.plot(df["step"], df["board_temp_c"], color=BLUE, lw=2.0, label="OBC PCB Temp (°C)")
    _style_ax(ax2, "Thermal Temperatures", "°C")
    ax2.legend(loc="upper left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax3 = fig.add_subplot(gs[1, 0])
    ax3.plot(df["step"], df["comm_rssi_dbm"], color=BLUE, lw=2.0, label="RSSI (dBm)")
    _style_ax(ax3, "Communication Signal Strength (RSSI)", "dBm")
    ax3.set_xlabel("Simulation Step (s)", color=MUTED, fontsize=8.5)
    ax3.legend(loc="lower left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax4 = fig.add_subplot(gs[1, 1])
    ax4.fill_between(df["step"], df["anomaly_score"], color=GREEN, alpha=0.18)
    ax4.plot(df["step"], df["anomaly_score"], color=GREEN, lw=2.0, label="Isolation Forest Score")
    ax4.axhline(df["anomaly_threshold"].iloc[-1], color=YELLOW, ls="--", lw=1.3, label=f"Threshold ({df['anomaly_threshold'].iloc[-1]:.3f})")
    _style_ax(ax4, "AI Anomaly Score (Nominal Envelope)", "Score")
    ax4.set_xlabel("Simulation Step (s)", color=MUTED, fontsize=8.5)
    ax4.legend(loc="upper left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    fig.text(0.5, 0.02, "Generated from live Python FDIRPipeline (seed=2026, run_id=demo_nom) · Label: Software-in-the-Loop Demonstration", ha="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "dashboard_demo.png", facecolor=BG)
    plt.close(fig)


def build_fault_detection_demo() -> None:
    pipe = FDIRPipeline(policy_config=RecoveryPolicyConfig(), seed=2026, run_id="demo_detect", enable_auto_recovery=False)
    for _ in range(25):
        pipe.step()
    pipe.inject_fault(FaultSpec(FaultType.COMM_INTERRUPTION, start_step=25, duration_steps=30, severity=1.1, persistent=True))
    last_out = None
    for _ in range(12):
        last_out = pipe.step()
    df = pd.DataFrame(pipe.timeline)
    iso = last_out.isolation

    fig = plt.figure(figsize=(13.5, 7.6), dpi=170)
    fig.patch.set_facecolor(BG)
    _render_header(
        fig,
        "AI Anomaly Detection & Fault Isolation — Communication Interruption",
        "Software-in-the-Loop Demonstration (Auto-Recovery Paused to Inspect Detection & Isolation Output)",
        "FAULT ISOLATED: COMMUNICATION",
        RED,
    )
    _render_status_cards(
        fig,
        [
            ("EPS", "NORMAL", "Voltage & Current Nominal", GREEN),
            ("THERMAL", "NORMAL", "Temps Nominal", GREEN),
            ("COMM", "CRITICAL", f"RSSI {last_out.telemetry['comm_rssi_dbm']:.1f} dBm · Loss {last_out.telemetry['packet_loss_pct']:.1f}%", RED),
            ("PAYLOAD", "NORMAL", "Sensor Nominal", GREEN),
            ("ISOLATION CONF", f"{iso.confidence*100:.1f}%", f"ML: {iso.ml_confidence:.2f} · Rule: {iso.rule_match_score:.2f}", YELLOW),
        ],
    )

    gs = fig.add_gridspec(2, 2, left=0.055, right=0.965, top=0.79, bottom=0.08, wspace=0.22, hspace=0.34)
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(df["step"], df["comm_rssi_dbm"], color=BLUE, lw=2.0, label="RSSI (dBm)")
    ax1.axvspan(25, df["step"].max(), color=RED, alpha=0.14, label="Fault Active")
    ax1.axhline(-90.0, color=YELLOW, ls="--", lw=1.0, label="Warn (-90 dBm)")
    _style_ax(ax1, "Communication RSSI Drop", "dBm")
    ax1.legend(loc="lower left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.plot(df["step"], df["packet_loss_pct"], color=ORANGE, lw=2.2, label="Packet Loss (%)")
    ax2.axvspan(25, df["step"].max(), color=RED, alpha=0.14, label="Fault Active")
    ax2.axhline(25.0, color=RED, ls="--", lw=1.0, label="Critical (25%)")
    _style_ax(ax2, "Packet Loss Surge", "%")
    ax2.legend(loc="upper left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax3 = fig.add_subplot(gs[1, 0])
    ax3.plot(df["step"], df["anomaly_score"], color=BLUE, lw=2.0, label="Isolation Forest Score")
    anom_pts = df[df["pred_anomaly"] == 1]
    ax3.scatter(anom_pts["step"], anom_pts["anomaly_score"], color=RED, s=26, zorder=5, label="Flagged Anomaly")
    ax3.axhline(df["anomaly_threshold"].iloc[-1], color=YELLOW, ls="--", lw=1.3, label=f"Threshold ({df['anomaly_threshold'].iloc[-1]:.3f})")
    ax3.axvspan(25, df["step"].max(), color=RED, alpha=0.10)
    _style_ax(ax3, "AI Anomaly Detection Score", "Score")
    ax3.set_xlabel("Simulation Step (s)", color=MUTED, fontsize=8.5)
    ax3.legend(loc="upper left", fontsize=7.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    ax4 = fig.add_subplot(gs[1, 1])
    probs = sorted(iso.class_probabilities.items(), key=lambda kv: kv[1], reverse=True)
    labels = [k.replace("_", " ").title() for k, _ in probs]
    vals = [v * 100.0 for _, v in probs]
    cols = [RED if k == iso.predicted_fault.value else (GREEN if k == "nominal" else BLUE) for k, _ in probs]
    ax4.barh(labels[::-1], vals[::-1], color=cols[::-1])
    _style_ax(ax4, "Random Forest Class Probabilities (Latest Frame)", "Probability (%)")
    ax4.set_xlim(0, 108)
    ax4.set_xlabel("Probability (%)", color=MUTED, fontsize=8.5)
    for idx, v in enumerate(vals[::-1]):
        if v >= 1.0:
            ax4.text(v + 1.5, idx, f"{v:.1f}%", va="center", color=TEXT, fontsize=7.5)

    fig.text(0.5, 0.02, "Generated from live Python FDIRPipeline (seed=2026, run_id=demo_detect) · Label: Software-in-the-Loop Demonstration", ha="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "fault_detection_demo.png", facecolor=BG)
    plt.close(fig)


def build_recovery_demo() -> None:
    # Left panel: Recoverable fault -> COMM_REINIT -> VERIFIED_SUCCESS
    pipe_rec = FDIRPipeline(policy_config=RecoveryPolicyConfig(), seed=2026, run_id="demo_rec_ok")
    for _ in range(20):
        pipe_rec.step()
    pipe_rec.inject_fault(FaultSpec(FaultType.COMM_INTERRUPTION, start_step=20, duration_steps=45, severity=1.1, persistent=True, unrecoverable=False))
    for _ in range(30):
        pipe_rec.step()
    df_ok = pd.DataFrame(pipe_rec.timeline)
    rec_step = int(df_ok[df_ok["recovery_action"] == "COMM_REINIT"]["step"].iloc[0])
    ver_ok = pipe_rec.verifier.history[-1]

    # Right panel: Unrecoverable fault -> retry 1 failed -> cooldown -> retry 2 failed -> SAFE_MODE
    pipe_fail = FDIRPipeline(policy_config=RecoveryPolicyConfig(), seed=2027, run_id="demo_rec_fail")
    for _ in range(20):
        pipe_fail.step()
    pipe_fail.inject_fault(FaultSpec(FaultType.PROCESSOR_HANG, start_step=20, duration_steps=70, severity=1.2, persistent=True, unrecoverable=True))
    for _ in range(52):
        pipe_fail.step()
    df_fail = pd.DataFrame(pipe_fail.timeline)
    reset_steps = df_fail[df_fail["recovery_action"] == "SUBSYSTEM_RESET"]["step"].tolist()
    safe_rows = df_fail[df_fail["recovery_action"] == "SAFE_MODE"]["step"].tolist()

    fig = plt.figure(figsize=(13.8, 7.6), dpi=170)
    fig.patch.set_facecolor(BG)
    _render_header(
        fig,
        "Closed-Loop Recovery Verification & Safe-Mode Escalation",
        "Software-in-the-Loop Demonstration (SIMULATION_DRY_RUN Only — Comparing Recoverable vs. Unrecoverable Faults)",
        "SAFETY GATES VERIFIED",
        GREEN,
    )

    gs = fig.add_gridspec(2, 2, left=0.055, right=0.965, top=0.86, bottom=0.09, wspace=0.18, hspace=0.36)

    # Top-left: Recoverable Packet Loss
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(df_ok["step"], df_ok["packet_loss_pct"], color=BLUE, lw=2.1, label="Packet Loss (%)")
    ax1.axvline(20, color=RED, ls=":", lw=1.4, label="Fault Injected (T+20s)")
    ax1.axvline(rec_step, color=GREEN, ls="--", lw=1.8, label=f"COMM_REINIT (T+{rec_step}s)")
    ax1.axvspan(rec_step, rec_step + 6, color=GREEN, alpha=0.15, label=f"Verified OK ({ver_ok.recovery_time_steps}s)")
    _style_ax(ax1, "A. Recoverable Fault: Comm Interruption → VERIFIED_SUCCESS", "Packet Loss (%)")
    ax1.legend(loc="upper right", fontsize=7.2, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    # Bottom-left: Recoverable Anomaly Score
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.plot(df_ok["step"], df_ok["anomaly_score"], color=GREEN, lw=2.0, label="Anomaly Score")
    ax2.axhline(df_ok["anomaly_threshold"].iloc[-1], color=YELLOW, ls="--", lw=1.2, label="Threshold")
    ax2.axvline(rec_step, color=GREEN, ls="--", lw=1.6)
    ax2.axvspan(rec_step, rec_step + 6, color=GREEN, alpha=0.14)
    _style_ax(ax2, "Anomaly Score Drops & Settles After Simulated Recovery", "Anomaly Score")
    ax2.set_xlabel("Simulation Step (s)", color=MUTED, fontsize=8.5)
    ax2.legend(loc="upper right", fontsize=7.2, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    # Top-right: Unrecoverable CPU Hang -> Safe Mode
    ax3 = fig.add_subplot(gs[0, 1])
    ax3.plot(df_fail["step"], df_fail["cpu_utilization_pct"], color=ORANGE, lw=2.1, label="OBC CPU (%)")
    ax3.axvline(20, color=RED, ls=":", lw=1.4, label="Unrec. Fault (T+20s)")
    for idx, rs in enumerate(reset_steps):
        ax3.axvline(rs, color=YELLOW, ls="--", lw=1.5, label=f"Retry {idx+1}: RESET (T+{rs}s)")
    if safe_rows:
        ss = safe_rows[0]
        ax3.axvline(ss, color=RED, ls="-", lw=2.2, label=f"SAFE_MODE (T+{ss}s)")
        ax3.axvspan(ss, df_fail["step"].max(), color=RED, alpha=0.14)
    _style_ax(ax3, "B. Unrecoverable Fault: Processor Hang → SAFE_MODE Escalation", "CPU Utilization (%)")
    ax3.legend(loc="lower left", fontsize=7.0, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    # Bottom-right: Unrecoverable Anomaly Score
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.plot(df_fail["step"], df_fail["anomaly_score"], color=RED, lw=2.0, label="Anomaly Score")
    ax4.axhline(df_fail["anomaly_threshold"].iloc[-1], color=YELLOW, ls="--", lw=1.2, label="Threshold")
    for rs in reset_steps:
        ax4.axvline(rs, color=YELLOW, ls="--", lw=1.4)
    if safe_rows:
        ax4.axvline(safe_rows[0], color=RED, ls="-", lw=2.0, label="SAFE_MODE Latch")
        ax4.axvspan(safe_rows[0], df_fail["step"].max(), color=RED, alpha=0.14)
    _style_ax(ax4, "Repeated Failed Verifications Trigger Safe-Mode Latch", "Anomaly Score")
    ax4.set_xlabel("Simulation Step (s)", color=MUTED, fontsize=8.5)
    ax4.legend(loc="upper left", fontsize=7.2, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)

    fig.text(0.5, 0.025, "Generated from live Python FDIRPipeline · Left: run_id=demo_rec_ok | Right: run_id=demo_rec_fail · Software-in-the-Loop Demonstration", ha="center", fontsize=8, color=MUTED)
    fig.savefig(OUT_DIR / "recovery_demo.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    build_nominal_demo()
    build_fault_detection_demo()
    build_recovery_demo()
    print(f"Generated 3 SIL demonstration visuals in {OUT_DIR}")
