# Committee Demonstration Guide (5–7 Minutes)

Follow this exact sequence to demonstrate the complete autonomous FDIR cycle to TNSCST evaluators and faculty reviewers.

## Setup (Before Presentation)

```powershell
cd e:\TNSCST\CubeSat-AI-FDIR
venv\Scripts\activate
streamlit run app/dashboard.py
```

Open the displayed local URL (usually `http://localhost:8501`).

## Step-by-Step Live Walkthrough

1. **Disclose Scope Honestly (30 s)**  
   Point to the blue **SIL Prototype Banner**: clearly state that all telemetry is simulated in Python, physical STM32/ESP32 integration is planned for Months 3–5, and recovery runs strictly in `SIMULATION_DRY_RUN` mode.

2. **Show Normal Satellite Operation (45 s)**  
   - All 5 subsystem cards (**EPS**, **Thermal**, **Communication**, **Sensor/Payload**, **Processor/OBC**) are **GREEN (NORMAL)**.
   - Click **⏩ Step +10** or **▶ Start Sim** to show realistic orbital trends and changing operating modes (`normal`, `high_comm`, `eclipse`, `idle`).
   - Show the **AI Anomaly Score** staying below the yellow threshold line.

3. **Inject a Recoverable Fault (45 s)**  
   - In the sidebar under **Controlled Fault Injection**:
     - Select **Communication Interruption**.
     - Severity: `1.05` · Check **Persistent until recovered** · Leave **unrecoverable** unchecked.
     - Click **⚡ Inject Fault**.
   - Advance **Step +1** twice so the evaluator watches the **persistence counter** (`1/3`, `2/3`, `3/3`) prevent single-spike false resets!

4. **Show AI Detection & Subsystem Isolation (60 s)**  
   - Open the **🧠 AI Detection & Isolation** tab.
   - Show the spike in the **Isolation Forest Anomaly Score** above threshold.
   - Show the **Random Forest Probability Bar Chart** highlighting `comm_interruption` and the **Supporting Telemetry Indicators** (`comm_rssi_dbm`, `packet_loss_pct` z-scores) plus deterministic **Rule Evidence**.

5. **Show Safety-Constrained Recovery & Verification (60 s)**  
   - Advance **Step +10**.
   - Open the **🛡️ Recovery & Verification Log** tab.
   - Show that the deterministic policy manager approved **`COMM_REINIT`** (in `SIMULATION_DRY_RUN` mode).
   - Show the **`VERIFIED_SUCCESS`** record with exact recovery time (e.g., `6` steps) and confirm all subsystem cards returned to **GREEN (NORMAL)**!

6. **Demonstrate Failed Recovery → Safe-Mode Escalation (60 s)**  
   - In the sidebar, select **Processor Hang** (or **Excessive Current**).
   - Check **Simulate unrecoverable fault (tests SAFE_MODE)**.
   - Click **⚡ Inject Fault**, then click **⏩ Step +10** two to three times.
   - Point to the red **SAFE MODE ACTIVE (SIMULATED)** banner and the **Recovery Log** showing Attempt 1 (`VERIFIED_FAILED`) → Cooldown → Attempt 2 (`VERIFIED_FAILED`) → Retry limit exhausted → **`SAFE_MODE`** escalation!

7. **Show Measured Evaluation Metrics (45 s)**  
   - Open the **📊 Performance Reports & Experiments** tab.
   - Present the real benchmark comparing **Isolation Forest**, **One-Class SVM**, and **LOF**, the **Random Forest Confusion Matrix**, and the closed-loop 32-scenario evaluation table.
   - Mention the planned **STM32 OBC + ESP32 Emulator** hardware architecture in `hardware/`.
