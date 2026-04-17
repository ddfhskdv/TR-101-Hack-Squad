"""
app.py
Main entry point — handles routing between Login, Register, and User Dashboard.
Run with: streamlit run app.py
"""

import streamlit as st
import plotly.express as px
import time
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from auth import init_session, is_session_valid, session_remaining, logout, register_user, login_user
from model import IssueClassifier
from email_utils import send_issue_alert, should_send_email
import agent

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SmartIssue AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Shared CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: #0f1117; color: #e2e8f0; }

.auth-card {
    background: #1e2433; border: 1px solid #2d3748; border-radius: 16px;
    padding: 2.5rem; max-width: 440px; margin: 4rem auto;
}
.auth-card h2 { color: #fff; margin: 0 0 0.3rem; font-size: 1.6rem; }
.auth-card p  { color: #64748b; margin: 0 0 1.8rem; font-size: 0.9rem; }

.hero {
    background: linear-gradient(135deg, #1a1f2e 0%, #16213e 50%, #0f3460 100%);
    border: 1px solid #2d3748; border-radius: 16px;
    padding: 1.8rem 2.5rem; margin-bottom: 1.5rem;
}
.hero h1 { font-size: 1.8rem; font-weight: 700; color: #fff; margin: 0; }
.hero p  { color: #94a3b8; margin: 0.3rem 0 0; font-size: 0.9rem; }
.badge {
    display: inline-block;
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    color: white; font-size: 0.7rem; font-weight: 600;
    padding: 3px 10px; border-radius: 20px; margin-left: 10px;
    vertical-align: middle;
}

.metric-card {
    background: #1e2433; border: 1px solid #2d3748; border-radius: 12px;
    padding: 1.2rem 1.5rem; text-align: center;
}
.metric-card .val { font-size: 2rem; font-weight: 700; color: #6366f1; }
.metric-card .lbl { font-size: 0.8rem; color: #64748b; margin-top: 4px; }

.result-card {
    background: #1e2433; border: 1px solid #2d3748; border-radius: 14px;
    padding: 1.4rem 1.6rem; margin-bottom: 1rem;
    animation: slideIn 0.4s ease;
}
@keyframes slideIn {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0); }
}
.result-card h3 { margin: 0 0 0.5rem; font-size: 0.75rem; text-transform: uppercase;
                  letter-spacing: 0.1em; color: #64748b; }
.result-card .value { font-size: 1.3rem; font-weight: 600; color: #e2e8f0; }

.sev-critical { background:#ff1744; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-high     { background:#ff6d00; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-medium   { background:#ffd600; color:#000; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.sev-low      { background:#00c853; color:#fff; padding:4px 14px; border-radius:20px; font-weight:700; font-size:0.9rem; }
.type-badge {
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    color: #fff; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.9rem;
}
.solution-item {
    background: #252d3d; border-left: 3px solid #6366f1;
    border-radius: 0 8px 8px 0; padding: 0.6rem 1rem;
    margin: 0.4rem 0; font-size: 0.9rem; color: #cbd5e1;
}
.critical-alert {
    background: linear-gradient(135deg, #1a0a0a, #2d0f0f);
    border: 1px solid #ff1744; border-radius: 12px;
    padding: 1rem 1.4rem; margin-bottom: 0.6rem;
    animation: pulse 2s infinite;
}
@keyframes pulse {
    0%, 100% { border-color: #ff1744; }
    50%       { border-color: #ff6d00; }
}
.section-title {
    font-size: 0.8rem; font-weight: 600; text-transform: uppercase;
    letter-spacing: 0.12em; color: #64748b; margin-bottom: 0.8rem;
}
.stButton > button {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
    color: white !important; border: none !important;
    border-radius: 10px !important; font-weight: 600 !important;
    font-size: 1rem !important; padding: 0.6rem 2rem !important;
    width: 100% !important; transition: opacity 0.2s !important;
}
.stButton > button:hover { opacity: 0.88 !important; }
div[data-testid="stTextArea"] textarea {
    background: #252d3d !important; border: 1px solid #374151 !important;
    border-radius: 10px !important; color: #e2e8f0 !important; font-size: 0.9rem !important;
}
label { color: #94a3b8 !important; font-size: 0.85rem !important; }
</style>
""", unsafe_allow_html=True)

SEV_COLOR  = {"Critical": "#ff1744", "High": "#ff6d00", "Medium": "#ffd600", "Low": "#00c853"}
TYPE_ICON  = {"Network": "🌐", "Login": "🔐", "Server": "🖥️", "Performance": "⚡", "Hardware": "🔧"}


# ── Session timeout guard ─────────────────────────────────────────────────────
def _check_session():
    if st.session_state.get("logged_in") and not is_session_valid(st):
        logout(st)
        st.warning("⏰ Your session has expired. Please log in again.")
        st.rerun()


# ── Auth pages ────────────────────────────────────────────────────────────────
def _auth_page():
    if "auth_page" not in st.session_state:
        st.session_state["auth_page"] = "login"

    # Toggle links rendered as buttons via columns trick
    col_l, col_r = st.columns([1, 1])
    with col_l:
        if st.button("🔑 Login", use_container_width=True):
            st.session_state["auth_page"] = "login"
    with col_r:
        if st.button("📝 Register", use_container_width=True):
            st.session_state["auth_page"] = "register"

    if st.session_state["auth_page"] == "login":
        _login_form()
    else:
        _register_form()


def _login_form():
    st.markdown("""
    <div class="auth-card">
      <h2>🧠 SmartIssue AI</h2>
      <p>Sign in to your account to submit and track issues.</p>
    </div>
    """, unsafe_allow_html=True)

    _, center, _ = st.columns([1, 2, 1])
    with center:
        with st.form("login_form"):
            email    = st.text_input("Email address", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            submit   = st.form_submit_button("Sign In", use_container_width=True)

        if submit:
            ok, msg, user = login_user(email, password)
            if ok:
                init_session(st, user)
                st.success(msg)
                time.sleep(0.5)
                st.rerun()
            else:
                st.error(msg)


def _register_form():
    st.markdown("""
    <div class="auth-card">
      <h2>Create Account</h2>
      <p>Register to start submitting IT support issues.</p>
    </div>
    """, unsafe_allow_html=True)

    _, center, _ = st.columns([1, 2, 1])
    with center:
        with st.form("register_form"):
            name     = st.text_input("Full name", placeholder="Jane Smith")
            email    = st.text_input("Email address", placeholder="you@example.com")
            password = st.text_input("Password", type="password",
                                     help="Min 6 chars, 1 uppercase, 1 digit")
            submit   = st.form_submit_button("Create Account", use_container_width=True)

        if submit:
            ok, msg = register_user(email, password, name)
            if ok:
                st.success(msg)
                st.session_state["auth_page"] = "login"
                st.rerun()
            else:
                st.error(msg)


# ── User Dashboard ────────────────────────────────────────────────────────────
def _user_dashboard():
    user = st.session_state["user"]
    remaining = session_remaining(st)
    mins, secs = divmod(remaining, 60)

    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown(f"""
        <div style="background:#1e2433;border:1px solid #2d3748;border-radius:12px;
                    padding:16px;margin-bottom:16px;">
          <div style="font-size:0.75rem;color:#64748b;text-transform:uppercase;
                      letter-spacing:0.1em;">Logged in as</div>
          <div style="color:#e2e8f0;font-weight:600;margin-top:4px;">👤 {user['name']}</div>
          <div style="color:#6366f1;font-size:0.8rem;">{user['email']}</div>
          <div style="margin-top:8px;font-size:0.75rem;color:#64748b;">
            ⏱ Session expires in <b style="color:#10b981;">{mins}m {secs:02d}s</b>
          </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("🚪 Logout", use_container_width=True):
            logout(st)
            st.rerun()

    # ── Hero ──────────────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="hero">
      <h1>🧠 SmartIssue AI <span class="badge">LIVE</span></h1>
      <p>Context-Aware Issue Classification &amp; Prediction — Powered by ML + NLP</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Load classifier ───────────────────────────────────────────────────────
    if "classifier" not in st.session_state:
        with st.spinner("🔧 Loading AI model..."):
            clf = IssueClassifier()
            clf.train()
            st.session_state.classifier = clf
    clf = st.session_state.classifier

    if "history" not in st.session_state:
        st.session_state.history = []
    if "all_issues" not in st.session_state:
        st.session_state.all_issues = []

    history = st.session_state.history

    # ── Metrics ───────────────────────────────────────────────────────────────
    total     = len(history)
    criticals = sum(1 for h in history if h["severity"] == "Critical")
    highs     = sum(1 for h in history if h["severity"] == "High")
    unique_t  = len(set(h["issue_type"] for h in history)) if total else 0

    m1, m2, m3, m4 = st.columns(4)
    for col, val, lbl in [
        (m1, total,    "My Issues"),
        (m2, criticals,"Critical"),
        (m3, highs,    "High Severity"),
        (m4, unique_t, "Categories"),
    ]:
        col.markdown(f"""
        <div class="metric-card">
          <div class="val">{val}</div>
          <div class="lbl">{lbl}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Input | Results ───────────────────────────────────────────────────────
    left, right = st.columns([1, 1], gap="large")

    with left:
        st.markdown('<div class="section-title">📝 Submit New Issue</div>', unsafe_allow_html=True)
        complaint = st.text_area(
            "Describe the issue",
            placeholder="e.g. Server keeps crashing under heavy load...",
            height=110,
        )
        st.markdown("**System Indicators**")
        cpu    = st.slider("CPU Usage (%)",    0, 100, 45)
        memory = st.slider("Memory Usage (%)", 0, 100, 50)
        errors = st.slider("Error Count",      0,  50,  3)
        submitted = st.button("🔍 Analyze Issue", use_container_width=True)

    with right:
        st.markdown('<div class="section-title">🎯 Prediction Results</div>', unsafe_allow_html=True)

        if submitted:
            if not complaint.strip():
                st.warning("Please enter a complaint description.")
            else:
                with st.spinner("🤖 Agent analyzing..."):
                    time.sleep(0.4)
                    ml_result = clf.predict(complaint, cpu, memory, errors)
                    result    = agent.run(complaint, cpu, memory, errors,
                                         user["email"], ml_result)

                sev     = result["severity"]
                itype   = result["issue_type"]
                icon    = TYPE_ICON.get(itype, "❓")
                sev_cls = f"sev-{sev.lower()}"

                if result["is_recurring"]:
                    st.warning(f"⚠️ Recurring issue — submitted {result['recur_count']}x in 24h. Severity escalated.")
                if result["escalated"]:
                    st.error(f"🔺 Severity escalated to {sev} due to recurrence.")

                # Result cards
                st.markdown(f"""
                <div class="result-card">
                  <h3>Issue Type</h3>
                  <div class="value">{icon} <span class="type-badge">{itype}</span></div>
                </div>
                <div class="result-card">
                  <h3>Severity</h3>
                  <div class="value"><span class="{sev_cls}">{sev}</span>
                    &nbsp; P{result['priority']} &nbsp;·&nbsp; ETA: {result['eta']}</div>
                </div>
                <div class="result-card">
                  <h3>Root Cause</h3>
                  <div class="value" style="font-size:1rem;">{result['root_cause']}</div>
                </div>
                """, unsafe_allow_html=True)

                st.markdown('<div class="section-title" style="margin-top:1rem;">💡 Recommended Actions</div>', unsafe_allow_html=True)
                for s in result["solutions"]:
                    st.markdown(f'<div class="solution-item">✓ {s}</div>', unsafe_allow_html=True)

                # Agent explanation
                st.markdown(f"""
                <div style="background:#16213e;border:1px solid #6366f1;border-radius:12px;
                            padding:1rem 1.2rem;margin-top:1rem;">
                  <div style="font-size:0.75rem;color:#8b5cf6;font-weight:600;
                              text-transform:uppercase;letter-spacing:0.1em;margin-bottom:6px;">
                    🤖 Agent Reasoning
                  </div>
                  <div style="color:#c4b5fd;font-size:0.88rem;line-height:1.6;">
                    {result['explanation']}
                  </div>
                  <div style="margin-top:8px;font-size:0.78rem;color:#64748b;">
                    Action: <span style="color:#10b981;">{result['action']}</span>
                  </div>
                </div>
                """, unsafe_allow_html=True)

                # Confidence charts
                st.markdown('<div class="section-title" style="margin-top:1rem;">📊 Confidence</div>', unsafe_allow_html=True)
                c1, c2 = st.columns(2)
                with c1:
                    fig = px.bar(
                        x=list(result["type_confidence"].values()),
                        y=list(result["type_confidence"].keys()),
                        orientation="h", title="Issue Type",
                        color_discrete_sequence=["#6366f1"],
                    )
                    fig.update_layout(paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
                                      font_color="#94a3b8", height=180,
                                      margin=dict(l=0, r=0, t=30, b=0),
                                      xaxis=dict(range=[0, 1], showgrid=False),
                                      yaxis=dict(showgrid=False))
                    st.plotly_chart(fig, use_container_width=True)
                with c2:
                    fig2 = px.bar(
                        x=list(result["sev_confidence"].values()),
                        y=list(result["sev_confidence"].keys()),
                        orientation="h", title="Severity",
                        color_discrete_sequence=["#8b5cf6"],
                    )
                    fig2.update_layout(paper_bgcolor="#1e2433", plot_bgcolor="#1e2433",
                                       font_color="#94a3b8", height=180,
                                       margin=dict(l=0, r=0, t=30, b=0),
                                       xaxis=dict(range=[0, 1], showgrid=False),
                                       yaxis=dict(showgrid=False))
                    st.plotly_chart(fig2, use_container_width=True)

                # Save to history + all_issues
                record = {
                    "timestamp":   datetime.now().strftime("%H:%M:%S"),
                    "complaint":   complaint,
                    "issue_type":  itype,
                    "severity":    sev,
                    "priority":    result["priority"],
                    "eta":         result["eta"],
                    "cpu":         cpu,
                    "memory":      memory,
                    "errors":      errors,
                    "user_email":  user["email"],
                    "explanation": result["explanation"],
                    "alert_id":    result["alert_id"],
                }
                st.session_state.history.append(record)
                st.session_state.all_issues.append(record)

                # Auto-resolution result panel
                auto_resolved = result["auto_resolved"]
                res_color = "#10b981" if auto_resolved else "#ff6d00"
                res_icon  = "✅" if auto_resolved else "❌"
                res_label = "Auto-Resolved Successfully" if auto_resolved else "Auto-Resolution Failed"
                retry_txt = f" (retried {result['retry_count']}x)" if result["retry_count"] else ""
                st.markdown(f"""
                <div style="background:#0f1117;border:1px solid {res_color};border-radius:12px;
                            padding:1rem 1.2rem;margin-top:1rem;">
                  <div style="font-size:0.75rem;color:{res_color};font-weight:600;
                              text-transform:uppercase;letter-spacing:0.1em;margin-bottom:6px;">
                    🤖 Auto-Resolution {res_icon}
                  </div>
                  <div style="color:#e2e8f0;font-size:0.9rem;font-weight:600;">
                    {res_label}{retry_txt}
                  </div>
                  <div style="color:#94a3b8;font-size:0.82rem;margin-top:4px;">
                    {result['auto_action']}
                  </div>
                  {"<div style='margin-top:6px;color:#ff6d00;font-size:0.8rem;'>⏰ Hourly reminder emails will be sent to admin until resolved.</div>" if not auto_resolved else ""}
                </div>
                """, unsafe_allow_html=True)

                # Email alert (Critical / High only, deduplicated)
                if should_send_email(sev):
                    ok, email_msg = send_issue_alert(
                        user["email"], complaint, itype, sev,
                        result["eta"], result["priority"],
                        result["explanation"],
                        result["auto_action"],
                        result["auto_resolved"],
                    )
                    if ok:
                        agent.mark_email_sent(result["alert_id"])
                        st.info(f"📧 {email_msg}")

    # ── Recent issues log ─────────────────────────────────────────────────────
    if history:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="section-title">📋 My Recent Issues</div>', unsafe_allow_html=True)
        rows_html = ""
        for h in reversed(history[-15:]):
            sev_colors = {"Critical": "#ff1744", "High": "#ff6d00",
                          "Medium": "#ffd600", "Low": "#00c853"}
            sc = sev_colors.get(h["severity"], "#6366f1")
            ic = TYPE_ICON.get(h["issue_type"], "❓")
            rows_html += f"""
            <tr style="border-bottom:1px solid #1e2433;">
              <td style="padding:8px 10px;color:#64748b;font-size:0.78rem;">{h['timestamp']}</td>
              <td style="padding:8px 10px;">{ic} {h['issue_type']}</td>
              <td style="padding:8px 10px;color:{sc};font-weight:600;">{h['severity']}</td>
              <td style="padding:8px 10px;color:#94a3b8;max-width:300px;overflow:hidden;
                         text-overflow:ellipsis;white-space:nowrap;">{h['complaint'][:60]}</td>
              <td style="padding:8px 10px;color:#10b981;">{h['eta']}</td>
            </tr>"""

        st.markdown(f"""
        <div style="background:#1e2433;border:1px solid #2d3748;border-radius:12px;overflow:auto;">
          <table style="width:100%;border-collapse:collapse;font-size:0.83rem;color:#e2e8f0;">
            <thead>
              <tr style="background:#252d3d;color:#64748b;font-size:0.72rem;
                         text-transform:uppercase;letter-spacing:0.08em;">
                <th style="padding:10px;text-align:left;">Time</th>
                <th style="padding:10px;text-align:left;">Type</th>
                <th style="padding:10px;text-align:left;">Severity</th>
                <th style="padding:10px;text-align:left;">Complaint</th>
                <th style="padding:10px;text-align:left;">ETA</th>
              </tr>
            </thead>
            <tbody>{rows_html}</tbody>
          </table>
        </div>
        """, unsafe_allow_html=True)


# ── Router ────────────────────────────────────────────────────────────────────
def main():
    _check_session()

    if not st.session_state.get("logged_in"):
        _auth_page()
        return

    role = st.session_state.get("role")
    if role == "admin":
        import admin
        admin.render()
    else:
        _user_dashboard()


if __name__ == "__main__":
    main()
else:
    main()
