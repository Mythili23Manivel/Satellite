"""CubeSat-AI-FDIR Interactive Software-in-the-Loop (SIL) Monitoring Dashboard.

Run locally:
    streamlit run app/dashboard.py

IMPORTANT: This dashboard displays simulated laboratory telemetry only. No physical
CubeSat, STM32, or ESP32 hardware is connected, and all recovery actions execute in
SIMULATION_DRY_RUN mode.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.components.cards import (
    inject_dashboard_css,
    render_kpi_card,
    render_subsystem_card,
)
from app.components.charts import (
    build_anomaly_score_chart,
    build_confusion_matrix_heatmap,
    build_detector_comparison_chart,
    build_probability_bar_chart,
    build_subsystem_trend_chart,
)
from src.pipeline import FDIRPipeline
from src.recovery.recovery_manager import RecoveryPolicyConfig
from src.telemetry.fault_injection import FAULT_CATALOG, FaultSpec
from src.telemetry.schema import (
    ALL_FAULTS,
    ALL_SUBSYSTEMS,
    FAULT_DISPLAY_NAMES,
    FAULT_SUBSYSTEM_MAP,
    OperatingMode,
)

MODELS_DIR = ROOT_DIR / "models"
REPORTS_DIR = ROOT_DIR / "reports"

st.set_page_config(
    page_title="CubeSat-AI-FDIR | SIL Mission Console",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_dashboard_css()


def _models_exist() -> bool:
    return (MODELS_DIR / "isolation_forest.joblib").exists() and (
        MODELS_DIR / "fault_classifier.joblib"
    ).exists()


def _init_session() -> None:
    if "pipeline" not in st.session_state:
        pipe = FDIRPipeline(
            policy_config=RecoveryPolicyConfig(),
            seed=2026,
            run_id="dashboard_sil_01",
            auto_cycle_modes=True,
            enable_auto_recovery=True,
        )
        # Warm up with 20 nominal frames so charts are immediately informative
        last = None
        for _ in range(20):
            last = pipe.step()
        st.session_state.pipeline = pipe
        st.session_state.last_output = last
        st.session_state.running = False
        st.session_state.experiment_history = []
        st.session_state.active_tab_override = None


def _log_experiment_snapshot(label: str) -> None:
    pipe: FDIRPipeline = st.session_state.pipeline
    if not pipe.timeline:
        return
    df = pd.DataFrame(pipe.timeline)
    st.session_state.experiment_history.append(
        {
            "Run ID": pipe.simulator.state.run_id,
            "Label": label,
            "Steps": len(df),
            "Anomalies Flagged": int(df["pred_anomaly"].sum()),
            "Recovery Actions": len(pipe.recovery_manager.decision_log),
            "Verified OK": sum(
                1 for v in pipe.verifier.history if v.status.value == "VERIFIED_SUCCESS"
            ),
            "Verified Failed": sum(
                1 for v in pipe.verifier.history if v.status.value == "VERIFIED_FAILED"
            ),
            "Safe Mode": "YES" if pipe.recovery_manager.safe_mode_active else "NO",
        }
    )


if not _models_exist():
    st.error(
        "Trained ML models were not found in `models/`. Run:\n\n"
        "```bash\n"
        "python -m src.detection.train_detector\n"
        "python -m src.isolation.train_classifier\n"
        "```"
    )
    st.stop()

_init_session()
pipe: FDIRPipeline = st.session_state.pipeline

# ---------- SIDEBAR CONTROLS ----------
with st.sidebar:
    st.markdown("### 🛰️ CubeSat-AI-FDIR Controls")
    st.caption("TNSCST Student Satellite Design Grant · Kongu Engineering College")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("▶ Start Sim", use_container_width=True, type="primary"):
            st.session_state.running = True
    with c2:
        if st.button("⏸ Stop Sim", use_container_width=True):
            st.session_state.running = False

    c3, c4 = st.columns(2)
    with c3:
        if st.button("⏭ Step +1", use_container_width=True):
            st.session_state.running = False
            st.session_state.last_output = pipe.step()
    with c4:
        if st.button("⏩ Step +10", use_container_width=True):
            st.session_state.running = False
            for _ in range(10):
                st.session_state.last_output = pipe.step()

    if st.button("🔄 Reset Simulation", use_container_width=True):
        _log_experiment_snapshot("Saved before reset")
        st.session_state.running = False
        new_id = f"dashboard_sil_{len(st.session_state.experiment_history)+1:02d}"
        pipe.reset(seed=2026 + len(st.session_state.experiment_history) * 13, run_id=new_id)
        for _ in range(20):
            st.session_state.last_output = pipe.step()
        st.rerun()

    st.divider()
    st.markdown("#### Operating Mode")
    mode_choice = st.selectbox(
        "Spacecraft Mode",
        options=["auto_cycle", "idle", "normal", "high_comm", "eclipse"],
        index=0,
        label_visibility="collapsed",
    )
    if mode_choice == "auto_cycle":
        pipe.simulator.auto_cycle_modes = True
    else:
        pipe.simulator.auto_cycle_modes = False
        if not pipe.recovery_manager.safe_mode_active:
            pipe.simulator.set_mode(OperatingMode(mode_choice))

    auto_rec = st.toggle("Enable Safety-Constrained Auto-Recovery", value=pipe.enable_auto_recovery)
    pipe.enable_auto_recovery = auto_rec
    sim_delay = st.slider("Live Refresh Interval (s)", 0.2, 2.0, 0.5, 0.1)

    st.divider()
    st.markdown("#### Controlled Fault Injection")
    fault_choice = st.selectbox(
        "Fault Scenario",
        options=ALL_FAULTS,
        format_func=lambda f: FAULT_DISPLAY_NAMES[f],
    )
    default_sub = FAULT_SUBSYSTEM_MAP[fault_choice]
    sub_choice = st.selectbox(
        "Target Subsystem",
        options=ALL_SUBSYSTEMS,
        index=ALL_SUBSYSTEMS.index(default_sub),
        format_func=lambda s: s.value,
    )
    severity = st.slider("Fault Severity", 0.4, 1.5, 1.05, 0.05)
    duration = st.slider("Duration (steps, if non-persistent)", 10, 60, 35, 5)
    persistent = st.checkbox("Persistent until recovered", value=True)
    unrecoverable = st.checkbox("Simulate unrecoverable fault (tests SAFE_MODE)", value=False)

    if st.button("⚡ Inject Fault", use_container_width=True, type="secondary"):
        spec = FaultSpec(
            fault_type=fault_choice,
            start_step=pipe.simulator.state.step,
            duration_steps=duration,
            severity=severity,
            subsystem=sub_choice,
            persistent=persistent,
            unrecoverable=unrecoverable,
        )
        pipe.inject_fault(spec)
        # Advance 1 step immediately so operator sees feedback right away
        st.session_state.last_output = pipe.step()
        st.toast(f"Injected {FAULT_DISPLAY_NAMES[fault_choice]} on {sub_choice.value}")

    st.divider()
    st.markdown("#### Safety Policy Parameters")
    cfg = pipe.policy_config
    st.caption(
        f"• Execution Mode: **`{cfg.execution_mode}`**\n"
        f"• Persistence Gate: `{cfg.persistence_threshold}` steps\n"
        f"• Min Confidence: `{cfg.confidence_threshold:.2f}`\n"
        f"• Max Retries / Sub: `{cfg.max_retries_per_subsystem}`\n"
        f"• Cooldown Window: `{cfg.cooldown_steps}` steps\n"
        f"• Verification Window: `{cfg.verification_window_steps}` steps"
    )
    if st.button("📊 View Performance Reports", use_container_width=True):
        st.info("Open the **Performance Reports & Experiments** tab in the main panel.")

# ---------- HEADER & SIL DISCLAIMER ----------
st.markdown(
    """
    <h2 style="margin-bottom:2px;">🛰️ CubeSat-AI-FDIR Mission Control Console</h2>
    <p style="color:#94A3B8; margin-top:0; font-size:0.9rem;">
        Design and Development of an AI-Enabled Autonomous Fault Detection, Isolation and Recovery Subsystem for CubeSat On-Board Data Handling
    </p>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="sil-banner">
        <strong>LABORATORY SOFTWARE-IN-THE-LOOP (SIL) PROTOTYPE:</strong>
        All telemetry streams shown below are <strong>simulated</strong> in Python for preliminary feasibility evaluation.
        Physical STM32/ESP32 hardware integration has <strong>not</strong> been completed. Recovery actions run strictly in
        <code>SIMULATION_DRY_RUN</code> mode — ML models never directly command hardware.
    </div>
    """,
    unsafe_allow_html=True,
)

last_out = st.session_state.last_output
if last_out is None:
    st.stop()

if last_out.safe_mode_active:
    st.markdown(
        """
        <div class="safe-banner">
            ⚠ SAFE MODE ACTIVE (SIMULATED) — Autonomous safety policy escalated the spacecraft to minimal-power protective state.
            Review the Recovery Log and click "Reset Simulation" to return to nominal operation.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------- TOP KPI STRIP ----------
