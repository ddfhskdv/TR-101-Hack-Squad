"""
admin.py
Admin dashboard — reads from agent memory (alerts.json).
Shows countdown timers, overdue status, email badge, agent reasoning.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from auth import logout, is_session_valid, session_remaining
import agent
from email_utils import send_reminder_email

SEV_COLOR  = {"Critical": "#ff1744", "High": "#ff6d00", "Medium": "#ffd600", "Low": "#00c853"}
TYPE_ICON  = {"Network": "🌐", "Login": "🔐", "Server": "🖥️", "Performance": "⚡", "Hardware": "🔧"}
SEV_ORDER  = ["Low", "Medium", "High", "Critical"]
SEV_COLORS = ["#00c853", "#ffd600", "#ff6d00", "#ff1744"]


def _fmt_countdown(secs: int) -> str:
    if secs <= 0:
        return "OVERDUE"
    m, s = divmod(secs, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m"
    return f"{m:02d}m {s:02d}s"


def render():
    # ── Session guard ─────────────────────────────────────────────────────────
    if not st.session_state.get("logged_in") or st.session_state.get("role") != "admin":
        st.error("🚫 Access denied. Admin only.")
        st.stop()

    if not is_session_valid(st):
        logout(st)
        st.warning("⏰ Session expired. Please log in again.")
        st.rerun()

    user       = st.session_state["user"]
    remaining  = session_remaining(st)
    mins, secs = divmod(remaining, 60)

    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown(f"""
        <div style="background:#1e2433;border:1px solid #2d3748;border-radius:12px;
                    padding:16px;margin-bottom:16px;">
          <div style="font-size:0.75rem;color:#64748b;text-transform:uppercase;
                      letter-spacing:0.1em;">Logged in as</div>
          <div style="color:#e2e8f0;font-weight:600;margin-top:4px;">🛡️ {user['name']}</div>
          <div style="color:#6366f1;font-size:0.8rem;">{user['email']}</div>
          <div style="margin-top:6px;">
            <span style="background:#6366f1;color:#fff;font-size:0.7rem;
                         padding:2px 10px;border-radius:20px;">ADMIN</span>
          </div>
          <div style="margin-top:8px;font-size:0.75rem;color:#64748b;">
            ⏱ Session: <b style="color:#10b981;">{mins}m {secs:02d}s</b>
          </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("### 🔍 Filters")
        sev_filter    = st.multiselect("Severity",    SEV_ORDER,             default=SEV_ORDER)
        type_filter   = st.multiselect("Issue Type",  list(TYPE_ICON.keys()), default=list(TYPE_ICON.keys()))
        status_filter = st.multiselect("Status",      ["Active","Overdue","Resolved"],
                                       default=["Active","Overdue","Resolved"])
        user_filter   = st.text_input("Filter by user email", placeholder="user@example.com")

        st.markdown("---")
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()
        if st.button("🚪 Logout", use_container_width=True):
            logout(st)
            st.rerun()

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown("""
    <div style="background:linear-gradient(135deg,#1a1f2e,#16213e,#0f3460);
                border:1px solid #2d3748;border-radius:16px;padding:1.8rem 2.5rem;margin-bottom:1.5rem;">
      <h1 style="margin:0;color:#fff;font-size:1.8rem;">🛡️ Admin Dashboard <span style="font-size:0.9rem;
          background:linear-gradient(90deg,#6366f1,#8b5cf6);padding:3px 12px;border-radius:20px;
          vertical-align:middle;">AI AGENT</span></h1>
      <p style="margin:4px 0 0;color:#94a3b8;font-size:0.9rem;">
        Real-time alerts from agent memory · Countdown timers · Agent reasoning
      </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Process hourly reminders ──────────────────────────────────────────────
    for pa in agent.process_reminders():
        ok, _ = send_reminder_email(pa)
        if ok:
            agent.record_reminder_sent(pa["alert_id"])

    # ── Load alerts from agent memory ─────────────────────────────────────────
    all_alerts = agent.get_all_alerts()

    # Compute live status for each alert
    for a in all_alerts:
        a["_status"]    = agent.compute_status(a)
        a["_remaining"] = agent.seconds_remaining(a)

    # Apply filters
    filtered = [
        a for a in all_alerts
        if a["severity"]  in sev_filter
        and a["issue_type"] in type_filter
        and a["_status"]    in status_filter
        and (not user_filter.strip() or user_filter.strip().lower() in a["user_email"].lower())
    ]

    if not all_alerts:
        st.markdown("""
        <div style="background:#1e2433;border:1px dashed #374151;border-radius:14px;
                    padding:3rem;text-align:center;color:#4b5563;">
          <div style="font-size:2.5rem;">📭</div>
          <div style="margin-top:0.5rem;">No alerts yet. Waiting for users to submit issues...</div>
        </div>
        """, unsafe_allow_html=True)
        return

    # ── Metrics ───────────────────────────────────────────────────────────────
    total    = len(filtered)
    crits    = sum(1 for a in filtered if a["severity"] == "Critical")
    overdue  = sum(1 for a in filtered if a["_status"] == "Overdue")
    resolved = sum(1 for a in filtered if a["_status"] == "Resolved")

    m1, m2, m3, m4 = st.columns(4)
    for col, val, lbl, color in [
        (m1, total,    "Total Alerts",   "#6366f1"),
        (m2, crits,    "Critical",       "#ff1744"),
        (m3, overdue,  "Overdue",        "#ff6d00"),
        (m4, resolved, "Resolved",       "#10b981"),
    ]:
        col.markdown(f"""
        <div style="background:#1e2433;border:1px solid #2d3748;border-radius:12px;
                    padding:1.2rem 1.5rem;text-align:center;">
          <div style="font-size:2rem;font-weight:700;color:{color};">{val}</div>
          <div style="font-size:0.8rem;color:#64748b;margin-top:4px;">{lbl}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Charts ────────────────────────────────────────────────────────────────
    if filtered:
        df = pd.DataFrame(filtered)
        c1, c2, c3 = st.columns(3)

        with c1:
            tc = df["issue_type"].value_counts().reset_index()
            tc.columns = ["Issue Type", "Count"]
            fig = px.pie(tc, names="Issue Type", values="Count",
                         color_discrete_sequence=["#6366f1","#8b5cf6","#06b6d4","#10b981","#f59e0b"],
                         hole=0.5)
            fig.update_layout(title="Issue Distribution", paper_bgcolor="#1e2433",
                              plot_bgcolor="#1e2433", font_color="#94a3b8", height=240,
                              margin=dict(l=10,r=10,t=40,b=10), legend=dict(font_size=10))
            fig.update_traces(textfont_color="white")
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            sc = df["severity"].value_counts().reindex(SEV_ORDER, fill_value=0).reset_index()
            sc.columns = ["Severity", "Count"]
            fig2 = px.bar(sc, x="Severity", y="Count", color="Severity",
                          color_discrete_map=dict(zip(SEV_ORDER, SEV_COLORS)))
            fig2.update_layout(title="Severity Breakdown", paper_bgcolor="#1e2433",
                               plot_bgcolor="#1e2433", font_color="#94a3b8", height=240,
                               margin=dict(l=10,r=10,t=40,b=10), showlegend=False,
                               xaxis=dict(showgrid=False),
                               yaxis=dict(showgrid=True, gridcolor="#2d3748"))
            st.plotly_chart(fig2, use_container_width=True)

        with c3:
            st_counts = df["_status"].value_counts().reset_index()
            st_counts.columns = ["Status", "Count"]
            fig3 = px.pie(st_counts, names="Status", values="Count",
                          color_discrete_map={"Active":"#6366f1","Overdue":"#ff6d00","Resolved":"#10b981"},
                          hole=0.5)
            fig3.update_layout(title="Alert Status", paper_bgcolor="#1e2433",
                               plot_bgcolor="#1e2433", font_color="#94a3b8", height=240,
                               margin=dict(l=10,r=10,t=40,b=10), legend=dict(font_size=10))
            fig3.update_traces(textfont_color="white")
            st.plotly_chart(fig3, use_container_width=True)

    # ── Alert cards ───────────────────────────────────────────────────────────
    st.markdown("""
    <div style="font-size:0.8rem;font-weight:600;color:#64748b;text-transform:uppercase;
                letter-spacing:0.1em;margin:1rem 0 0.8rem;">📋 Live Alert Feed</div>
    """, unsafe_allow_html=True)

    # Sort: Overdue first, then Critical, then by created_at desc
    sev_rank    = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    status_rank = {"Overdue": 0, "Active": 1, "Resolved": 2}
    sorted_alerts = sorted(
        filtered,
        key=lambda a: (status_rank.get(a["_status"], 9), sev_rank.get(a["severity"], 9)),
    )

    for a in sorted_alerts:
        status    = a["_status"]
        sev       = a["severity"]
        itype     = a["issue_type"]
        icon      = TYPE_ICON.get(itype, "❓")
        sc        = SEV_COLOR.get(sev, "#6366f1")
        remaining = a["_remaining"]
        countdown = _fmt_countdown(remaining)
        aid       = a["alert_id"]

        # Card border color
        if status == "Overdue":
            border = "#ff6d00"
            bg     = "linear-gradient(135deg,#1a0f00,#2d1a00)"
        elif status == "Resolved":
            border = "#10b981"
            bg     = "linear-gradient(135deg,#0a1a0f,#0f2a1a)"
        elif sev == "Critical":
            border = "#ff1744"
            bg     = "linear-gradient(135deg,#1a0a0a,#2d0f0f)"
        else:
            border = "#2d3748"
            bg     = "#1e2433"

        email_badge = (
            '<span style="background:#10b981;color:#fff;font-size:0.65rem;'
            'padding:2px 8px;border-radius:10px;margin-left:6px;">📧 Email Sent</span>'
            if a.get("email_sent") else
            '<span style="background:#374151;color:#94a3b8;font-size:0.65rem;'
            'padding:2px 8px;border-radius:10px;margin-left:6px;">No Email</span>'
        )
        recurring_badge = (
            '<span style="background:#f59e0b;color:#000;font-size:0.65rem;'
            'padding:2px 8px;border-radius:10px;margin-left:6px;">🔁 Recurring</span>'
            if a.get("recurring") else ""
        )
        auto_resolved  = a.get("resolved", None)
        if a.get("auto_action_attempted"):
            if auto_resolved:
                auto_fix_badge = ('<span style="background:#10b981;color:#fff;font-size:0.65rem;'
                                  'padding:2px 8px;border-radius:10px;margin-left:6px;">✅ Auto-Fixed</span>')
            else:
                retry_n = a.get("retry_count", 0)
                auto_fix_badge = (f'<span style="background:#ff1744;color:#fff;font-size:0.65rem;'
                                   f'padding:2px 8px;border-radius:10px;margin-left:6px;">'
                                   f'❌ Fix Failed (retried {retry_n}x)</span>')
        else:
            auto_fix_badge = ""
        reminder_count = a.get("reminder_count", 0)
        reminder_badge = (
            f'<span style="background:#f59e0b;color:#000;font-size:0.65rem;'
            f'padding:2px 8px;border-radius:10px;margin-left:6px;">'
            f'⏰ {reminder_count} Reminder(s) Sent</span>'
            if reminder_count > 0 else ""
        )
        last_sent_raw  = a.get("last_email_sent_time", "")
        last_email_str = last_sent_raw[:19] if last_sent_raw else "Never"

        col_card, col_btn = st.columns([6, 1])
        with col_card:
            st.markdown(f"""
            <div style="background:{bg};border:1px solid {border};border-radius:12px;
                        padding:1rem 1.2rem;margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                <div>
                  <span style="color:{sc};font-weight:700;font-size:0.9rem;">{sev}</span>
                  &nbsp;
                  <span style="color:#e2e8f0;">{icon} {itype}</span>
                  {email_badge}{recurring_badge}{auto_fix_badge}{reminder_badge}
                </div>
                <div style="display:flex;gap:12px;align-items:center;">
                  <span style="font-size:0.75rem;color:#64748b;">{a.get('user_email','')}</span>
                  <span style="font-size:0.75rem;color:#64748b;">{a.get('created_at','')[:19]}</span>
                  <span style="background:{'#ff6d00' if status=='Overdue' else '#1e2433'};
                               color:{'#fff' if status=='Overdue' else '#94a3b8'};
                               font-size:0.75rem;font-weight:600;padding:2px 10px;
                               border-radius:8px;border:1px solid {border};">
                    ⏱ {countdown}
                  </span>
                  <span style="background:{'#10b981' if status=='Resolved' else '#374151'};
                               color:#fff;font-size:0.7rem;padding:2px 8px;border-radius:8px;">
                    {status}
                  </span>
                </div>
              </div>
              <div style="margin-top:6px;color:#94a3b8;font-size:0.85rem;">
                {str(a.get('complaint',''))[:90]}{'...' if len(str(a.get('complaint','')))>90 else ''}
              </div>
              <div style="margin-top:8px;background:#0f1117;border-left:3px solid #8b5cf6;
                          border-radius:0 6px 6px 0;padding:8px 12px;">
                <span style="font-size:0.7rem;color:#8b5cf6;text-transform:uppercase;
                             letter-spacing:0.08em;">🤖 Agent Reasoning</span>
                <div style="color:#c4b5fd;font-size:0.8rem;margin-top:3px;line-height:1.5;">
                  {a.get('explanation','No explanation available.')}
                </div>
              </div>
              <div style="margin-top:6px;display:flex;gap:16px;flex-wrap:wrap;font-size:0.75rem;color:#64748b;">
                <span>🔧 Auto-fix: <b style="color:{'#10b981' if auto_resolved else '#ff6d00'};">
                  {'Succeeded' if auto_resolved else 'Failed'}</b></span>
                <span>🔁 Retries: <b style="color:#e2e8f0;">{a.get('retry_count', 0)}</b></span>
                <span>📧 Last email: <b style="color:#e2e8f0;">{last_email_str}</b></span>
                <span>⏰ Reminders sent: <b style="color:#f59e0b;">{reminder_count}</b></span>
              </div>
            </div>
            """, unsafe_allow_html=True)

        with col_btn:
            if status != "Resolved":
                if st.button("✅ Resolve", key=f"res_{aid}"):
                    agent.mark_alert_resolved(aid)
                    st.rerun()

    # ── Export ────────────────────────────────────────────────────────────────
    if filtered:
        st.markdown("<br>", unsafe_allow_html=True)
        export_df = pd.DataFrame([
            {k: v for k, v in a.items() if not k.startswith("_")}
            for a in filtered
        ])
        csv = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Export Alerts as CSV",
            data=csv,
            file_name=f"smartissue_alerts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
