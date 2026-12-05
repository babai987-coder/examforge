"""Server-side user session lifecycle, UA parsing, online checks, and login_events tracking."""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta

from flask import current_app, request, session
from flask_login import current_user, logout_user

from models import LoginEvent, User, UserSession, db, utcnow

SESSION_COOKIE_SID_KEY = "ef_sid"
SESSION_REFRESH_THROTTLE_SEC = 60
SESSION_ABSOLUTE_LIFETIME_DAYS = 30
ONLINE_WINDOW_SEC = 5 * 60
ACTIVE_WEEK_DAYS = 7
LOGIN_EVENT_RETENTION_DAYS = 90
ENDED_SESSION_RETENTION_DAYS = 30

_BROWSER_RULES = (
    ("Edge", re.compile(r"Edg(?:e|A|iOS)?/", re.I)),
    ("Opera", re.compile(r"(?:OPR/|Opera/)", re.I)),
    ("Samsung Internet", re.compile(r"SamsungBrowser/", re.I)),
    ("Firefox", re.compile(r"(?:Firefox/|FxiOS/)", re.I)),
    ("Chrome", re.compile(r"(?:HeadlessChrome/|Chrome/|CriOS/)", re.I)),
    ("Safari", re.compile(r"Safari/", re.I)),
    ("curl", re.compile(r"curl/", re.I)),
    ("API Client", re.compile(r"(?:python-requests|python-urllib|Werkzeug|HTTPie)", re.I)),
)

_OS_RULES = (
    ("Android", re.compile(r"Android", re.I)),
    ("iPhone", re.compile(r"iPhone", re.I)),
    ("iPad", re.compile(r"iPad", re.I)),
    ("macOS", re.compile(r"(?:Macintosh|Mac OS X)", re.I)),
    ("Windows", re.compile(r"Windows", re.I)),
    ("ChromeOS", re.compile(r"CrOS", re.I)),
    ("Linux", re.compile(r"Linux", re.I)),
)


def _current_utc(now: datetime | None = None) -> datetime:
    return now if now is not None else utcnow()


def parse_device_label(user_agent: str | None) -> str:
    """Return a concise User-Agent summary <= 60 chars such as 'Chrome on Android'."""
    ua = str(user_agent or "").strip()
    if not ua:
        return "Unknown device"

    browser = "Browser"
    for name, pat in _BROWSER_RULES:
        if pat.search(ua):
            browser = name
            break

    os_name = None
    for name, pat in _OS_RULES:
        if pat.search(ua):
            os_name = name
            break

    if browser in {"curl", "API Client"} and not os_name:
        return browser[:60]
    label = f"{browser} on {os_name}" if os_name else browser
    return label[:60]


def hash_sid(raw_sid: str) -> str:
    return hashlib.sha256(str(raw_sid).encode("utf-8")).hexdigest()


def is_user_online(user: User, now: datetime | None = None) -> bool:
    """True when active and last_seen_at is within the 5-minute online window."""
    if not user or not user.active or not user.last_seen_at:
        return False
    ts = _current_utc(now)
    delta = (ts - user.last_seen_at).total_seconds()
    return 0 <= delta <= ONLINE_WINDOW_SEC


def create_user_session(
    user: User,
    ua: str | None = None,
    now: datetime | None = None,
    update_login_ts: bool = True,
) -> UserSession:
    """Create a user_sessions row, bind random sid to signed session, and update user timestamps."""
    ts = _current_utc(now)
    agent = ua if ua is not None else (request.headers.get("User-Agent") if request else "")
    raw_sid = secrets.token_urlsafe(32)
    sess_row = UserSession(
        user_id=user.id,
        sid_hash=hash_sid(raw_sid),
        created_at=ts,
        last_seen_at=ts,
        ended_at=None,
        ended_reason=None,
        device_label=parse_device_label(agent),
    )
    db.session.add(sess_row)
    user.last_seen_at = ts
    if update_login_ts:
        user.last_login_at = ts
    db.session.commit()
    session[SESSION_COOKIE_SID_KEY] = raw_sid
    return sess_row


def end_current_session(reason: str = "logout", now: datetime | None = None) -> None:
    """Mark the active request's user_sessions row ended and clear ef_sid from session."""
    raw_sid = session.pop(SESSION_COOKIE_SID_KEY, None)
    if not raw_sid:
        return
    ts = _current_utc(now)
    row = UserSession.query.filter_by(sid_hash=hash_sid(raw_sid)).first()
    if row and row.ended_at is None:
        row.ended_at = ts
        row.ended_reason = str(reason)[:40]
        db.session.commit()