df_tl = pd.DataFrame(pipe.timeline)
latest_row = last_out.telemetry
anom = last_out.anomaly
iso = last_out.isolation

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    render_kpi_card(
        "Sim Step / Mode",
        f"T+{int(latest_row['step'])}s",
        f"Mode: {str(latest_row['operating_mode']).upper()}",
        accent="#38BDF8",
    )
with k2:
    score_color = (
        "#EF4444"
        if anom.severity_tier.value == "critical"
        else "#EAB308"
        if anom.severity_tier.value == "warning"
        else "#22C55E"
    )
    render_kpi_card(
        "AI Anomaly Score",
        f"{anom.anomaly_score:.3f}",
        f"Threshold: {anom.threshold:.3f} · {'ANOMALY' if anom.is_anomaly else 'NOMINAL'}",
        accent=score_color,
    )
with k3:
    if iso and iso.predicted_fault.value != "nominal":
        fault_lbl = FAULT_DISPLAY_NAMES[iso.predicted_fault]
        sub_lbl = iso.affected_subsystem.value if iso.affected_subsystem else "Unknown"
        iso_accent = "#EF4444"
    else:
        fault_lbl = "None Active"
        sub_lbl = "All Subsystems Nominal"
        iso_accent = "#22C55E"
    render_kpi_card("Isolated Fault", fault_lbl, f"Target: {sub_lbl}", accent=iso_accent)
