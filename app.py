"""
app.py
Main Streamlit application — Smart Context-Aware Issue Classification System.
Run with: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from model import IssueClassifier

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SmartIssue AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

.stApp { background: #0f1117; color: #e2e8f0; }

/* Header */
.hero {
    background: linear-gradient(135deg, #1a1f2e 0%, #16213e 50%, #0f3460 100%);
    border: 1px solid #2d3748;
    border-radius: 16px;
    padding: 2rem 2.5rem;
    margin-bottom: 1.5rem;
    position: relative;
    overflow: hidden;
}
.hero::before {
    content: '';
    position: absolute; top: 0; left: 0; right: 0; bottom: 0;
    background: radial-gradient(ellipse at 70% 50%, rgba(99,102,241,0.15) 0%, transparent 60%);
}
.hero h1 { font-size: 2rem; font-weight: 700; color: #fff; margin: 0; }
.hero p  { color: #94a3b8; margin: 0.3rem 0 0; font-size: 0.95rem; }
.badge {
    display: inline-block;
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    color: white; font-size: 0.7rem; font-weight: 600;
    padding: 3px 10px; border-radius: 20px; margin-left: 10px;
    vertical-align: middle; letter-spacing: 0.05em;
}

/* Metric cards */
.metric-card {
    background: #1e2433;
    border: 1px solid #2d3748;
    border-radius: 12px;
    padding: 1.2rem 1.5rem;
    text-align: center;
    transition: transform 0.2s, border-color 0.2s;
}
.metric-card:hover { transform: translateY(-2px); border-color: #6366f1; }
.metric-card .val  { font-size: 2rem; font-weight: 700; color: #6366f1; }
.metric-card .lbl  { font-size: 0.8rem; color: #64748b; margin-top: 4px; }

/* Result cards */
.result-card {
    background: #1e2433;
    border: 1px solid #2d3748;
    border-radius: 14px;
    padding: 1.4rem 1.6rem;
    margin-bottom: 1rem;
    animation: slideIn 0.4s ease;
}
@keyframes slideIn {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0); }
}
.result-card h3 { margin: 0 0 0.5rem; font-size: 0.75rem; text-transform: uppercase;
                  letter-spacing: 0.1em; color: #64748b; }
.result-card .value { font-size: 1.3rem; font-weight: 600; color: #e2e8f0; }

/* Severity badges */
.sev-critical { background:#ff1744; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-high     { background:#ff6d00; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-medium   { background:#ffd600; color:#000; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-low      { background:#00c853; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }

/* Issue type badge */
.type-badge {
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    color: #fff; padding: 4px 14px; border-radius: 20px;
    font-weight: 600; font-size: 0.9rem;
}

/* Solution list */
.solution-item {
    background: #252d3d;
    border-left: 3px solid #6366f1;
    border-radius: 0 8px 8px 0;
    padding: 0.6rem 1rem;
    margin: 0.4rem 0;
    font-size: 0.9rem;
    color: #cbd5e1;
}

/* Critical alert */
.critical-alert {
    background: linear-gradient(135deg, #1a0a0a, #2d0f0f);
    border: 1px solid #ff1744;
    border-radius: 12px;
    padding: 1rem 1.4rem;
    margin-bottom: 0.6rem;
    animation: pulse 2s infinite;
}
@keyframes pulse {
    0%, 100% { border-color: #ff1744; }
    50%       { border-color: #ff6d00; }
}
.critical-alert .ct { font-size: 0.75rem; color: #ff6d00; font-weight: 600; }
.critical-alert .cm { font-size: 0.85rem; color: #fca5a5; margin-top: 2px; }

/* Log table */
.log-row {
    display: flex; align-items: center; gap: 12px;
    padding: 0.6rem 0.8rem;
    border-bottom: 1px solid #1e2433;
    font-size: 0.82rem;
}
.log-row:hover { background: #1e2433; border-radius: 8px; }

/* Section headers */
.section-title {
    font-size: 0.8rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.12em; color: #64748b; margin-bottom: 0.8rem;
}

/* Input panel */
.input-panel {
    background: #1e2433;
    border: 1px solid #2d3748;
    border-radius: 14px;
    padding: 1.5rem;
}

/* Confidence bar */
.conf-bar-wrap { margin: 3px 0; }
.conf-label { font-size: 0.78rem; color: #94a3b8; display: flex; justify-content: space-between; }

/* Streamlit overrides */
div[data-testid="stTextArea"] textarea {
    background: #252d3d !important;
    border: 1px solid #374151 !important;
    border-radius: 10px !important;
    color: #e2e8f0 !important;
    font-size: 0.9rem !important;
}
div[data-testid="stSlider"] { padding: 0.2rem 0; }
.stButton > button {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
    color: white !important; border: none !important;
    border-radius: 10px !important; font-weight: 600 !important;
    font-size: 1rem !important; padding: 0.6rem 2rem !important;
    width: 100% !important; transition: opacity 0.2s !important;
}
.stButton > button:hover { opacity: 0.88 !important; }
label { color: #94a3b8 !important; font-size: 0.85rem !important; }
</style>
""", unsafe_allow_html=True)

