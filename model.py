"""
model.py
Trains two Random Forest classifiers (issue type + severity) and provides
rule-based root cause analysis, solution recommendations, priority scoring,
and estimated resolution time.
"""

import pickle
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

from sample_data import generate_dataset
from data_processing import DataProcessor

# ── Knowledge base ────────────────────────────────────────────────────────────
ROOT_CAUSES = {
    ("Network",     "Critical"): "Complete network infrastructure failure or ISP outage.",
    ("Network",     "High"):     "Router/switch misconfiguration or high packet loss.",
    ("Network",     "Medium"):   "DNS misconfiguration or intermittent connectivity.",
    ("Network",     "Low"):      "Minor network congestion or WiFi interference.",

    ("Login",       "Critical"): "Identity provider (IdP) outage or security breach detected.",
    ("Login",       "High"):     "Authentication service down or token signing key rotated.",
    ("Login",       "Medium"):   "Session management bug or MFA service degraded.",
    ("Login",       "Low"):      "User credential issue or browser cache problem.",

    ("Server",      "Critical"): "Production server crash or database corruption.",
    ("Server",      "High"):     "Service process killed by OOM or disk full condition.",
    ("Server",      "Medium"):   "Unhandled exception in application code or config error.",
    ("Server",      "Low"):      "Non-critical service restart or minor deployment issue.",

    ("Performance", "Critical"): "System resource exhaustion — CPU/memory at 100%.",
    ("Performance", "High"):     "Memory leak or runaway process consuming resources.",
    ("Performance", "Medium"):   "Inefficient database queries or cache invalidation storm.",
    ("Performance", "Low"):      "Suboptimal code path or minor resource contention.",

    ("Hardware",    "Critical"): "Critical hardware failure — disk, RAM, or power supply.",
    ("Hardware",    "High"):     "Hardware component degradation causing system instability.",
    ("Hardware",    "Medium"):   "Peripheral device failure or driver incompatibility.",
    ("Hardware",    "Low"):      "Minor hardware issue or loose connection.",
}

SOLUTIONS = {
    ("Network",     "Critical"): ["Escalate to network ops immediately", "Activate backup ISP link", "Notify all stakeholders"],
    ("Network",     "High"):     ["Restart core network devices", "Check BGP/routing tables", "Run traceroute diagnostics"],
    ("Network",     "Medium"):   ["Flush DNS cache", "Check firewall rules", "Verify DHCP lease pool"],
    ("Network",     "Low"):      ["Reconnect WiFi", "Move closer to access point", "Restart network adapter"],

    ("Login",       "Critical"): ["Engage security team immediately", "Rotate all auth tokens", "Enable incident response plan"],
    ("Login",       "High"):     ["Restart auth service", "Check IdP health dashboard", "Verify SSL certificates"],
    ("Login",       "Medium"):   ["Clear session store", "Check MFA provider status", "Review recent auth config changes"],
    ("Login",       "Low"):      ["Reset user password", "Clear browser cookies", "Re-enroll MFA device"],

    ("Server",      "Critical"): ["Trigger disaster recovery", "Restore from latest backup", "Page on-call engineer"],
    ("Server",      "High"):     ["Restart failed services", "Free disk space immediately", "Check container orchestrator logs"],
    ("Server",      "Medium"):   ["Review application error logs", "Roll back last deployment", "Increase memory limits"],
    ("Server",      "Low"):      ["Monitor service health", "Review deployment logs", "Check config file changes"],

    ("Performance", "Critical"): ["Kill runaway processes", "Scale horizontally immediately", "Enable circuit breakers"],
    ("Performance", "High"):     ["Profile memory usage", "Restart application server", "Increase resource quotas"],
    ("Performance", "Medium"):   ["Optimize slow queries", "Warm up cache", "Review recent code changes"],
    ("Performance", "Low"):      ["Enable query caching", "Review background job schedules", "Profile hot code paths"],

    ("Hardware",    "Critical"): ["Replace failed hardware immediately", "Restore from backup to spare machine", "Escalate to hardware vendor"],
    ("Hardware",    "High"):     ["Run hardware diagnostics", "Check device manager for errors", "Schedule hardware replacement"],
    ("Hardware",    "Medium"):   ["Update device drivers", "Reseat hardware components", "Test with replacement peripheral"],
    ("Hardware",    "Low"):      ["Check cable connections", "Restart device", "Update firmware"],
}