with k4:
    active_ver = pipe.verifier.active_record
    if active_ver:
        ver_val = "VERIFYING"
        ver_sub = f"{len(active_ver.observed_scores)}/{active_ver.window_steps} steps"
        ver_col = "#EAB308"
    elif pipe.verifier.history:
        lv = pipe.verifier.history[-1]
        ver_val = lv.status.value.replace("VERIFIED_", "")
        ver_sub = f"Last: {lv.action.value} ({lv.recovery_time_steps}s)"
        ver_col = "#22C55E" if ver_val == "SUCCESS" else "#EF4444"
    else:
        ver_val = "STANDBY"
        ver_sub = "No recovery triggered yet"
        ver_col = "#64748B"
    render_kpi_card("Recovery Verification", ver_val, ver_sub, accent=ver_col)
with k5:
    sm_val = "SAFE MODE" if last_out.safe_mode_active else "NOMINAL OPS"
    sm_col = "#EF4444" if last_out.safe_mode_active else "#22C55E"
    render_kpi_card(
        "Spacecraft State",
        sm_val,
        f"Actions: {len(pipe.recovery_manager.decision_log)} · Dry-Run",
        accent=sm_col,
    )

st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

# ---------- SUBSYSTEM HEALTH INDICATORS ----------
sub_cols = st.columns(5)
sub_details = {
    "EPS": f"V: {latest_row['bus_voltage_v']:.2f}V · I: {latest_row['bus_current_a']:.2f}A",
    "Thermal": f"Bat: {latest_row['battery_temp_c']:.1f}°C · OBC: {latest_row['board_temp_c']:.1f}°C",
    "Communication": f"RSSI: {latest_row['comm_rssi_dbm']:.1f} dBm · Loss: {latest_row['packet_loss_pct']:.1f}%",
    "Sensor/Payload": f"Sens: {latest_row['sensor_reading']:.1f} µT · HB: {latest_row['node_heartbeat_ms']:.0f}ms",
    "Processor/OBC": f"CPU: {latest_row['cpu_utilization_pct']:.1f}% · RAM: {latest_row['memory_usage_pct']:.1f}%",
}
for col, sub_enum in zip(sub_cols, ALL_SUBSYSTEMS):
    st_val = last_out.subsystem_health.get(sub_enum.value)
    st_str = st_val.value if st_val else "offline"
    with col:
        render_subsystem_card(sub_enum.value, st_str, sub_details[sub_enum.value])

# ---------- MAIN TABS ----------
tab_live, tab_ai, tab_rec, tab_eval = st.tabs(
    [
        "📡 Live SIL Telemetry",
        "🧠 AI Detection & Isolation",
        "🛡️ Recovery & Verification Log",
        "📊 Performance Reports & Experiments",
    ]
)