# ── Session state init ────────────────────────────────────────────────────────
if "classifier" not in st.session_state:
    with st.spinner("🔧 Loading AI model..."):
        clf = IssueClassifier()
        clf.train()
        st.session_state.classifier = clf

if "history" not in st.session_state:
    st.session_state.history = []   # list of prediction dicts + timestamp

clf = st.session_state.classifier

SEV_COLOR = {"Critical": "#ff1744", "High": "#ff6d00", "Medium": "#ffd600", "Low": "#00c853"}
TYPE_ICON = {"Network": "🌐", "Login": "🔐", "Server": "🖥️", "Performance": "⚡"}

# ── Hero header ───────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
  <h1>🧠 SmartIssue AI <span class="badge">LIVE</span></h1>
  <p>Context-Aware Issue Classification &amp; Prediction System — Powered by ML + NLP</p>
</div>
""", unsafe_allow_html=True)

# ── Top metrics row ───────────────────────────────────────────────────────────
total     = len(st.session_state.history)
criticals = sum(1 for h in st.session_state.history if h["severity"] == "Critical")
highs     = sum(1 for h in st.session_state.history if h["severity"] == "High")
unique_types = len(set(h["issue_type"] for h in st.session_state.history)) if total else 0

m1, m2, m3, m4 = st.columns(4)
for col, val, lbl in [
    (m1, total,        "Total Issues Analyzed"),
    (m2, criticals,    "Critical Issues"),
    (m3, highs,        "High Severity"),
    (m4, unique_types, "Issue Categories"),
]:
    col.markdown(f"""
    <div class="metric-card">
      <div class="val">{val}</div>
      <div class="lbl">{lbl}</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Main layout: Input | Results | Sidebar panels ────────────────────────────
left, right = st.columns([1, 1], gap="large")

# ── LEFT: Input panel ─────────────────────────────────────────────────────────
with left:
    st.markdown('<div class="section-title">📝 Submit New Issue</div>', unsafe_allow_html=True)
    with st.container():
        complaint = st.text_area(
            "Describe the issue",
            placeholder="e.g. Server keeps crashing under heavy load, users cannot access the application...",
            height=110,
        )
        st.markdown("**System Indicators**")
        cpu    = st.slider("CPU Usage (%)",    0, 100, 45, help="Current CPU utilization")
        memory = st.slider("Memory Usage (%)", 0, 100, 50, help="Current RAM utilization")
        errors = st.slider("Error Count",      0,  50,  3, help="Number of errors in last 5 min")

        submitted = st.button("🔍 Analyze Issue", use_container_width=True)

