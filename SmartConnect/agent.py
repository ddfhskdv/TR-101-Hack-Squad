"""
agent.py
AI Agent Engine — classification, reasoning, auto-resolution, retry logic,
and hourly reminder scheduling. All state persisted in alerts.json.
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

ALERTS_FILE = Path(__file__).parent / "alerts.json"

DEADLINES    = {"Critical": 120, "High": 300, "Medium": 1800, "Low": 7200}
REMINDER_GAP = 3600   # seconds between reminder emails (1 hour)
MAX_RETRIES  = 1      # retry auto-fix once only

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

# Auto-fix actions per issue type (simulated)
AUTO_FIX_ACTIONS = {
    "Login":       "Agent attempted: cleared session cache, reset authentication tokens, "
                   "and triggered SSO re-sync.",
    "Server":      "Agent attempted: restarted failed services, cleared disk cache, "
                   "and triggered health-check probe.",
    "Performance": "Agent attempted: killed high-CPU processes, flushed memory cache, "
                   "and scaled resource limits.",
    "Network":     "Agent attempted: flushed DNS cache, reset network adapter, "
                   "and re-established VPN tunnel.",
    "Hardware":    "Agent attempted: ran hardware diagnostics and flagged device for inspection.",
}

# Resolution probability per severity (lower severity = easier to auto-fix)
_FIX_PROBABILITY = {"Low": 0.90, "Medium": 0.70, "High": 0.45, "Critical": 0.20}


# ── Persistence ───────────────────────────────────────────────────────────────
def _load_alerts() -> list:
    if not ALERTS_FILE.exists():
        return []
    with open(ALERTS_FILE) as f:
        return json.load(f)


def _save_alerts(alerts: list):
    with open(ALERTS_FILE, "w") as f:
        json.dump(alerts, f, indent=2, default=str)


def _update_alert(alert_id: str, fields: dict):
    alerts = _load_alerts()
    for a in alerts:
        if a["alert_id"] == alert_id:
            a.update(fields)
    _save_alerts(alerts)


# ── Rule helpers ──────────────────────────────────────────────────────────────
def _rule_type(complaint: str) -> str | None:
    text   = complaint.lower()
    scores = {t: sum(1 for kw in kws if kw in text) for t, kws in RULE_KEYWORDS.items()}
    best   = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def _rule_severity(cpu: float, memory: float, errors: int) -> str:
    score = (cpu / 100) * 0.4 + (memory / 100) * 0.3 + min(errors / 20, 1) * 0.3
    if score >= 0.75:   return "Critical"
    elif score >= 0.55: return "High"
    elif score >= 0.35: return "Medium"
    else:               return "Low"


def _escalate(severity: str) -> str:
    idx = SEV_ORDER.index(severity)
    return SEV_ORDER[min(idx + 1, len(SEV_ORDER) - 1)]


def _check_recurrence(issue_type: str, user_email: str) -> tuple[bool, int]:
    alerts = _load_alerts()
    cutoff = datetime.now() - timedelta(hours=24)
    matches = [
        a for a in alerts
        if a.get("user_email") == user_email
        and a.get("issue_type") == issue_type
        and datetime.fromisoformat(a["created_at"]) > cutoff
    ]
    return len(matches) > 0, len(matches)


# ── Auto-resolution simulation ────────────────────────────────────────────────
def _attempt_auto_fix(issue_type: str, severity: str, seed: int = 0) -> tuple[bool, str]:
    """
    Simulate an auto-fix attempt.
    Returns (resolved: bool, action_description: str).
    Uses deterministic seed so the same issue always gets the same result
    within a session (avoids flip-flopping on retry display).
    """
    random.seed(seed)
    prob      = _FIX_PROBABILITY.get(severity, 0.5)
    resolved  = random.random() < prob
    action    = AUTO_FIX_ACTIONS.get(issue_type, "Agent attempted generic remediation.")
    return resolved, action


def _should_send_reminder(alert: dict) -> bool:
    """
    Return True if the alert is still unresolved and 1 hour has passed
    since the last email was sent.
    """
    if alert.get("status") == "Resolved":
        return False
    if not alert.get("resolved") is False:
        # Only remind for explicitly unresolved issues
        return False
    last_sent = alert.get("last_email_sent_time")
    if not last_sent:
        return False
    elapsed = (datetime.now() - datetime.fromisoformat(last_sent)).total_seconds()
    return elapsed >= REMINDER_GAP


# ── Explanation builder ───────────────────────────────────────────────────────
def _build_explanation(
    complaint: str, issue_type: str, severity: str,
    ml_type: str, rule_type: str | None,
    cpu: float, memory: float, errors: int,
    is_recurring: bool, recur_count: int,
    escalated: bool, action: str,
    auto_resolved: bool, auto_action: str, retry_count: int,
) -> str:
    parts = []

    kws = [kw for kw in RULE_KEYWORDS.get(issue_type, []) if kw in complaint.lower()]
    if kws and rule_type == issue_type:
        parts.append(
            f"Classified as {issue_type} because the complaint contains keywords "
            f"'{', '.join(kws[:3])}' (rule-based match)."
        )
    elif ml_type == issue_type:
        parts.append(f"Classified as {issue_type} by the ML model.")
    else:
        parts.append(
            f"Classified as {issue_type} — ML predicted {ml_type} but "
            f"rule-based analysis overrode it."
        )

    if cpu > 85 and memory > 85:
        parts.append(
            f"Severity set to {severity} — CPU ({cpu}%) and memory ({memory}%) "
            f"are both critically high."
        )
    elif cpu > 85:
        parts.append(f"Severity influenced by high CPU ({cpu}%).")
    elif memory > 85:
        parts.append(f"Severity influenced by high memory ({memory}%).")
    elif errors > 10:
        parts.append(f"Severity influenced by high error count ({errors}).")
    else:
        parts.append(f"Severity assigned as {severity} based on combined metrics.")

    if is_recurring:
        parts.append(
            f"⚠️ Recurring — {recur_count} similar {issue_type} issue(s) in 24h. "
            f"Severity escalated."
        )

    parts.append(f"Action: {action}.")
    parts.append(auto_action)

    if auto_resolved:
        parts.append("✅ Auto-resolution succeeded.")
    else:
        attempts = retry_count + 1
        parts.append(
            f"❌ Auto-resolution failed after {attempts} attempt(s). "
            f"Admin notified. Hourly reminders scheduled."
        )

    return " ".join(parts)


# ── Main agent pipeline ───────────────────────────────────────────────────────
def run(
    complaint: str,
    cpu: float,
    memory: float,
    errors: int,
    user_email: str,
    ml_result: dict,
) -> dict:
    ml_type = ml_result["issue_type"]
    ml_sev  = ml_result["severity"]

    # Step 1 — type
    rule_type  = _rule_type(complaint)
    issue_type = rule_type if rule_type else ml_type

    # Step 2 — severity (take higher of ML vs rule)
    rule_sev = _rule_severity(cpu, memory, errors)
    severity = SEV_ORDER[max(SEV_ORDER.index(ml_sev), SEV_ORDER.index(rule_sev))]

    # Step 3 — recurrence + escalation
    is_recurring, recur_count = _check_recurrence(issue_type, user_email)
    escalated = False
    if is_recurring:
        severity  = _escalate(severity)
        escalated = True

    # Step 4 — action label
    if severity == "Critical":
        action = "Email alert sent to admin immediately. Deadline: 2 minutes."
    elif severity == "High":
        action = "Email alert sent to admin. Deadline: 5 minutes."
    elif severity == "Medium":
        action = "Issue logged and queued for review. Deadline: 30 minutes."
    else:
        action = "Issue logged for monitoring. Deadline: 2 hours."

    # Step 5 — auto-resolution attempt (seed = hash of complaint for consistency)
    seed          = hash(complaint + issue_type) & 0xFFFFFF
    auto_resolved, auto_action = _attempt_auto_fix(issue_type, severity, seed)

    # Step 6 — retry once if first attempt failed
    retry_count = 0
    if not auto_resolved:
        retry_count = 1
        auto_resolved, _ = _attempt_auto_fix(issue_type, severity, seed + 1)

    # Step 7 — explanation
    explanation = _build_explanation(
        complaint, issue_type, severity,
        ml_type, rule_type,
        cpu, memory, errors,
        is_recurring, recur_count, escalated, action,
        auto_resolved, auto_action, retry_count,
    )

    # Step 8 — persist
    now      = datetime.now()
    deadline = now + timedelta(seconds=DEADLINES[severity])
    alert_id = f"{user_email}_{int(now.timestamp())}"

    alert_record = {
        "alert_id":              alert_id,
        "user_email":            user_email,
        "complaint":             complaint,
        "issue_type":            issue_type,
        "severity":              severity,
        "priority":              ml_result["priority"],
        "eta":                   ml_result["eta"],
        "cpu":                   cpu,
        "memory":                memory,
        "errors":                errors,
        "created_at":            now.isoformat(),
        "deadline":              deadline.isoformat(),
        "status":                "Resolved" if auto_resolved else "Active",
        "email_sent":            False,
        "explanation":           explanation,
        "recurring":             is_recurring,
        # ── new fields ──────────────────────────────────────────────────────
        "auto_action_attempted": True,
        "auto_action":           auto_action,
        "resolved":              auto_resolved,
        "retry_count":           retry_count,
        "last_email_sent_time":  None,
        "reminder_count":        0,
    }

    alerts = _load_alerts()
    alerts.append(alert_record)
    _save_alerts(alerts)

    return {
        **ml_result,
        "issue_type":    issue_type,
        "severity":      severity,
        "explanation":   explanation,
        "action":        action,
        "alert_id":      alert_id,
        "deadline":      deadline.isoformat(),
        "is_recurring":  is_recurring,
        "recur_count":   recur_count,
        "escalated":     escalated,
        "ml_type":       ml_type,
        "ml_severity":   ml_sev,
        "rule_type":     rule_type,
        "rule_severity": rule_sev,
        # auto-resolution
        "auto_resolved":         auto_resolved,
        "auto_action":           auto_action,
        "auto_action_attempted": True,
        "retry_count":           retry_count,
    }


# ── Reminder processor (called by admin dashboard on each render) ─────────────
def process_reminders() -> list[dict]:
    """
    Check all unresolved alerts. Return list of alerts that need a reminder
    email sent right now (caller handles actual sending).
    Does NOT send emails itself — keeps email logic in email_utils.
    """
    alerts  = _load_alerts()
    pending = []
    for a in alerts:
        if _should_send_reminder(a):
            pending.append(a)
    return pending


def record_reminder_sent(alert_id: str):
    """Update last_email_sent_time and increment reminder_count."""
    _update_alert(alert_id, {
        "last_email_sent_time": datetime.now().isoformat(),
        "reminder_count":       _get_field(alert_id, "reminder_count", 0) + 1,
        "email_sent":           True,
    })


def _get_field(alert_id: str, field: str, default=None):
    for a in _load_alerts():
        if a["alert_id"] == alert_id:
            return a.get(field, default)
    return default


# ── Public helpers ────────────────────────────────────────────────────────────
def get_all_alerts() -> list:
    return _load_alerts()


def mark_alert_resolved(alert_id: str):
    _update_alert(alert_id, {"status": "Resolved", "resolved": True})


def mark_email_sent(alert_id: str):
    _update_alert(alert_id, {
        "email_sent":           True,
        "last_email_sent_time": datetime.now().isoformat(),
    })


def compute_status(alert: dict) -> str:
    if alert.get("status") == "Resolved":
        return "Resolved"
    deadline = datetime.fromisoformat(alert["deadline"])
    return "Overdue" if datetime.now() > deadline else "Active"


def seconds_remaining(alert: dict) -> int:
    deadline = datetime.fromisoformat(alert["deadline"])
    return max(0, int((deadline - datetime.now()).total_seconds()))
