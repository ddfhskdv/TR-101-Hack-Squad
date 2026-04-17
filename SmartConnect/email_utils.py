"""
email_utils.py
Sends HTML alert emails and hourly reminder emails to admin.
Deduplicates initial alerts via sent_alerts.json.
Reminder emails are controlled by agent.py (last_email_sent_time + 1h gap).
"""

import smtplib
import os
import json
import hashlib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

SMTP_HOST     = os.getenv("SMTP_HOST",     "smtp.gmail.com")
SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER     = os.getenv("SMTP_USER",     "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
ADMIN_EMAIL   = os.getenv("ADMIN_EMAIL",   "admin@smartissue.com")

SENT_FILE = Path(__file__).parent / "sent_alerts.json"

SEV_COLOR = {
    "Critical": "#ff1744",
    "High":     "#ff6d00",
    "Medium":   "#ffd600",
    "Low":      "#00c853",
}


# ── Deduplication helpers ─────────────────────────────────────────────────────
def _load_sent() -> set:
    if not SENT_FILE.exists():
        return set()
    with open(SENT_FILE) as f:
        return set(json.load(f))


def _save_sent(sent: set):
    with open(SENT_FILE, "w") as f:
        json.dump(list(sent), f)


def _alert_key(user_email: str, complaint: str, severity: str) -> str:
    raw = f"{user_email}|{complaint.strip().lower()}|{severity}"
    return hashlib.md5(raw.encode()).hexdigest()


def should_send_email(severity: str) -> bool:
    return severity in ("Critical", "High")


# ── Shared SMTP sender ────────────────────────────────────────────────────────
def _send(subject: str, html: str) -> tuple[bool, str]:
    if not SMTP_USER or not SMTP_PASSWORD:
        return False, "SMTP credentials not configured."
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = SMTP_USER
    msg["To"]      = ADMIN_EMAIL
    msg.attach(MIMEText(html, "html"))
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, ADMIN_EMAIL, msg.as_string())
        return True, "Email sent."
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed."
    except Exception as e:
        return False, f"Email failed: {e}"


def _base_html(header_title: str, header_sub: str, sev_color: str,
               severity: str, rows_html: str, extra_section: str = "") -> str:
    return f"""
    <html><body style="font-family:Arial,sans-serif;background:#0f1117;color:#e2e8f0;padding:24px;">
      <div style="max-width:580px;margin:auto;background:#1e2433;border-radius:14px;
                  border:1px solid #2d3748;overflow:hidden;">
        <div style="background:linear-gradient(135deg,#1a1f2e,#0f3460);padding:20px 24px;">
          <h2 style="margin:0;color:#fff;">{header_title}</h2>
          <p style="margin:4px 0 0;color:#94a3b8;font-size:13px;">{header_sub}</p>
        </div>
        <div style="padding:24px;">
          <table style="width:100%;border-collapse:collapse;font-size:14px;">
            {rows_html}
          </table>
          {extra_section}
          <div style="margin-top:20px;text-align:center;">
            <a href="http://localhost:8501"
               style="background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff;
                      padding:10px 28px;border-radius:8px;text-decoration:none;
                      font-weight:600;font-size:14px;">Open Admin Dashboard →</a>
          </div>
        </div>
        <div style="padding:12px 24px;border-top:1px solid #2d3748;
                    text-align:center;color:#374151;font-size:12px;">
          SmartIssue AI · Automated Alert System
        </div>
      </div>
    </body></html>
    """


def _issue_rows(user_email, issue_type, severity, priority, eta, sev_color) -> str:
    return f"""
    <tr><td style="padding:8px 0;color:#64748b;width:160px;">Reported By</td>
        <td style="padding:8px 0;color:#e2e8f0;font-weight:600;">{user_email}</td></tr>
    <tr><td style="padding:8px 0;color:#64748b;">Issue Type</td>
        <td style="padding:8px 0;">
          <span style="background:linear-gradient(90deg,#6366f1,#8b5cf6);color:#fff;
                       padding:3px 12px;border-radius:20px;font-size:13px;">{issue_type}</span>
        </td></tr>
    <tr><td style="padding:8px 0;color:#64748b;">Severity</td>
        <td style="padding:8px 0;">
          <span style="background:{sev_color};color:{'#000' if severity=='Medium' else '#fff'};
                       padding:3px 12px;border-radius:20px;font-size:13px;font-weight:700;">
            {severity}
          </span>
        </td></tr>
    <tr><td style="padding:8px 0;color:#64748b;">Priority</td>
        <td style="padding:8px 0;color:#e2e8f0;">P{priority}</td></tr>
    <tr><td style="padding:8px 0;color:#64748b;">Est. Resolution</td>
        <td style="padding:8px 0;color:#e2e8f0;">{eta}</td></tr>
    """


