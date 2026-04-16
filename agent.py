"""
agent.py
AI Agent Engine — combines ML classification with rule-based reasoning,
generates human-readable explanations, detects recurring issues via
alerts.json memory, and decides automated actions per severity.
"""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

ALERTS_FILE = Path(__file__).parent / "alerts.json"

# Deadline in seconds per severity (for countdown timer)
DEADLINES = {"Critical": 120, "High": 300, "Medium": 1800, "Low": 7200}

# Keywords that override or reinforce classification
RULE_KEYWORDS = {
    "Network":     ["network", "wifi", "internet", "vpn", "dns", "connection", "latency",
                    "packet", "firewall", "bandwidth", "disconnect", "timeout"],
    "Login":       ["login", "password", "auth", "credential", "sso", "token", "session",
                    "account", "locked", "2fa", "mfa", "ldap", "oauth"],
    "Server":      ["server", "crash", "database", "api", "deploy", "container", "disk",
                    "service", "500", "502", "nginx", "kubernetes", "redis", "pod"],
    "Performance": ["slow", "cpu", "memory", "lag", "freeze", "timeout", "leak",
                    "performance", "load", "response", "cache", "thread", "queue"],
    "Hardware":    ["hardware", "laptop", "screen", "keyboard", "printer", "monitor",
                    "usb", "battery", "overheating", "mouse", "webcam", "gpu", "ram"],
}

SEV_ORDER = ["Low", "Medium", "High", "Critical"]


# ── Memory helpers ────────────────────────────────────────────────────────────
def _load_alerts() -> list:
    if not ALERTS_FILE.exists():
        return []
    with open(ALERTS_FILE) as f:
        return json.load(f)


def _save_alerts(alerts: list):
    with open(ALERTS_FILE, "w") as f:
        json.dump(alerts, f, indent=2, default=str)


# ── Rule-based type override ──────────────────────────────────────────────────
def _rule_type(complaint: str) -> str | None:
    """Return the issue type with the most keyword matches, or None."""
    text   = complaint.lower()
    scores = {t: sum(1 for kw in kws if kw in text) for t, kws in RULE_KEYWORDS.items()}
    best   = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def _rule_severity(cpu: float, memory: float, errors: int) -> str:
    """Pure metric-based severity."""
    score = (cpu / 100) * 0.4 + (memory / 100) * 0.3 + min(errors / 20, 1) * 0.3
    if score >= 0.75:   return "Critical"
    elif score >= 0.55: return "High"
    elif score >= 0.35: return "Medium"
    else:               return "Low"


def _escalate(severity: str) -> str:
    idx = SEV_ORDER.index(severity)
    return SEV_ORDER[min(idx + 1, len(SEV_ORDER) - 1)]


# ── Recurrence check ──────────────────────────────────────────────────────────
def _check_recurrence(complaint: str, issue_type: str, user_email: str) -> tuple[bool, int]:
    """
    Returns (is_recurring, count) — True if same user submitted same type
    more than once in the last 24 hours.
    """
    alerts  = _load_alerts()
    cutoff  = datetime.now() - timedelta(hours=24)
    text_lc = complaint.strip().lower()
    matches = [
        a for a in alerts
        if a.get("user_email") == user_email
        and a.get("issue_type") == issue_type
        and datetime.fromisoformat(a["created_at"]) > cutoff
    ]
    return len(matches) > 0, len(matches)


# ── Explanation builder ───────────────────────────────────────────────────────
def _build_explanation(
    complaint: str, issue_type: str, severity: str,
    ml_type: str, rule_type: str | None,
    ml_sev: str, rule_sev: str,
    cpu: float, memory: float, errors: int,
    is_recurring: bool, recur_count: int,
    escalated: bool, action: str,
) -> str:
    parts = []

    # Classification reasoning
    kws = [kw for kw in RULE_KEYWORDS.get(issue_type, []) if kw in complaint.lower()]
    if kws and rule_type == issue_type:
        parts.append(
            f"Classified as {issue_type} because the complaint contains keywords "
            f"'{', '.join(kws[:3])}' (rule-based match)."
        )
    elif ml_type == issue_type:
        parts.append(
            f"Classified as {issue_type} by the ML model "
            f"(rule-based check found no stronger match)."
        )
    else:
        parts.append(
            f"Classified as {issue_type} — ML predicted {ml_type} but "
            f"rule-based analysis overrode it based on complaint keywords."
        )

    # Severity reasoning
    if cpu > 85 and memory > 85:
        parts.append(
            f"Severity set to {severity} because CPU ({cpu}%) and memory ({memory}%) "
            f"are both critically high."
        )
    elif cpu > 85:
        parts.append(f"Severity influenced by high CPU usage ({cpu}%).")
    elif memory > 85:
        parts.append(f"Severity influenced by high memory usage ({memory}%).")
    elif errors > 10:
        parts.append(f"Severity influenced by high error count ({errors} errors).")
    else:
        parts.append(f"Severity assigned as {severity} based on combined system metrics.")

    # Recurrence
    if is_recurring:
        parts.append(
            f"⚠️ Recurring issue detected — this user has submitted {recur_count} similar "
            f"{issue_type} issue(s) in the last 24 hours. Severity escalated."
        )

    # Action taken
    parts.append(f"Action taken: {action}.")

    return " ".join(parts)


