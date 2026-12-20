"""Reusable HTML status card helpers for the CubeSat-AI-FDIR Streamlit console."""

from __future__ import annotations

import streamlit as st

STATUS_STYLE = {
    "normal": ("#22C55E", "rgba(34, 197, 94, 0.14)", "NORMAL"),
    "warning": ("#EAB308", "rgba(234, 179, 8, 0.16)", "WARNING"),
    "critical": ("#EF4444", "rgba(239, 68, 68, 0.18)", "CRITICAL"),
    "offline": ("#94A3B8", "rgba(100, 116, 139, 0.18)", "OFFLINE / UNKNOWN"),
}


def inject_dashboard_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #070D19;
            color: #E2E8F0;
        }
        section[data-testid="stSidebar"] {
            background-color: #0B1220;
            border-right: 1px solid rgba(148, 163, 184, 0.18);
        }
        .sil-banner {
            background: linear-gradient(90deg, rgba(14,165,233,0.18), rgba(234,179,8,0.16));
            border: 1px solid rgba(56,189,248,0.45);
            border-left: 5px solid #38BDF8;
            border-radius: 8px;
            padding: 10px 16px;
            margin-bottom: 14px;
            font-size: 0.88rem;
            color: #E2E8F0;
        }
        .safe-banner {
            background: rgba(239,68,68,0.20);
            border: 1px solid #EF4444;
            border-left: 6px solid #EF4444;
            border-radius: 8px;
            padding: 10px 16px;
            margin-bottom: 12px;
            font-weight: 600;
            color: #FEE2E2;
        }
        .sub-card {
            background-color: #111B2E;
            border: 1px solid rgba(148,163,184,0.18);
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 6px;
        }
        .sub-title {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            margin-bottom: 6px;
        }
        .sub-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.05em;
        }
        .kpi-card {
            background-color: #111B2E;
            border: 1px solid rgba(148,163,184,0.18);
            border-radius: 10px;
            padding: 12px 14px;
        }
        .kpi-label {
            font-size: 0.73rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #94A3B8;
        }
        .kpi-value {
            font-size: 1.25rem;
            font-weight: 700;
            color: #F1F5F9;
            margin-top: 3px;
        }
        .kpi-sub {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-top: 2px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_subsystem_card(name: str, status: str, detail: str) -> None:
    color, bg, label = STATUS_STYLE.get(status, STATUS_STYLE["offline"])
    st.markdown(
        f"""
        <div class="sub-card" style="border-top: 3px solid {color};">
            <div class="sub-title">{name}</div>
            <span class="sub-badge" style="color:{color}; background:{bg}; border:1px solid {color};">{label}</span>
            <div style="font-size:0.78rem; color:#CBD5E1; margin-top:8px;">{detail}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sub: str = "", accent: str = "#38BDF8") -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-left: 4px solid {accent};">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