# ── Initial alert email ───────────────────────────────────────────────────────
def send_issue_alert(
    user_email: str, complaint: str, issue_type: str,
    severity: str, eta: str, priority: int,
    explanation: str = "",
    auto_action: str = "",
    auto_resolved: bool | None = None,
) -> tuple[bool, str]:
    if not should_send_email(severity):
        return False, "Email not required for this severity."

    key  = _alert_key(user_email, complaint, severity)
    sent = _load_sent()
    if key in sent:
        return False, "Alert already sent for this issue."

    sev_color = SEV_COLOR.get(severity, "#6366f1")
    now_str   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    resolution_section = ""
    if auto_resolved is not None:
        res_color = "#10b981" if auto_resolved else "#ff6d00"
        res_label = "✅ Auto-Resolved" if auto_resolved else "❌ Auto-Resolution Failed — Manual action required"
        resolution_section = f"""
        <div style="margin-top:14px;background:#252d3d;border-left:3px solid {res_color};
                    border-radius:0 8px 8px 0;padding:12px 16px;">
          <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                      letter-spacing:0.1em;margin-bottom:4px;">🤖 Auto-Resolution Status</div>
          <div style="color:{res_color};font-size:13px;font-weight:600;">{res_label}</div>
          {f'<div style="color:#94a3b8;font-size:12px;margin-top:4px;">{auto_action}</div>' if auto_action else ''}
        </div>"""

    extra = f"""
    <div style="margin-top:14px;background:#252d3d;border-left:3px solid #6366f1;
                border-radius:0 8px 8px 0;padding:12px 16px;">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                  letter-spacing:0.1em;margin-bottom:6px;">Complaint</div>
      <div style="color:#cbd5e1;font-size:14px;">{complaint}</div>
    </div>
    {f'''<div style="margin-top:14px;background:#1a1f2e;border-left:3px solid #8b5cf6;
                border-radius:0 8px 8px 0;padding:12px 16px;">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                  letter-spacing:0.1em;margin-bottom:6px;">🤖 Agent Reasoning</div>
      <div style="color:#c4b5fd;font-size:13px;">{explanation}</div>
    </div>''' if explanation else ''}
    {resolution_section}
    """

    rows = _issue_rows(user_email, issue_type, severity, priority, eta, sev_color)
    html = _base_html(
        "🧠 SmartIssue AI — New Issue Alert",
        f"Submitted at {now_str}",
        sev_color, severity, rows, extra,
    )

    subject = (
        f"🚨 Critical Issue — Immediate Action Required | {issue_type}"
        if severity == "Critical"
        else f"⚠️ High Severity Alert — {issue_type} Issue from {user_email}"
    )

    ok, msg = _send(subject, html)
    if ok:
        sent.add(key)
        _save_sent(sent)
    return ok, msg


# ── Hourly reminder email ─────────────────────────────────────────────────────
def send_reminder_email(alert: dict) -> tuple[bool, str]:
    """
    Send a reminder email for an unresolved alert.
    No deduplication key — caller (agent.process_reminders) controls the 1h gap.
    """
    severity    = alert.get("severity", "")
    issue_type  = alert.get("issue_type", "")
    user_email  = alert.get("user_email", "")
    complaint   = alert.get("complaint", "")
    eta         = alert.get("eta", "")
    priority    = alert.get("priority", 5)
    auto_action = alert.get("auto_action", "")
    reminder_n  = alert.get("reminder_count", 0) + 1
    created_at  = alert.get("created_at", "")[:19]
    status      = alert.get("_status", alert.get("status", "Active"))

    sev_color = SEV_COLOR.get(severity, "#6366f1")
    now_str   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    extra = f"""
    <div style="margin-top:14px;background:#2d1a00;border-left:3px solid #ff6d00;
                border-radius:0 8px 8px 0;padding:12px 16px;">
      <div style="font-size:11px;color:#ff6d00;text-transform:uppercase;
                  letter-spacing:0.1em;margin-bottom:4px;">⏰ Reminder #{reminder_n}</div>
      <div style="color:#fed7aa;font-size:13px;">
        This issue has been unresolved since {created_at}. Current status: <b>{status}</b>.
        Auto-resolution was attempted but failed. Manual intervention is required.
      </div>
    </div>
    <div style="margin-top:14px;background:#252d3d;border-left:3px solid #6366f1;
                border-radius:0 8px 8px 0;padding:12px 16px;">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                  letter-spacing:0.1em;margin-bottom:6px;">Complaint</div>
      <div style="color:#cbd5e1;font-size:14px;">{complaint}</div>
    </div>
    {f'''<div style="margin-top:14px;background:#1a1f2e;border-left:3px solid #8b5cf6;
                border-radius:0 8px 8px 0;padding:12px 16px;">
      <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                  letter-spacing:0.1em;margin-bottom:4px;">🤖 Auto-Fix Attempted</div>
      <div style="color:#c4b5fd;font-size:13px;">{auto_action}</div>
    </div>''' if auto_action else ''}
    """

    rows    = _issue_rows(user_email, issue_type, severity, priority, eta, sev_color)
    html    = _base_html(
        f"⏰ Reminder #{reminder_n}: Issue Still Unresolved",
        f"Sent at {now_str} · Originally reported at {created_at}",
        sev_color, severity, rows, extra,
    )
    subject = f"⏰ Reminder #{reminder_n}: {severity} {issue_type} Issue Still Unresolved"

    return _send(subject, html)
