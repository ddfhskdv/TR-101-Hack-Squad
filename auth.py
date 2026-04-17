"""
auth.py
User registration, login, password hashing, and session management.
Sessions expire after SESSION_TIMEOUT_SECONDS (default 3600 = 1 hour).
"""

import json
import hashlib
import os
import re
from pathlib import Path
from datetime import datetime, timedelta

USERS_FILE            = Path(__file__).parent / "users.json"
SESSION_TIMEOUT_SECS  = int(os.getenv("SESSION_TIMEOUT_SECS", "3600"))

ADMIN_EMAIL    = os.getenv("ADMIN_EMAIL",    "admin@smartissue.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@1234")


# ── Helpers ───────────────────────────────────────────────────────────────────
def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def _load_users() -> dict:
    if not USERS_FILE.exists():
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)


def _save_users(users: dict):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[\w\.-]+@[\w\.-]+\.\w{2,}$", email))


def is_strong_password(password: str) -> bool:
    """At least 6 chars, 1 uppercase, 1 digit."""
    return (
        len(password) >= 6
        and any(c.isupper() for c in password)
        and any(c.isdigit() for c in password)
    )


# ── Register ──────────────────────────────────────────────────────────────────
def register_user(email: str, password: str, name: str) -> tuple[bool, str]:
    email = email.strip().lower()
    if not is_valid_email(email):
        return False, "Invalid email format."
    if not name.strip():
        return False, "Name cannot be empty."
    if not is_strong_password(password):
        return False, "Password must be 6+ chars with 1 uppercase and 1 digit."
    if email == ADMIN_EMAIL.strip().lower():
        return False, "This email is reserved."

    users = _load_users()
    if email in users:
        return False, "An account with this email already exists."

    users[email] = {
        "name":     name.strip(),
        "email":    email,
        "password": _hash(password),
        "role":     "user",
    }
    _save_users(users)
    return True, "Account created successfully! Please log in."


# ── Login ─────────────────────────────────────────────────────────────────────
def login_user(email: str, password: str) -> tuple[bool, str, dict | None]:
    """Returns (success, message, user_dict | None)."""
    email = email.strip().lower()

    if email == ADMIN_EMAIL.strip().lower():
        if _hash(password) == _hash(ADMIN_PASSWORD):
            return True, "Welcome, Admin!", {"name": "Admin", "email": email, "role": "admin"}
        return False, "Incorrect admin password.", None

    users = _load_users()
    if email not in users:
        return False, "No account found with this email.", None
    if users[email]["password"] != _hash(password):
        return False, "Incorrect password.", None

    u = users[email]
    return True, f"Welcome back, {u['name']}!", {
        "name": u["name"], "email": u["email"], "role": u["role"]
    }


# ── Session helpers ───────────────────────────────────────────────────────────
def init_session(st, user: dict):
    """Store user + login timestamp in session state."""
    st.session_state["logged_in"]  = True
    st.session_state["user"]       = user
    st.session_state["role"]       = user["role"]
    st.session_state["login_time"] = datetime.now().isoformat()


def is_session_valid(st) -> bool:
    """Return False if session is missing or older than SESSION_TIMEOUT_SECS."""
    if not st.session_state.get("logged_in"):
        return False
    login_time_str = st.session_state.get("login_time")
    if not login_time_str:
        return False
    elapsed = (datetime.now() - datetime.fromisoformat(login_time_str)).total_seconds()
    return elapsed < SESSION_TIMEOUT_SECS


def session_remaining(st) -> int:
    """Return seconds remaining in session (0 if expired/missing)."""
    login_time_str = st.session_state.get("login_time")
    if not login_time_str:
        return 0
    elapsed = (datetime.now() - datetime.fromisoformat(login_time_str)).total_seconds()
    return max(0, int(SESSION_TIMEOUT_SECS - elapsed))


def logout(st):
    """Clear all auth-related session keys."""
    for key in ["user", "logged_in", "role", "login_time", "history", "classifier"]:
        st.session_state.pop(key, None)
