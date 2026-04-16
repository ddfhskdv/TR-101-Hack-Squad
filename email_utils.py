"""
email_utils.py
Sends HTML email alerts to admin for Critical/High issues.
Deduplicates via sent_alerts.json — each unique alert is sent only once.
Configure SMTP via environment variables (or .env file).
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


def send_issue_alert(
    user_email: str, complaint: str, issue_type: str,
    severity: str, eta: str, priority: int,
    explanation: str = ""
) -> tuple[bool, str]:
    """
    Send an HTML alert email to admin.
    Returns (success, message).
    Skips if already sent or severity is not Critical/High.
    """
    if not should_send_email(severity):
        return False, "Email not required for this severity."

    if not SMTP_USER or not SMTP_PASSWORD:
        return False, "SMTP credentials not configured (set SMTP_USER and SMTP_PASSWORD)."

    key  = _alert_key(user_email, complaint, severity)
    sent = _load_sent()
    if key in sent:
        return False, "Alert already sent for this issue."

    sev_color    = SEV_COLOR.get(severity, "#6366f1")
    submitted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#0f1117;color:#e2e8f0;padding:24px;">
      <div style="max-width:560px;margin:auto;background:#1e2433;border-radius:14px;
                  border:1px solid #2d3748;overflow:hidden;">
        <div style="background:linear-gradient(135deg,#1a1f2e,#0f3460);padding:20px 24px;">
          <h2 style="margin:0;color:#fff;">🧠 SmartIssue AI — New Issue Alert</h2>
          <p style="margin:4px 0 0;color:#94a3b8;font-size:13px;">Submitted at {submitted_at}</p>
        </div>
        <div style="padding:24px;">
          <table style="width:100%;border-collapse:collapse;font-size:14px;">
            <tr><td style="padding:8px 0;color:#64748b;width:140px;">Reported By</td>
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
          </table>
          <div style="margin-top:16px;background:#252d3d;border-left:3px solid #6366f1;
                      border-radius:0 8px 8px 0;padding:12px 16px;">
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                        letter-spacing:0.1em;margin-bottom:6px;">Complaint</div>
            <div style="color:#cbd5e1;font-size:14px;">{complaint}</div>
          </div>
          {f'''<div style="margin-top:16px;background:#1a1f2e;border-left:3px solid #8b5cf6;
                      border-radius:0 8px 8px 0;padding:12px 16px;">
            <div style="font-size:11px;color:#64748b;text-transform:uppercase;
                        letter-spacing:0.1em;margin-bottom:6px;">🤖 Agent Reasoning</div>
            <div style="color:#c4b5fd;font-size:13px;">{explanation}</div>
          </div>''' if explanation else ''}
          <div style="margin-top:20px;text-align:center;">
            <a href="http://localhost:8501" style="background:linear-gradient(135deg,#6366f1,#8b5cf6);
               color:#fff;padding:10px 28px;border-radius:8px;text-decoration:none;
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

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[SmartIssue] {severity} Alert — {issue_type} Issue from {user_email}"
    msg["From"]    = SMTP_USER
    msg["To"]      = ADMIN_EMAIL
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, ADMIN_EMAIL, msg.as_string())
        sent.add(key)
        _save_sent(sent)
        return True, "Alert email sent to admin."
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed. Check SMTP_USER and SMTP_PASSWORD."
    except Exception as e:
        return False, f"Email failed: {str(e)}"