# Estimated resolution time in minutes
RESOLUTION_TIME = {
    "Critical": 30,
    "High":     120,
    "Medium":   480,
    "Low":      1440,
}

# Priority score (1=highest, 5=lowest)
PRIORITY_SCORE = {
    ("Server",      "Critical"): 1,
    ("Performance", "Critical"): 1,
    ("Network",     "Critical"): 1,
    ("Login",       "Critical"): 2,
    ("Hardware",    "Critical"): 2,
    ("Server",      "High"):     2,
    ("Performance", "High"):     2,
    ("Network",     "High"):     3,
    ("Login",       "High"):     3,
    ("Hardware",    "High"):     3,
    ("Server",      "Medium"):   3,
    ("Performance", "Medium"):   4,
    ("Network",     "Medium"):   4,
    ("Login",       "Medium"):   4,
    ("Hardware",    "Medium"):   4,
    ("Server",      "Low"):      5,
    ("Performance", "Low"):      5,
    ("Network",     "Low"):      5,
    ("Login",       "Low"):      5,
    ("Hardware",    "Low"):      5,
}

CONFIDENCE_THRESHOLD = 0.50  # warn if top confidence is below this


class IssueClassifier:
    def __init__(self):
        self.processor = DataProcessor()
        self.type_model     = RandomForestClassifier(n_estimators=150, random_state=42, n_jobs=-1)
        self.severity_model = RandomForestClassifier(n_estimators=150, random_state=42, n_jobs=-1)
        self.trained = False

    def train(self, verbose=False):
        df = generate_dataset(n=500)
        X = self.processor.fit_transform(df)
        y_type = df["issue_type"].to_numpy(dtype=str)
        y_sev  = df["severity"].to_numpy(dtype=str)

        X_tr, X_te, yt_tr, yt_te, ys_tr, ys_te = train_test_split(
            X, y_type, y_sev, test_size=0.2, random_state=42
        )
        self.type_model.fit(X_tr, yt_tr)
        self.severity_model.fit(X_tr, ys_tr)
        self.trained = True

        if verbose:
            print("=== Issue Type ===")
            print(classification_report(yt_te, self.type_model.predict(X_te)))
            print("=== Severity ===")
            print(classification_report(ys_te, self.severity_model.predict(X_te)))

    def predict(self, complaint: str, cpu: float, memory: float, errors: int) -> dict:
        if not self.trained:
            self.train()

        X = self.processor.transform_single(complaint, cpu, memory, errors)
        issue_type = self.type_model.predict(X)[0]
        severity   = self.severity_model.predict(X)[0]

        type_proba = dict(zip(
            self.type_model.classes_,
            self.type_model.predict_proba(X)[0].round(3)
        ))
        sev_proba = dict(zip(
            self.severity_model.classes_,
            self.severity_model.predict_proba(X)[0].round(3)
        ))

        top_confidence = max(type_proba.values())
        low_confidence = top_confidence < CONFIDENCE_THRESHOLD

        key = (issue_type, severity)
        priority = PRIORITY_SCORE.get(key, 5)
        eta_mins = RESOLUTION_TIME.get(severity, 480)

        # Human-readable ETA
        if eta_mins < 60:
            eta_str = f"{eta_mins} minutes"
        elif eta_mins < 1440:
            eta_str = f"{eta_mins // 60} hour{'s' if eta_mins >= 120 else ''}"
        else:
            eta_str = f"{eta_mins // 1440} day{'s' if eta_mins >= 2880 else ''}"

        # Extract top keywords from complaint
        keywords = self.processor.extract_keywords(complaint)

        return {
            "issue_type":       issue_type,
            "severity":         severity,
            "root_cause":       ROOT_CAUSES.get(key, "Unknown root cause."),
            "solutions":        SOLUTIONS.get(key, ["Contact support team."]),
            "type_confidence":  type_proba,
            "sev_confidence":   sev_proba,
            "priority":         priority,
            "eta":              eta_str,
            "low_confidence":   low_confidence,
            "keywords":         keywords,
        }

    def save(self, path="model.pkl"):
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path="model.pkl"):
        with open(path, "rb") as f:
            return pickle.load(f)


if __name__ == "__main__":
    clf = IssueClassifier()
    clf.train(verbose=True)
    result = clf.predict("Server keeps crashing under load", cpu=88, memory=92, errors=14)
    print(result)
