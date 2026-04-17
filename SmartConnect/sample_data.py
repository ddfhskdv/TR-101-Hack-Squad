"""
sample_data.py
Generates a synthetic dataset of IT support issues for training the classifier.
"""

import pandas as pd
import numpy as np
import random

COMPLAINTS = {
    "Network": [
        "Cannot connect to the internet", "WiFi keeps disconnecting",
        "VPN connection fails repeatedly", "Network latency is extremely high",
        "DNS resolution is failing", "Packet loss detected on network",
        "Unable to reach external servers", "Network timeout errors occurring",
        "Firewall blocking legitimate traffic", "Slow network speeds all day",
        "Network switch port showing errors", "Intermittent connection drops every hour",
        "Remote desktop connection timing out", "VLAN misconfiguration causing outage",
        "Bandwidth throttling detected on uplink",
    ],
    "Login": [
        "Cannot login to my account", "Password reset not working",
        "Authentication token expired", "Two-factor auth is broken",
        "Account locked after failed attempts", "SSO login keeps failing",
        "Session expires too quickly", "Invalid credentials error on correct password",
        "OAuth redirect loop detected", "User account not found in directory",
        "LDAP authentication service unreachable", "Biometric login not recognized",
        "Smart card reader not accepting credentials", "Active Directory sync failing",
        "Login page returns blank screen after submit",
    ],
    "Server": [
        "Server is completely down", "Database connection refused",
        "API endpoint returning 500 errors", "Service crashed unexpectedly",
        "Deployment failed on production", "Container keeps restarting",
        "Out of disk space on server", "Server not responding to requests",
        "Microservice health check failing", "Load balancer not routing traffic",
        "Kubernetes pod stuck in CrashLoopBackOff", "Redis cache server unreachable",
        "Nginx reverse proxy returning 502 bad gateway", "SSL certificate expired on server",
        "Cron job failed to execute scheduled task",
    ],
    "Performance": [
        "Application is extremely slow", "Page load takes over 30 seconds",
        "High CPU usage causing freezes", "Memory leak in the application",
        "Database queries timing out", "Response time degraded significantly",
        "System running out of memory", "Background jobs consuming all resources",
        "Cache miss rate is very high", "Thread pool exhausted under load",
        "Garbage collection pauses causing latency spikes", "Elasticsearch indexing falling behind",
        "API response time increased by 10x after deploy", "Connection pool exhausted under peak load",
        "Slow file I/O causing application stalls",
    ],
    "Hardware": [
        "Laptop screen flickering constantly", "Keyboard keys not responding",
        "Hard drive making clicking sounds", "Printer not detected by computer",
        "Monitor showing color distortion", "USB ports not recognizing devices",
        "Battery draining extremely fast", "Computer overheating and shutting down",
        "External hard drive not mounting", "Webcam not working in video calls",
        "Mouse cursor jumping randomly", "Docking station not charging laptop",
        "RAM slot causing boot failures", "GPU fan making loud noise",
        "Power button unresponsive on workstation",
    ],
}

SEVERITY_RULES = {
    "Network":     {"cpu": (30, 65),  "memory": (30, 65),  "errors": (1, 6)},
    "Login":       {"cpu": (10, 40),  "memory": (20, 50),  "errors": (1, 8)},
    "Server":      {"cpu": (60, 95),  "memory": (60, 95),  "errors": (5, 20)},
    "Performance": {"cpu": (70, 99),  "memory": (70, 99),  "errors": (3, 15)},
    "Hardware":    {"cpu": (20, 70),  "memory": (20, 60),  "errors": (1, 10)},
}

def assign_severity(cpu, memory, errors):
    score = (cpu / 100) * 0.4 + (memory / 100) * 0.3 + min(errors / 20, 1) * 0.3
    if score >= 0.75:   return "Critical"
    elif score >= 0.55: return "High"
    elif score >= 0.35: return "Medium"
    else:               return "Low"

def generate_dataset(n=500, seed=42):
    random.seed(seed)
    np.random.seed(seed)
    rows = []
    issue_types = list(COMPLAINTS.keys())

    for _ in range(n):
        itype = random.choice(issue_types)
        rules = SEVERITY_RULES[itype]
        cpu    = int(np.random.randint(*rules["cpu"]))
        memory = int(np.random.randint(*rules["memory"]))
        errors = int(np.random.randint(*rules["errors"]))
        text   = random.choice(COMPLAINTS[itype])
        severity = assign_severity(cpu, memory, errors)
        rows.append({
            "complaint":    text,
            "cpu_usage":    cpu,
            "memory_usage": memory,
            "error_count":  errors,
            "issue_type":   itype,
            "severity":     severity,
        })

    return pd.DataFrame(rows)

if __name__ == "__main__":
    df = generate_dataset()
    df.to_csv("issues.csv", index=False)
    print(f"Generated {len(df)} records.")
    print(df["issue_type"].value_counts())
    print(df["severity"].value_counts())