# ── Main agent entry point ────────────────────────────────────────────────────
def run(
    complaint: str,
    cpu: float,
    memory: float,
    errors: int,
    user_email: str,
    ml_result: dict,          # output from IssueClassifier.predict()
) -> dict:
    """
    Run the AI agent pipeline.
    Returns enriched result dict with explanation, action, deadline, alert_id.
    """
    ml_type = ml_result["issue_type"]
    ml_sev  = ml_result["severity"]

    # ── Step 1: Rule-based type override ─────────────────────────────────────
    rule_type = _rule_type(complaint)
    issue_type = rule_type if rule_type else ml_type

    # ── Step 2: Rule-based severity ───────────────────────────────────────────
    rule_sev  = _rule_severity(cpu, memory, errors)
    # Take the higher of ML and rule severity
    severity  = SEV_ORDER[max(SEV_ORDER.index(ml_sev), SEV_ORDER.index(rule_sev))]

    # ── Step 3: Recurrence check + escalation ─────────────────────────────────
    is_recurring, recur_count = _check_recurrence(complaint, issue_type, user_email)
    escalated = False
    if is_recurring:
        severity  = _escalate(severity)
        escalated = True

    # ── Step 4: Decide action ─────────────────────────────────────────────────
    if severity == "Critical":
        action = "Email alert sent to admin immediately. Deadline: 2 minutes."
    elif severity == "High":
        action = "Email alert sent to admin. Deadline: 5 minutes."
    elif severity == "Medium":
        action = "Issue logged and queued for review. Deadline: 30 minutes."
    else:
        action = "Issue logged for monitoring. Deadline: 2 hours."

    # ── Step 5: Build explanation ─────────────────────────────────────────────
    explanation = _build_explanation(
        complaint, issue_type, severity,
        ml_type, rule_type, ml_sev, rule_sev,
        cpu, memory, errors,
        is_recurring, recur_count, escalated, action,
    )

    # ── Step 6: Persist to alerts.json (agent memory) ─────────────────────────
    now        = datetime.now()
    deadline   = now + timedelta(seconds=DEADLINES[severity])
    alert_id   = f"{user_email}_{int(now.timestamp())}"

    alert_record = {
        "alert_id":    alert_id,
        "user_email":  user_email,
        "complaint":   complaint,
        "issue_type":  issue_type,
        "severity":    severity,
        "priority":    ml_result["priority"],
        "eta":         ml_result["eta"],
        "cpu":         cpu,
        "memory":      memory,
        "errors":      errors,
        "created_at":  now.isoformat(),
        "deadline":    deadline.isoformat(),
        "status":      "Active",
        "email_sent":  False,
        "explanation": explanation,
        "recurring":   is_recurring,
    }

    alerts = _load_alerts()
    alerts.append(alert_record)
    _save_alerts(alerts)

    # ── Return enriched result ────────────────────────────────────────────────
    return {
        **ml_result,
        "issue_type":   issue_type,
        "severity":     severity,
        "explanation":  explanation,
        "action":       action,
        "alert_id":     alert_id,
        "deadline":     deadline.isoformat(),
        "is_recurring": is_recurring,
        "recur_count":  recur_count,
        "escalated":    escalated,
        # keep original ML outputs for display
        "ml_type":      ml_type,
        "ml_severity":  ml_sev,
        "rule_type":    rule_type,
        "rule_severity": rule_sev,
    }


# ── Alert memory helpers used by admin.py ─────────────────────────────────────
def get_all_alerts() -> list:
    return _load_alerts()


def mark_alert_resolved(alert_id: str):
    alerts = _load_alerts()
    for a in alerts:
        if a["alert_id"] == alert_id:
            a["status"] = "Resolved"
    _save_alerts(alerts)


def mark_email_sent(alert_id: str):
    alerts = _load_alerts()
    for a in alerts:
        if a["alert_id"] == alert_id:
            a["email_sent"] = True
    _save_alerts(alerts)


def compute_status(alert: dict) -> str:
    """Return 'Resolved', 'Overdue', or 'Active'."""
    if alert.get("status") == "Resolved":
        return "Resolved"
    deadline = datetime.fromisoformat(alert["deadline"])
    return "Overdue" if datetime.now() > deadline else "Active"


def seconds_remaining(alert: dict) -> int:
    deadline = datetime.fromisoformat(alert["deadline"])
    return max(0, int((deadline - datetime.now()).total_seconds()))
