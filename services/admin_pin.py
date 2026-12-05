"""Admin PIN hashing, brute-force lockout, sliding unlock tokens, and audit helpers."""

from __future__ import annotations

import hashlib
import math
import secrets
from datetime import datetime, timedelta

import bcrypt
from flask import Response, current_app, has_app_context, request
from sqlalchemy import func

from models import (
    AdminAudit,
    AdminPinAttempt,
    AdminUnlock,
    Setting,
    User,
    db,
    utcnow,
)

ADMIN_PIN_SETTING_KEY = "admin_pin_hash"
ADMIN_UNLOCK_COOKIE = "ef_admin_unlock"
IDLE_TIMEOUT_SEC = 15 * 60
MAX_LIFETIME_SEC = 60 * 60
MAX_FAILURES_BEFORE_LOCK = 5
BASE_LOCKOUT_MIN = 15
MAX_LOCKOUT_MIN = 24 * 60
BCRYPT_COST = 12
PIN_BLOCKLIST = frozenset({"0000", "1111", "1234", "4321"})

# Precomputed bcrypt hash (cost 12) used solely for timing equalization when no hash/unlock applies.
_DUMMY_PIN_HASH = bcrypt.hashpw(b"__examforge_timing_pad__", bcrypt.gensalt(rounds=BCRYPT_COST))


def _current_utc(now: datetime | None = None) -> datetime:
    return now if now is not None else utcnow()


def compute_ip_hash(ip_addr: str | None = None) -> str:
    """Return SHA-256 digest of IP combined with a server secret pepper."""
    if ip_addr is None:
        ip_addr = (request.remote_addr if request else "") or "local"
    pepper = "examforge-default-pepper"
    if has_app_context():
        pepper = str(current_app.config.get("ADMIN_PIN_PEPPER") or current_app.config.get("SECRET_KEY") or pepper)
    raw = f"{pepper}:{ip_addr}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def hash_pin(pin: str) -> str:
    """Hash Admin PIN using bcrypt with cost >= 12."""
    return bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_COST)).decode("utf-8")


def verify_pin_constant_time(pin: str, stored_hash: str | None) -> bool:
    """Always run a real bcrypt cost-12 check to equalize response timing."""
    candidate = (pin or "").encode("utf-8")
    target = stored_hash.encode("utf-8") if stored_hash else _DUMMY_PIN_HASH
    try:
        matched = bcrypt.checkpw(candidate, target)
    except Exception:
        bcrypt.checkpw(candidate, _DUMMY_PIN_HASH)
        return False
    return bool(stored_hash and matched)


def validate_pin_rules(pin: str, usernames: list[str] | None = None) -> tuple[bool, str | None]:
    """Validate Admin PIN rules: 4..12 non-whitespace chars, rejecting tiny blocklist and usernames."""
    if not isinstance(pin, str) or any(ch.isspace() for ch in pin):
        return False, "PIN must be 4 to 12 characters with no spaces."
    if len(pin) < 4 or len(pin) > 12:
        return False, "PIN must be between 4 and 12 characters."
    low = pin.lower()
    if low in PIN_BLOCKLIST:
        return False, "That PIN is too easy to guess. Please choose a stronger PIN (6+ digits recommended)."
    blocked_names = {u.strip().lower() for u in (usernames or []) if u and u.strip()}
    if not blocked_names:
        try:
            blocked_names = {u.username.strip().lower() for u in User.query.filter_by(is_admin=True).all()}
            if has_app_context() and current_app.config.get("ADMIN_USERNAME"):
                blocked_names.add(str(current_app.config["ADMIN_USERNAME"]).strip().lower())
        except Exception:
            pass
    if low in blocked_names:
        return False, "PIN cannot match an admin username."
    return True, None


def get_stored_pin_hash() -> str | None:
    """Return global bcrypt hash from settings (user_id IS NULL), or None if unset."""
    row = Setting.query.filter_by(user_id=None, key=ADMIN_PIN_SETTING_KEY).first()
    if row and row.value and row.value.strip():
        return row.value.strip()
    return None


def set_stored_pin_hash(pin_hash: str) -> None:
    """Persist global admin_pin_hash setting row."""
    Setting.set_many(None, {ADMIN_PIN_SETTING_KEY: pin_hash})


def clear_stored_pin_hash() -> None:
    """Delete global admin_pin_hash setting row cleanly."""
    Setting.query.filter_by(user_id=None, key=ADMIN_PIN_SETTING_KEY).delete(synchronize_session=False)
    db.session.commit()


def reset_all_pin_attempts() -> None:
    """Clear lockout counters via privileged console access."""
    AdminPinAttempt.query.delete(synchronize_session=False)
    db.session.commit()


def record_admin_audit(
    user_id: int | None,
    action: str,
    ip_hash: str,
    ok: bool,
    now: datetime | None = None,
    target_user_id: int | None = None,
    target_username: str | None = None,
) -> None:
    """Append security audit record for admin PIN lifecycle and admin user-view/mutation actions."""
    ts = _current_utc(now)
    db.session.add(
        AdminAudit(
            user_id=user_id,
            target_user_id=target_user_id,
            target_username=(str(target_username)[:80] if target_username else None),
            action=str(action)[:64],
            ip_hash=str(ip_hash)[:64],
            ok=bool(ok),
            at=ts,
        )
    )
    db.session.commit()


def format_mm_ss(total_seconds: int) -> str:
    sec = max(0, int(total_seconds))
    mins, rem = divmod(sec, 60)
    return f"{mins:02d}:{rem:02d}"