with tab_live:
    tail_df = df_tl.tail(120)
    r1c1, r1c2 = st.columns(2)
    with r1c1:
        st.plotly_chart(
            build_subsystem_trend_chart(
                tail_df, ["bus_voltage_v", "bus_current_a"], "EPS — Bus Voltage & Current"
            ),
            use_container_width=True,
        )
    with r1c2:
        st.plotly_chart(
            build_subsystem_trend_chart(
                tail_df, ["battery_temp_c", "board_temp_c"], "Thermal — Battery & OBC PCB Temp"
            ),
            use_container_width=True,
        )

    r2c1, r2c2 = st.columns(2)
    with r2c1:
        st.plotly_chart(
            build_subsystem_trend_chart(
                tail_df, ["comm_rssi_dbm", "packet_loss_pct"], "Communication — RSSI & Packet Loss"
            ),
            use_container_width=True,
        )
    with r2c2:
        st.plotly_chart(
            build_subsystem_trend_chart(
                tail_df, ["cpu_utilization_pct", "memory_usage_pct"], "OBC — CPU & Memory Utilization"
            ),
            use_container_width=True,
        )

    r3c1, r3c2 = st.columns(2)
    with r3c1:
        st.plotly_chart(
            build_subsystem_trend_chart(
                tail_df, ["sensor_reading", "node_heartbeat_ms"], "Payload Sensor & Node Heartbeat"
            ),
            use_container_width=True,
        )
    with r3c2:
        st.plotly_chart(
            build_anomaly_score_chart(tail_df),
            use_container_width=True,
        )

    with st.expander("Inspect Latest Simulated Telemetry Frame (Raw Table)", expanded=False):
        st.dataframe(df_tl.tail(15).iloc[::-1], use_container_width=True)

with tab_ai:
    a1, a2 = st.columns([1.25, 1.0])
    with a1:
        st.plotly_chart(build_anomaly_score_chart(df_tl.tail(120), height=310), use_container_width=True)
        st.markdown("##### Latest Supporting Telemetry Indicators (Nominal Z-Scores)")
        if iso and iso.supporting_indicators:
            st.dataframe(pd.DataFrame(iso.supporting_indicators), use_container_width=True, hide_index=True)
        else:
            z_df = pd.DataFrame(
                [{"channel": k, "z_score": v} for k, v in sorted(anom.z_scores.items(), key=lambda kv: abs(kv[1]), reverse=True)[:5]]
            )
            st.dataframe(z_df, use_container_width=True, hide_index=True)

    with a2:
        if iso:
            st.plotly_chart(
                build_probability_bar_chart(iso.class_probabilities, height=310),
                use_container_width=True,
            )
            st.markdown("##### Hybrid Isolation Decision (ML + Transparent Signature Rules)")
            st.info(
                f"**Predicted Fault:** `{iso.predicted_fault.value}`  \n"
                f"**Affected Subsystem:** `{iso.affected_subsystem.value if iso.affected_subsystem else 'None'}`  \n"
                f"**Combined Confidence:** `{iso.confidence:.3f}` (ML: `{iso.ml_confidence:.3f}`, Rule Match: `{iso.rule_match_score:.3f}`)  \n"
                f"**ML Raw Prediction:** `{iso.ml_predicted_fault.value}`"
            )
            if iso.rule_notes:
                st.markdown("**Rule Evidence:**")
                for note in iso.rule_notes:
                    st.write(f"- {note}")
        else:
            st.success(
                "No anomaly currently active. Fault isolation classifier executes on-demand "
                "whenever the Isolation Forest flags abnormal telemetry or during active verification."
            )

    st.markdown("##### Physical Meaning of Selected Fault Scenario")
    meta = FAULT_CATALOG[fault_choice]
    st.caption(
        f"**{FAULT_DISPLAY_NAMES[fault_choice]}** (`{fault_choice.value}`) — Default Subsystem: "
        f"`{meta.default_subsystem.value}`. {meta.physical_meaning}"
    )