def revoke_user_sessions(
    user_id: int,
    session_id: int | None = None,
    reason: str = "revoked",
    now: datetime | None = None,
) -> tuple[int, bool]:
    """Revoke one session or all active sessions for a user. Returns (count, hit_current)."""
    ts = _current_utc(now)
    raw_sid = session.get(SESSION_COOKIE_SID_KEY) if session else None
    cur_hash = hash_sid(raw_sid) if raw_sid else None
    q = UserSession.query.filter_by(user_id=user_id)
    if session_id is not None:
        q = q.filter_by(id=session_id)
    else:
        q = q.filter(UserSession.ended_at.is_(None))
    rows = q.all()
    count = 0
    hit_current = False
    for row in rows:
        if row.ended_at is None:
            row.ended_at = ts
            row.ended_reason = str(reason)[:40]
            count += 1
            if cur_hash and row.sid_hash == cur_hash:
                hit_current = True
    if count:
        db.session.commit()
    return count, hit_current


def record_login_event(
    user_id: int | None,
    username_tried: str,
    ok: bool,
    ip_hash: str,
    ua: str | None = None,
    now: datetime | None = None,
) -> LoginEvent:
    """Record login attempt in login_events (salted ip_hash + UA device_label; never passwords/raw IP)."""
    ts = _current_utc(now)
    agent = ua if ua is not None else (request.headers.get("User-Agent") if request else "")
    ev = LoginEvent(
        user_id=user_id,
        username_tried=str(username_tried or "").strip().lower()[:80],
        ok=bool(ok),
        at=ts,
        ip_hash=str(ip_hash or "")[:64],
        device_label=parse_device_label(agent),
    )
    db.session.add(ev)
    db.session.commit()
    return ev


def validate_and_touch_request_session(now: datetime | None = None) -> tuple[bool, str | None]:
    """Validate current_user session row, handle remember-me restores, and throttle last_seen_at (60s)."""
    if not current_user.is_authenticated:
        return True, None

    ts = _current_utc(now)
    if not current_user.active:
        end_current_session(reason="user_disabled", now=ts)
        logout_user()
        return False, "Account disabled. Please sign in again."

    raw_sid = session.get(SESSION_COOKIE_SID_KEY)
    if raw_sid:
        row = UserSession.query.filter_by(sid_hash=hash_sid(raw_sid)).first()
        if not row or row.user_id != current_user.id or row.ended_at is not None:
            session.pop(SESSION_COOKIE_SID_KEY, None)
            logout_user()
            return False, "Session ended or revoked. Please sign in again."
        if row.created_at and ts >= row.created_at + timedelta(days=SESSION_ABSOLUTE_LIFETIME_DAYS):
            row.ended_at = ts
            row.ended_reason = "expired"
            db.session.commit()
            session.pop(SESSION_COOKIE_SID_KEY, None)
            logout_user()
            return False, "Session expired. Please sign in again."
        elapsed = (ts - row.last_seen_at).total_seconds() if row.last_seen_at else SESSION_REFRESH_THROTTLE_SEC
        user_stale = (
            not current_user.last_seen_at
            or (ts - current_user.last_seen_at).total_seconds() >= SESSION_REFRESH_THROTTLE_SEC
        )
        if elapsed >= SESSION_REFRESH_THROTTLE_SEC or user_stale:
            if elapsed >= SESSION_REFRESH_THROTTLE_SEC:
                row.last_seen_at = ts
            current_user.last_seen_at = ts
            db.session.commit()
        return True, None

    # No ef_sid in signed session: remember-me cookie restore or pre-v2.8.0 legacy session cookie.
    remember_cookie = current_app.config.get("REMEMBER_COOKIE_NAME", "remember_token")
    has_remember = bool(request.cookies.get(remember_cookie))
    if has_remember or current_user.is_authenticated:
        create_user_session(current_user, now=ts, update_login_ts=False)
        return True, None
    return False, "Session invalid."


def cleanup_sessions_and_login_events(now: datetime | None = None) -> dict[str, int]:
    """Expire >30d open sessions, purge ended sessions >30d old, and purge login_events >90d old."""
    ts = _current_utc(now)
    cutoff_abs = ts - timedelta(days=SESSION_ABSOLUTE_LIFETIME_DAYS)
    cutoff_ended = ts - timedelta(days=ENDED_SESSION_RETENTION_DAYS)
    cutoff_events = ts - timedelta(days=LOGIN_EVENT_RETENTION_DAYS)

    expired_open = 0
    for row in UserSession.query.filter(
        UserSession.ended_at.is_(None),
        UserSession.created_at <= cutoff_abs,
    ).all():
        row.ended_at = ts
        row.ended_reason = "expired"
        expired_open += 1

    purged_sessions = UserSession.query.filter(
        UserSession.ended_at.isnot(None),
        UserSession.ended_at < cutoff_ended,
    ).delete(synchronize_session=False)

    purged_events = LoginEvent.query.filter(LoginEvent.at < cutoff_events).delete(synchronize_session=False)
    db.session.commit()
    return {
        "expired_sessions": expired_open,
        "purged_sessions": int(purged_sessions or 0),
        "purged_login_events": int(purged_events or 0),
    }