def _scope_failure_state(filter_expr, now: datetime) -> tuple[int, int]:
    """Return (consecutive_failures_since_last_ok, locked_remaining_sec) for one scope."""
    last_ok_at = (
        db.session.query(func.max(AdminPinAttempt.at))
        .filter(filter_expr, AdminPinAttempt.ok.is_(True))
        .scalar()
    )
    q = AdminPinAttempt.query.filter(filter_expr, AdminPinAttempt.ok.is_(False))
    if last_ok_at is not None:
        q = q.filter(AdminPinAttempt.at > last_ok_at)
    fails = q.order_by(AdminPinAttempt.at.desc(), AdminPinAttempt.id.desc()).all()
    count = len(fails)
    if count < MAX_FAILURES_BEFORE_LOCK:
        return count, 0
    latest_at = fails[0].at
    lock_min = min(BASE_LOCKOUT_MIN * (2 ** (count - MAX_FAILURES_BEFORE_LOCK)), MAX_LOCKOUT_MIN)
    locked_until = latest_at + timedelta(minutes=lock_min)
    if now >= locked_until:
        return count, 0
    rem = math.ceil((locked_until - now).total_seconds())
    return count, max(1, rem)


def get_lockout_state(user_id: int | None, ip_hash: str, now: datetime | None = None) -> dict[str, int]:
    """Evaluate brute-force lockout across BOTH user_id and ip_hash."""
    ts = _current_utc(now)
    max_fails = 0
    max_locked = 0
    if user_id is not None:
        u_fails, u_lock = _scope_failure_state(AdminPinAttempt.user_id == user_id, ts)
        max_fails = max(max_fails, u_fails)
        max_locked = max(max_locked, u_lock)
    if ip_hash:
        ip_fails, ip_lock = _scope_failure_state(AdminPinAttempt.ip_hash == ip_hash, ts)
        max_fails = max(max_fails, ip_fails)
        max_locked = max(max_locked, ip_lock)
    attempts_left = max(0, MAX_FAILURES_BEFORE_LOCK - max_fails) if max_fails < MAX_FAILURES_BEFORE_LOCK else 0
    return {
        "failures": max_fails,
        "locked_for": max_locked,
        "attempts_left": attempts_left,
    }


def record_pin_attempt(user_id: int | None, ip_hash: str, ok: bool, now: datetime | None = None) -> None:
    """Persist attempt row for per-user and per-IP rate limiting."""
    ts = _current_utc(now)
    db.session.add(
        AdminPinAttempt(
            user_id=user_id,
            ip_hash=str(ip_hash)[:64],
            ok=bool(ok),
            at=ts,
        )
    )
    db.session.commit()


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_unlock(user_id: int, now: datetime | None = None) -> str:
    """Create a fresh single-session unlock row for user_id and return the 32-byte URL-safe token."""
    ts = _current_utc(now)
    AdminUnlock.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    raw_token = secrets.token_urlsafe(32)
    db.session.add(
        AdminUnlock(
            user_id=user_id,
            token_hash=_hash_token(raw_token),
            created_at=ts,
            last_used_at=ts,
            expires_at=ts + timedelta(seconds=MAX_LIFETIME_SEC),
        )
    )
    db.session.commit()
    return raw_token


def get_unlock_state(
    user_id: int | None,
    raw_token: str | None,
    slide: bool = False,
    now: datetime | None = None,
) -> dict[str, object]:
    """Validate unlock token against user_id, sliding idle TTL, and absolute 60-min max TTL."""
    if not user_id or not raw_token:
        return {"unlocked": False, "unlock_expires_in": 0}
    ts = _current_utc(now)
    tok_hash = _hash_token(raw_token)
    row = AdminUnlock.query.filter_by(token_hash=tok_hash, user_id=user_id).first()
    if not row:
        return {"unlocked": False, "unlock_expires_in": 0}

    idle_deadline = row.last_used_at + timedelta(seconds=IDLE_TIMEOUT_SEC)
    abs_deadline = row.expires_at
    eff_deadline = min(idle_deadline, abs_deadline)
    if ts >= eff_deadline:
        db.session.delete(row)
        db.session.commit()
        return {"unlocked": False, "unlock_expires_in": 0}

    if slide:
        row.last_used_at = ts
        db.session.commit()
        eff_deadline = min(ts + timedelta(seconds=IDLE_TIMEOUT_SEC), abs_deadline)

    remaining = max(0, int((eff_deadline - ts).total_seconds()))
    return {"unlocked": True, "unlock_expires_in": remaining}


def revoke_unlock(user_id: int | None = None, all_users: bool = False) -> None:
    """Delete active unlock record(s)."""
    if all_users:
        AdminUnlock.query.delete(synchronize_session=False)
        db.session.commit()
    elif user_id is not None:
        AdminUnlock.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        db.session.commit()


def set_unlock_cookie(resp: Response, raw_token: str) -> None:
    """Set HttpOnly, Secure, SameSite=Strict ef_admin_unlock cookie."""
    resp.set_cookie(
        ADMIN_UNLOCK_COOKIE,
        raw_token,
        max_age=MAX_LIFETIME_SEC,
        httponly=True,
        secure=True,
        samesite="Strict",
        path="/",
    )


def clear_unlock_cookie(resp: Response) -> None:
    """Expire ef_admin_unlock cookie with matching security attributes."""
    resp.set_cookie(
        ADMIN_UNLOCK_COOKIE,
        "",
        max_age=0,
        expires=0,
        httponly=True,
        secure=True,
        samesite="Strict",
        path="/",
    )
