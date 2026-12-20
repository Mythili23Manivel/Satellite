"""Plotly chart builders for telemetry trends, anomaly scoring, and evaluation metrics."""

from __future__ import annotations

from typing import List

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.telemetry.schema import CHANNEL_SPECS

BG_COLOR = "#0B1220"
PANEL_COLOR = "#111B2E"
GRID_COLOR = "rgba(148, 163, 184, 0.14)"
TEXT_COLOR = "#E2E8F0"
MUTED_COLOR = "#94A3B8"

STATUS_HEX = {
    "normal": "#22C55E",
    "warning": "#EAB308",
    "critical": "#EF4444",
    "offline": "#64748B",
}


def _apply_dark_layout(fig: go.Figure, title: str, height: int = 300) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=TEXT_COLOR)),
        paper_bgcolor=PANEL_COLOR,
        plot_bgcolor=BG_COLOR,
        font=dict(color=TEXT_COLOR, family="Inter, Segoe UI, sans-serif", size=11),
        margin=dict(l=48, r=20, t=42, b=36),
        height=height,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=10, color=MUTED_COLOR),
        ),
        xaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR),
        yaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR),
    )
    return fig


def build_subsystem_trend_chart(
    df: pd.DataFrame,
    channels: List[str],
    title: str,
    height: int = 290,
) -> go.Figure:
    """Plot 1-2 related telemetry channels with optional warning threshold & event markers."""
    use_secondary = len(channels) == 2
    fig = make_subplots(specs=[[{"secondary_y": use_secondary}]])
    colors = ["#38BDF8", "#F97316", "#A78BFA"]

    for i, ch in enumerate(channels):
        spec = CHANNEL_SPECS[ch]
        fig.add_trace(
            go.Scatter(
                x=df["step"],
                y=df[ch],
                name=f"{spec.display_name} ({spec.unit})",
                mode="lines",
                line=dict(color=colors[i % len(colors)], width=2.2),
            ),
            secondary_y=(use_secondary and i == 1),
        )

    # Mark fault-active regions subtly
    if "is_fault" in df.columns and df["is_fault"].sum() > 0:
        fault_steps = df[df["is_fault"] == 1]["step"]
        if len(fault_steps) > 0:
            fig.add_vrect(
                x0=int(fault_steps.min()),
                x1=int(fault_steps.max()),
                fillcolor="rgba(239, 68, 68, 0.10)",
                line_width=0,
                annotation_text="Fault Active",
                annotation_position="top left",
                annotation_font=dict(size=9, color="#FCA5A5"),
            )

    # Mark recovery actions
    if "recovery_action" in df.columns:
        rec_rows = df[df["recovery_action"] != "NONE"]
        for _, r in rec_rows.iterrows():
            fig.add_vline(
                x=int(r["step"]),
                line_width=1.4,
                line_dash="dash",
                line_color="#22C55E" if r["recovery_action"] != "SAFE_MODE" else "#EF4444",
                annotation_text=str(r["recovery_action"]),
                annotation_position="bottom right",
                annotation_font=dict(size=9, color="#E2E8F0"),
            )

    _apply_dark_layout(fig, title, height=height)
    fig.update_xaxes(title_text="Simulation Step (s)")
    fig.update_yaxes(title_text=CHANNEL_SPECS[channels[0]].unit, secondary_y=False)
    if use_secondary:
        fig.update_yaxes(
            title_text=CHANNEL_SPECS[channels[1]].unit,
            secondary_y=True,
            gridcolor="rgba(0,0,0,0)",
        )
    return fig


def build_anomaly_score_chart(df: pd.DataFrame, height: int = 290) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["step"],
            y=df["anomaly_score"],
            name="Isolation Forest Score",
            mode="lines",
            line=dict(color="#38BDF8", width=2.2),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.12)",
        )
    )
    if "anomaly_threshold" in df.columns and len(df) > 0:
        thr = float(df["anomaly_threshold"].iloc[-1])
        fig.add_hline(
            y=thr,
            line_dash="dash",
            line_color="#EAB308",
            annotation_text=f"Threshold ({thr:.3f})",
            annotation_font=dict(size=10, color="#FDE047"),
        )
    if "pred_anomaly" in df.columns:
        anom_pts = df[df["pred_anomaly"] == 1]
        if len(anom_pts) > 0:
            fig.add_trace(
                go.Scatter(
                    x=anom_pts["step"],
                    y=anom_pts["anomaly_score"],
                    name="Flagged Anomaly",
                    mode="markers",
                    marker=dict(color="#EF4444", size=6, symbol="circle"),
                )
            )
    _apply_dark_layout(fig, "AI Anomaly Score Timeline (Higher = More Anomalous)", height=height)
    fig.update_xaxes(title_text="Simulation Step (s)")
    fig.update_yaxes(title_text="Anomaly Score")
    return fig


def build_probability_bar_chart(class_probs: dict[str, float], height: int = 260) -> go.Figure:
    items = sorted(class_probs.items(), key=lambda kv: kv[1], reverse=True)
    labels = [k.replace("_", " ").title() for k, _ in items]
    values = [v * 100.0 for _, v in items]
    colors = [
        "#22C55E" if k == "nominal" else "#38BDF8" for k, _ in items
    ]
    if values:
        top_key = items[0][0]
        if top_key != "nominal":
            colors[0] = "#EF4444"

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=colors),
            text=[f"{v:.1f}%" for v in values],
            textposition="auto",
        )
    )
    _apply_dark_layout(fig, "Random Forest Fault Class Probabilities", height=height)
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title_text="Probability (%)", range=[0, 105])
    return fig


def build_confusion_matrix_heatmap(cm_df: pd.DataFrame, height: int = 410) -> go.Figure:
    labels = [c.replace("_", " ").title() for c in cm_df.columns]
    fig = go.Figure(
        data=go.Heatmap(
            z=cm_df.values,
            x=labels,
            y=labels,
            colorscale="Blues",
            text=cm_df.values,
            texttemplate="%{text}",
            textfont=dict(size=10),
        )
    )
    _apply_dark_layout(fig, "Fault Isolation Confusion Matrix (Unseen Test Runs)", height=height)
    fig.update_xaxes(title_text="Predicted Fault Class", tickangle=-30)
    fig.update_yaxes(title_text="True Fault Class", autorange="reversed")
    return fig


def build_detector_comparison_chart(comp_df: pd.DataFrame, height: int = 310) -> go.Figure:
    fig = go.Figure()
    metrics = [
        ("precision", "Precision", "#38BDF8"),
        ("recall", "Recall", "#22C55E"),
        ("f1_score", "F1-Score", "#A78BFA"),
        ("false_alarm_rate", "False Alarm Rate", "#F97316"),
    ]
    for col, label, color in metrics:
        if col in comp_df.columns:
            fig.add_trace(
                go.Bar(
                    name=label,
                    x=comp_df["model"].str.replace("_", " ").str.title(),
                    y=comp_df[col],
                    marker=dict(color=color),
                    text=[f"{v:.3f}" for v in comp_df[col]],
                    textposition="outside",
                )
            )
    _apply_dark_layout(fig, "Anomaly Detector Benchmark (Unseen Test Runs)", height=height)
    fig.update_layout(barmode="group")
    fig.update_yaxes(range=[0, 1.15], title_text="Score")
    return fig