# ── RIGHT: Results panel ──────────────────────────────────────────────────────
with right:
    st.markdown('<div class="section-title">🎯 Prediction Results</div>', unsafe_allow_html=True)

    if submitted:
        if not complaint.strip():
            st.warning("Please enter a complaint description.")
        else:
            with st.spinner("Analyzing..."):
                time.sleep(0.4)   # brief pause for UX effect
                result = clf.predict(complaint, cpu, memory, errors)

            # Detect repeated complaint
            recent_complaints = [h["complaint"].lower() for h in st.session_state.history[-20:]]
            repeat_count = recent_complaints.count(complaint.lower().strip())
            result["complaint"]  = complaint.strip()
            result["cpu"]        = cpu
            result["memory"]     = memory
            result["errors"]     = errors
            result["timestamp"]  = datetime.now().strftime("%H:%M:%S")
            result["repeated"]   = repeat_count >= 1
            st.session_state.history.append(result)

            sev   = result["severity"]
            itype = result["issue_type"]
            icon  = TYPE_ICON.get(itype, "❓")
            sev_class = f"sev-{sev.lower()}"

            # Repeat warning
            if result["repeated"]:
                st.markdown(f"""
                <div style="background:#1a1500;border:1px solid #ffd600;border-radius:10px;
                            padding:0.7rem 1rem;margin-bottom:0.8rem;font-size:0.85rem;color:#fde68a;">
                  ⚠️ <strong>Repeated complaint detected</strong> — this issue has been reported before.
                </div>""", unsafe_allow_html=True)

            # Issue type + severity
            c1, c2 = st.columns(2)
            c1.markdown(f"""
            <div class="result-card">
              <h3>Issue Type</h3>
              <div class="value">{icon} <span class="type-badge">{itype}</span></div>
            </div>""", unsafe_allow_html=True)
            c2.markdown(f"""
            <div class="result-card">
              <h3>Severity Level</h3>
              <div class="value"><span class="{sev_class}">{sev}</span></div>
            </div>""", unsafe_allow_html=True)

            # Root cause
            st.markdown(f"""
            <div class="result-card">
              <h3>🔍 Root Cause</h3>
              <div style="color:#cbd5e1;font-size:0.95rem;">{result['root_cause']}</div>
            </div>""", unsafe_allow_html=True)

            # Solutions
            sol_html = "".join(f'<div class="solution-item">✅ {s}</div>' for s in result["solutions"])
            st.markdown(f"""
            <div class="result-card">
              <h3>💡 Recommended Solutions</h3>
              {sol_html}
            </div>""", unsafe_allow_html=True)

            # Confidence bars using Plotly
            with st.expander("📊 Model Confidence Breakdown"):
                tc = result["type_confidence"]
                sc = result["sev_confidence"]

                fig_t = go.Figure(go.Bar(
                    x=list(tc.values()), y=list(tc.keys()), orientation="h",
                    marker_color=["#6366f1" if k == itype else "#2d3748" for k in tc.keys()],
                    text=[f"{v*100:.0f}%" for v in tc.values()], textposition="outside",
                ))
                fig_t.update_layout(
                    title="Issue Type Confidence", height=180,
                    paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
                    font_color="#94a3b8", margin=dict(l=10, r=40, t=30, b=10),
                    xaxis=dict(range=[0, 1.1], showgrid=False),
                    yaxis=dict(showgrid=False),
                )
                st.plotly_chart(fig_t, use_container_width=True)

                sev_order = ["Low", "Medium", "High", "Critical"]
                sev_colors = {"Low": "#00c853", "Medium": "#ffd600", "High": "#ff6d00", "Critical": "#ff1744"}
                sc_ordered = {k: sc.get(k, 0) for k in sev_order if k in sc}
                fig_s = go.Figure(go.Bar(
                    x=list(sc_ordered.values()), y=list(sc_ordered.keys()), orientation="h",
                    marker_color=[sev_colors.get(k, "#6366f1") for k in sc_ordered.keys()],
                    text=[f"{v*100:.0f}%" for v in sc_ordered.values()], textposition="outside",
                ))
                fig_s.update_layout(
                    title="Severity Confidence", height=180,
                    paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
                    font_color="#94a3b8", margin=dict(l=10, r=40, t=30, b=10),
                    xaxis=dict(range=[0, 1.1], showgrid=False),
                    yaxis=dict(showgrid=False),
                )
                st.plotly_chart(fig_s, use_container_width=True)

    elif not st.session_state.history:
        st.markdown("""
        <div style="background:#1e2433;border:1px dashed #374151;border-radius:14px;
                    padding:3rem;text-align:center;color:#4b5563;">
          <div style="font-size:3rem;">🎯</div>
          <div style="margin-top:0.5rem;font-size:0.95rem;">Submit an issue to see AI predictions</div>
        </div>""", unsafe_allow_html=True)
    else:
        # Show last result again
        last = st.session_state.history[-1]
        sev   = last["severity"]
        itype = last["issue_type"]
        icon  = TYPE_ICON.get(itype, "❓")
        sev_class = f"sev-{sev.lower()}"
        c1, c2 = st.columns(2)
        c1.markdown(f"""
        <div class="result-card">
          <h3>Issue Type</h3>
          <div class="value">{icon} <span class="type-badge">{itype}</span></div>
        </div>""", unsafe_allow_html=True)
        c2.markdown(f"""
        <div class="result-card">
          <h3>Severity Level</h3>
          <div class="value"><span class="{sev_class}">{sev}</span></div>
        </div>""", unsafe_allow_html=True)
        st.markdown(f"""
        <div class="result-card">
          <h3>🔍 Root Cause</h3>
          <div style="color:#cbd5e1;font-size:0.95rem;">{last['root_cause']}</div>
        </div>""", unsafe_allow_html=True)
        sol_html = "".join(f'<div class="solution-item">✅ {s}</div>' for s in last["solutions"])
        st.markdown(f'<div class="result-card"><h3>💡 Recommended Solutions</h3>{sol_html}</div>',
                    unsafe_allow_html=True)

