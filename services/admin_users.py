"""Admin Users overview, session-aware detail inspection, and CSV-injection-safe export."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta

from sqlalchemy import func, or_

from models import Attempt, ErrorEntry, Exam, LoginEvent, Question, User, UserSession, db, utcnow
from services.sessions import ACTIVE_WEEK_DAYS, SESSION_ABSOLUTE_LIFETIME_DAYS, is_user_online


def csv_safe_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection by prefixing =, +, -, @, tab, CR with apostrophe."""
    s = "" if value is None else str(value)
    if s and (s[0] in {"=", "+", "-", "@", "\t", "\r"}):
        return "'" + s
    return s


def _pct(score: float | None, max_score: float | None) -> float | None:
    ms = float(max_score or 0.0)
    if ms <= 0:
        return None
    return round((float(score or 0.0) / ms) * 100.0, 1)


def _user_overview_rows(storage_quota_bytes: int, now: datetime | None = None) -> tuple[list[dict], dict]:
    ts = now or utcnow()
    users = User.query.order_by(User.created_at.asc(), User.id.asc()).all()
    abs_cutoff = ts - timedelta(days=SESSION_ABSOLUTE_LIFETIME_DAYS)

    # Active session count per user
    sess_counts: dict[int, int] = dict(
        db.session.query(UserSession.user_id, func.count(UserSession.id))
        .filter(UserSession.ended_at.is_(None), UserSession.created_at > abs_cutoff)
        .group_by(UserSession.user_id)
        .all()
    )

    # All attempts grouped per user
    all_attempts = Attempt.query.all()
    attempts_by_user: dict[int, list[Attempt]] = {}
    for att in all_attempts:
        attempts_by_user.setdefault(att.user_id, []).append(att)

    # Non-deleted exam titles
    exam_titles: dict[int, str] = {
        eid: title for eid, title in db.session.query(Exam.id, Exam.title).filter(Exam.deleted_at.is_(None)).all()
    }
    deleted_exam_titles: dict[int, str] = {
        eid: title for eid, title in db.session.query(Exam.id, Exam.title).filter(Exam.deleted_at.isnot(None)).all()
    }

    rows: list[dict] = []
    online_now = 0
    active_week = 0
    disabled_count = 0
    week_cutoff = ts - timedelta(days=ACTIVE_WEEK_DAYS)

    for u in users:
        u_attempts = attempts_by_user.get(u.id, [])
        distinct_exams = {a.exam_id for a in u_attempts}
        submitted = [a for a in u_attempts if a.status == "submitted"]

        last_att = None
        last_att_dt = None
        for a in u_attempts:
            cand = a.submitted_at or a.started_at
            if cand and (last_att_dt is None or cand > last_att_dt):
                last_att_dt = cand
                last_att = a

        last_test = None
        if last_att and last_att_dt:
            title = exam_titles.get(last_att.exam_id) or deleted_exam_titles.get(last_att.exam_id) or "Untitled Test"
            last_test = {"title": title, "at": last_att_dt.isoformat()}

        online = is_user_online(u, now=ts)
        if online:
            online_now += 1
        if u.active and (
            (u.last_seen_at and u.last_seen_at >= week_cutoff)
            or (u.last_login_at and u.last_login_at >= week_cutoff)
        ):
            active_week += 1
        if not u.active:
            disabled_count += 1

        storage_bytes = int(u.storage_bytes or 0)
        rows.append(
            {
                "id": u.id,
                "username": u.username,
                "role": "admin" if u.is_admin else "user",
                "is_admin": bool(u.is_admin),
                "active": bool(u.active),
                "is_active": bool(u.active),
                "must_change_password": bool(u.must_change_password),
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
                "online": online,
                "active_session_count": int(sess_counts.get(u.id, 0)),
                "tests_taken": len(distinct_exams),
                "attempts_submitted": len(submitted),
                "last_test": last_test,
                "storage_used_mb": round(storage_bytes / (1024 * 1024), 2),
                "storage_bytes": storage_bytes,
                "storage_limit_bytes": int(storage_quota_bytes),
            }
        )

    summary = {
        "total_users": len(rows),
        "online_now": online_now,
        "active_this_week": active_week,
        "disabled": disabled_count,
    }
    return rows, summary