with tab_rec:
    st.markdown("##### Safety Gate Status (Deterministic Policy — Zero Direct ML Actuation)")
    dec = last_out.decision
    st.write(
        f"**Latest Step Decision (`T+{dec.step}s`):** `{dec.action.value}` · "
        f"Approved: `{dec.approved}` · Persistence: `{dec.persistence_count}/{pipe.policy_config.persistence_threshold}` · "
        f"Mode: `{dec.execution_mode}`"
    )
    st.caption(dec.reason)

    rc1, rc2 = st.columns(2)
    with rc1:
        st.markdown("##### Recovery Decision Log")
        if pipe.recovery_manager.decision_log:
            rec_rows = [
                {
                    "Step": d.step,
                    "Action": d.action.value,
                    "Subsystem": d.target_subsystem.value if d.target_subsystem else "GLOBAL",
                    "Fault": d.fault_type.value,
                    "Conf": round(d.confidence, 3),
                    "Reason": d.reason,
                }
                for d in reversed(pipe.recovery_manager.decision_log)
            ]
            st.dataframe(pd.DataFrame(rec_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No recovery actions executed yet. Inject a fault from the sidebar to trigger the FDIR cycle.")

    with rc2:
        st.markdown("##### Recovery Verification History")
        if pipe.verifier.history:
            ver_rows = [
                {
                    "Action Step": v.action_step,
                    "Action": v.action.value,
                    "Subsystem": v.subsystem.value if v.subsystem else "GLOBAL",
                    "Status": v.status.value,
                    "MTTR (s)": v.recovery_time_steps,
                    "Pre Score": v.pre_recovery_score,
                    "Summary": v.summary,
                }
                for v in reversed(pipe.verifier.history)
            ]
            st.dataframe(pd.DataFrame(ver_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No completed verification records yet.")

    st.markdown("##### Complete FDIR Event Audit Timeline")
    if pipe.event_log:
        st.dataframe(pd.DataFrame(list(reversed(pipe.event_log))), use_container_width=True, hide_index=True)
    else:
        st.caption("No fault or recovery events logged in this session yet.")

with tab_eval:
    st.markdown("##### Measured Experimental Results (Generated from Unseen Simulation Runs)")
    det_comp_path = REPORTS_DIR / "detector_comparison.csv"
    eval_path = REPORTS_DIR / "evaluation_results.csv"
    cm_path = REPORTS_DIR / "classifier_confusion_matrix.csv"
    cls_meta_path = MODELS_DIR / "classifier_metadata.json"

    ec1, ec2 = st.columns(2)
    with ec1:
        if det_comp_path.exists():
            comp_df = pd.read_csv(det_comp_path)
            st.plotly_chart(build_detector_comparison_chart(comp_df), use_container_width=True)
            st.dataframe(comp_df, use_container_width=True, hide_index=True)
        else:
            st.warning("Run `python -m src.detection.train_detector` to generate detector benchmarks.")

    with ec2:
        if cm_path.exists():
            cm_df = pd.read_csv(cm_path, index_col=0)
            st.plotly_chart(build_confusion_matrix_heatmap(cm_df), use_container_width=True)
        else:
            st.warning("Run `python -m src.isolation.train_classifier` to generate the confusion matrix.")

    if cls_meta_path.exists():
        meta_json = json.loads(cls_meta_path.read_text(encoding="utf-8"))
        st.markdown("##### Random Forest Isolation Metrics (Unseen Test Set)")
        m = meta_json.get("metrics_test_set", {})
        mc = st.columns(4)
        mc[0].metric("Overall Accuracy", f"{m.get('overall_accuracy', 0)*100:.2f}%")
        mc[1].metric("Macro F1-Score", f"{m.get('macro_f1', 0)*100:.2f}%")
        mc[2].metric("Fault-Only Accuracy", f"{m.get('fault_only_accuracy', 0)*100:.2f}%")
        mc[3].metric("Subsystem Accuracy", f"{m.get('subsystem_isolation_accuracy', 0)*100:.2f}%")

    if eval_path.exists():
        st.markdown("##### Closed-Loop End-to-End Evaluation Runs")
        ev_df = pd.read_csv(eval_path)
        st.dataframe(ev_df, use_container_width=True, hide_index=True)

    st.markdown("##### Current Session Experiment History")
    if st.session_state.experiment_history:
        st.dataframe(pd.DataFrame(st.session_state.experiment_history), use_container_width=True, hide_index=True)
    else:
        st.caption("Click **Reset Simulation** after running a scenario to archive it into session history.")

# ---------- AUTO-ADVANCE LOOP ----------
if st.session_state.running:
    time.sleep(sim_delay)
    st.session_state.last_output = pipe.step()
    st.rerun()