st.markdown("---")

# ── Dashboard row ─────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📊 Live Dashboard</div>', unsafe_allow_html=True)

if st.session_state.history:
    df_hist = pd.DataFrame(st.session_state.history)

    d1, d2, d3 = st.columns([1, 1, 1], gap="large")

    # Issue type distribution
    with d1:
        type_counts = df_hist["issue_type"].value_counts().reset_index()
        type_counts.columns = ["Issue Type", "Count"]
        fig_pie = px.pie(
            type_counts, names="Issue Type", values="Count",
            color_discrete_sequence=["#6366f1", "#8b5cf6", "#06b6d4", "#10b981"],
            hole=0.5,
        )
        fig_pie.update_layout(
            title="Issue Distribution",
            paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
            font_color="#94a3b8", height=280,
            margin=dict(l=10, r=10, t=40, b=10),
            legend=dict(font_size=11),
        )
        fig_pie.update_traces(textfont_color="white")
        st.plotly_chart(fig_pie, use_container_width=True)

    # Severity breakdown
    with d2:
        sev_order  = ["Low", "Medium", "High", "Critical"]
        sev_colors = ["#00c853", "#ffd600", "#ff6d00", "#ff1744"]
        sev_counts = df_hist["severity"].value_counts().reindex(sev_order, fill_value=0).reset_index()
        sev_counts.columns = ["Severity", "Count"]
        fig_bar = px.bar(
            sev_counts, x="Severity", y="Count",
            color="Severity",
            color_discrete_map=dict(zip(sev_order, sev_colors)),
        )
        fig_bar.update_layout(
            title="Severity Breakdown",
            paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
            font_color="#94a3b8", height=280,
            margin=dict(l=10, r=10, t=40, b=10),
            showlegend=False,
            xaxis=dict(showgrid=False),
            yaxis=dict(showgrid=True, gridcolor="#2d3748"),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    # Top 3 critical issues
    with d3:
        st.markdown('<div style="font-size:0.8rem;font-weight:600;color:#64748b;'
                    'text-transform:uppercase;letter-spacing:0.1em;margin-bottom:0.6rem;">'
                    '🚨 Top Critical Issues</div>', unsafe_allow_html=True)
        crits = [h for h in st.session_state.history if h["severity"] == "Critical"][-3:]
        if crits:
            for c in reversed(crits):
                st.markdown(f"""
                <div class="critical-alert">
                  <div class="ct">🔴 {c['issue_type']} — {c['timestamp']}</div>
                  <div class="cm">{c['complaint'][:70]}{'...' if len(c['complaint'])>70 else ''}</div>
                </div>""", unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="background:#1e2433;border:1px dashed #374151;border-radius:10px;
                        padding:2rem;text-align:center;color:#4b5563;font-size:0.85rem;">
              No critical issues yet
            </div>""", unsafe_allow_html=True)

    # Recent issues log
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">📋 Recent Issues Log</div>', unsafe_allow_html=True)

    log_df = df_hist[["timestamp", "issue_type", "severity", "complaint", "cpu", "memory", "errors"]].tail(10).iloc[::-1]
    log_df.columns = ["Time", "Type", "Severity", "Complaint", "CPU%", "Mem%", "Errors"]

    def color_severity(val):
        colors = {"Critical": "color:#ff1744;font-weight:700",
                  "High":     "color:#ff6d00;font-weight:600",
                  "Medium":   "color:#ffd600;font-weight:600",
                  "Low":      "color:#00c853"}
        return colors.get(val, "")

    # Render as styled HTML table
    rows_html = ""
    for _, row in log_df.iterrows():
        sev_style = color_severity(row["Severity"])
        icon = TYPE_ICON.get(row["Type"], "❓")
        rows_html += f"""
        <tr style="border-bottom:1px solid #1e2433;">
          <td style="padding:8px 12px;color:#64748b;font-size:0.8rem;">{row['Time']}</td>
          <td style="padding:8px 12px;">{icon} {row['Type']}</td>
          <td style="padding:8px 12px;{sev_style}">{row['Severity']}</td>
          <td style="padding:8px 12px;color:#94a3b8;max-width:300px;overflow:hidden;
                     text-overflow:ellipsis;white-space:nowrap;">{row['Complaint'][:60]}</td>
          <td style="padding:8px 12px;color:#6366f1;">{row['CPU%']}%</td>
          <td style="padding:8px 12px;color:#8b5cf6;">{row['Mem%']}%</td>
          <td style="padding:8px 12px;color:#06b6d4;">{row['Errors']}</td>
        </tr>"""

    st.markdown(f"""
    <div style="background:#1e2433;border:1px solid #2d3748;border-radius:12px;overflow:hidden;">
      <table style="width:100%;border-collapse:collapse;font-size:0.85rem;color:#e2e8f0;">
        <thead>
          <tr style="background:#252d3d;color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.08em;">
            <th style="padding:10px 12px;text-align:left;">Time</th>
            <th style="padding:10px 12px;text-align:left;">Type</th>
            <th style="padding:10px 12px;text-align:left;">Severity</th>
            <th style="padding:10px 12px;text-align:left;">Complaint</th>
            <th style="padding:10px 12px;text-align:left;">CPU</th>
            <th style="padding:10px 12px;text-align:left;">Memory</th>
            <th style="padding:10px 12px;text-align:left;">Errors</th>
          </tr>
        </thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>""", unsafe_allow_html=True)

else:
    st.markdown("""
    <div style="background:#1e2433;border:1px dashed #374151;border-radius:14px;
                padding:3rem;text-align:center;color:#4b5563;">
      <div style="font-size:2.5rem;">📊</div>
      <div style="margin-top:0.5rem;">Dashboard will populate as you analyze issues</div>
    </div>""", unsafe_allow_html=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="text-align:center;color:#374151;font-size:0.75rem;margin-top:2rem;padding:1rem;">
  SmartIssue AI &nbsp;·&nbsp; Built with Streamlit + scikit-learn + Plotly
</div>""", unsafe_allow_html=True)