def build_users_overview(
    storage_quota_bytes: int,
    search: str = "",
    status: str = "",
    sort: str = "",
    now: datetime | None = None,
) -> dict:
    """Return summary metrics + filtered/sorted user overview rows (never includes password fields)."""
    rows, summary = _user_overview_rows(storage_quota_bytes, now=now)

    q = (search or "").strip().lower()
    if q:
        rows = [r for r in rows if q in r["username"].lower()]

    st = (status or "").strip().lower()
    if st == "online":
        rows = [r for r in rows if r["online"]]
    elif st == "active":
        rows = [r for r in rows if r["active"]]
    elif st == "disabled":
        rows = [r for r in rows if not r["active"]]
    elif st == "admin":
        rows = [r for r in rows if r["is_admin"]]

    sk = (sort or "").strip().lower()
    if sk in {"last_seen", "last_seen_desc"}:
        rows.sort(key=lambda r: (r["online"], r["last_seen_at"] or "", r["created_at"] or ""), reverse=True)
    elif sk in {"last_login", "last_login_desc"}:
        rows.sort(key=lambda r: (r["last_login_at"] or "", r["created_at"] or ""), reverse=True)
    elif sk in {"username", "username_asc"}:
        rows.sort(key=lambda r: r["username"].lower())
    elif sk in {"tests", "tests_taken", "tests_desc"}:
        rows.sort(key=lambda r: (r["tests_taken"], r["attempts_submitted"]), reverse=True)
    elif sk in {"storage", "storage_desc"}:
        rows.sort(key=lambda r: r["storage_bytes"], reverse=True)
    elif sk == "created_desc":
        rows.sort(key=lambda r: (r["created_at"] or "", r["id"]), reverse=True)
    else:
        rows.sort(key=lambda r: (r["online"], r["last_seen_at"] or "", r["created_at"] or ""), reverse=True)

    return {"summary": summary, "users": rows}


def build_user_detail(
    user: User,
    current_sid_hash: str | None,
    storage_quota_bytes: int,
    now: datetime | None = None,
) -> dict:
    """Build detailed user telemetry for Admin drawer (NO questions, options, answers, notes, or passwords)."""
    ts = now or utcnow()
    rows, _ = _user_overview_rows(storage_quota_bytes, now=ts)
    user_summary = next((r for r in rows if r["id"] == user.id), None)

    sessions = (
        UserSession.query.filter_by(user_id=user.id)
        .order_by(UserSession.created_at.desc(), UserSession.id.desc())
        .all()
    )

    login_events = (
        LoginEvent.query.filter(
            or_(LoginEvent.user_id == user.id, LoginEvent.username_tried == user.username)
        )
        .order_by(LoginEvent.at.desc(), LoginEvent.id.desc())
        .limit(20)
        .all()
    )

    exams = (
        Exam.query.filter(Exam.user_id == user.id, Exam.deleted_at.is_(None))
        .order_by(Exam.created_at.desc(), Exam.id.desc())
        .all()
    )
    exam_map = {ex.id: ex for ex in exams}

    q_counts: dict[int, int] = dict(
        db.session.query(Question.exam_id, func.count(Question.id))
        .filter(Question.exam_id.in_(list(exam_map.keys()) or [-1]), Question.deleted_at.is_(None))
        .group_by(Question.exam_id)
        .all()
    )

    attempts = (
        Attempt.query.filter_by(user_id=user.id)
        .order_by(Attempt.started_at.desc(), Attempt.id.desc())
        .all()
    )
    attempts_by_exam: dict[int, list[Attempt]] = {}
    for a in attempts:
        attempts_by_exam.setdefault(a.exam_id, []).append(a)

    tests_out: list[dict] = []
    for ex in exams:
        ex_atts = attempts_by_exam.get(ex.id, [])
        submitted = [a for a in ex_atts if a.status == "submitted"]
        pcts = [_pct(a.score, a.max_score) for a in submitted]
        valid_pcts = [p for p in pcts if p is not None]
        submitted_sorted = sorted(submitted, key=lambda a: (a.submitted_at or a.started_at), reverse=True)
        latest_sub = submitted_sorted[0] if submitted_sorted else None
        latest_any = ex_atts[0] if ex_atts else None
        last_dt = (latest_sub.submitted_at or latest_sub.started_at) if latest_sub else (latest_any.started_at if latest_any else None)
        tests_out.append(
            {
                "exam_id": ex.id,
                "title": ex.title,
                "type": ex.type,
                "question_count": int(q_counts.get(ex.id, 0)),
                "attempts": len(submitted),
                "best_percent": max(valid_pcts) if valid_pcts else None,
                "last_percent": _pct(latest_sub.score, latest_sub.max_score) if latest_sub else None,
                "last_attempt_at": last_dt.isoformat() if last_dt else None,
                "in_progress": any(a.status == "in_progress" for a in ex_atts),
            }
        )

    attempts_sorted = sorted(attempts, key=lambda a: (a.submitted_at or a.started_at), reverse=True)
    attempts_out: list[dict] = []
    for a in attempts_sorted:
        ex = exam_map.get(a.exam_id) or db.session.get(Exam, a.exam_id)
        attempts_out.append(
            {
                "id": a.id,
                "exam_id": a.exam_id,
                "exam_title": ex.title if ex else "Untitled Test",
                "started_at": a.started_at.isoformat() if a.started_at else None,
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
                "status": a.status,
                "score": round(float(a.score or 0.0), 2),
                "max_score": round(float(a.max_score or 0.0), 2),
                "percent": _pct(a.score, a.max_score) if a.status == "submitted" else None,
                "time_spent_sec": int(a.time_spent_sec or 0),
                "retry": bool(a.is_retry),
            }
        )

    err_rows = (
        db.session.query(ErrorEntry.status, func.count(ErrorEntry.id))
        .filter(ErrorEntry.user_id == user.id)
        .group_by(ErrorEntry.status)
        .all()
    )
    err_map = {"Unresolved": 0, "Revised": 0, "Mastered": 0}
    for st, cnt in err_rows:
        err_map[str(st)] = int(cnt or 0)
    err_map["total"] = sum(err_map.values())

    return {
        "user": user_summary,
        "sessions": [s.to_dict(current_sid_hash=current_sid_hash, now=ts) for s in sessions],
        "login_events": [ev.to_dict() for ev in login_events],
        "tests": tests_out,
        "attempts": attempts_out,
        "error_counts": err_map,
    }


def generate_users_csv(storage_quota_bytes: int, now: datetime | None = None) -> str:
    """Return CSV-injection-safe export of users (no passwords, no emails)."""
    rows, _ = _user_overview_rows(storage_quota_bytes, now=now)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["username", "role", "status", "created", "last login", "last seen", "tests taken", "attempts", "storage"]
    )
    for r in rows:
        status_label = "Active" if r["active"] else "Disabled"
        writer.writerow(
            [
                csv_safe_cell(r["username"]),
                csv_safe_cell(r["role"]),
                csv_safe_cell(status_label),
                csv_safe_cell(r["created_at"] or ""),
                csv_safe_cell(r["last_login_at"] or ""),
                csv_safe_cell(r["last_seen_at"] or ""),
                csv_safe_cell(r["tests_taken"]),
                csv_safe_cell(r["attempts_submitted"]),
                csv_safe_cell(f"{r['storage_used_mb']:.2f} MB"),
            ]
        )
    return buf.getvalue()

