"""Shared helper functions for ExamForge routes."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, jsonify, request, session
from flask_login import current_user, login_required

from models import Attempt, AuthRateLimit, ErrorEntry, Question, Setting, User, db, utcnow
from services.admin_pin import ADMIN_UNLOCK_COOKIE, get_stored_pin_hash, get_unlock_state
from services.analytics import compute_next_review_at, get_zone, to_local_date
from services.error_entries import response_has_attempt
from services.grading import (
    OPEN_QUESTION_TYPES,
    TYPED_QUESTION_TYPES,
    evaluate_question_response,
    get_question_accepted_answers,
    resolve_question_marks,
)

APP_VERSION = "2.10.0"
DURATION_MAP = {"1h": 60, "2h": 120, "3h": 180}
DEV_SECRET_PLACEHOLDER = "dev-examforge-secret-change-in-prod"
GRACE_PERIOD_SEC = 10


def _db_rate_limit_check(bucket_key: str, max_per_min: int = 5) -> tuple[bool, str | None]:
    now = utcnow()
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if not row:
        row = AuthRateLimit(bucket_key=bucket_key, attempts_json="[]", failures=0)
        db.session.add(row)
        db.session.commit()

    if row.locked_until and row.locked_until > now:
        mins = max(1, int((row.locked_until - now).total_seconds() // 60) + 1)
        return False, f"Too many failed attempts. Please wait {mins} minute(s) and try again."

    try:
        stamps = [datetime.fromisoformat(s) for s in json.loads(row.attempts_json or "[]")]
    except Exception:
        stamps = []
    cutoff = now - timedelta(minutes=1)
    recent = [t for t in stamps if t > cutoff]
    if len(recent) >= max_per_min:
        return False, "Too many attempts. Please wait 1 minute and try again."

    recent.append(now)
    row.attempts_json = json.dumps([t.isoformat() for t in recent])
    db.session.commit()
    return True, None


def _db_rate_limit_record_failure(bucket_key: str) -> None:
    now = utcnow()
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if not row:
        row = AuthRateLimit(bucket_key=bucket_key, attempts_json="[]", failures=1)
        db.session.add(row)
    else:
        row.failures = (row.failures or 0) + 1
        if row.failures >= 10:
            row.locked_until = now + timedelta(minutes=10)
    db.session.commit()


def _db_rate_limit_reset(bucket_key: str) -> None:
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if row:
        row.failures = 0
        row.locked_until = None
        db.session.commit()


def _is_answer_correct(
    question: Question,
    chosen: str | None,
    override_correct: bool | None = None,
    partial_blanks: bool = False,
) -> bool | None:
    return evaluate_question_response(
        question,
        chosen,
        override_correct=override_correct,
        partial_blanks=partial_blanks,
    ).is_correct


def _question_has_key(question: Question | None) -> bool:
    if not question:
        return False
    qtype = question.question_type or ""
    if qtype in OPEN_QUESTION_TYPES:
        return bool(question.model_answer or question.rubric)
    if question.correct_option:
        return True
    if qtype in TYPED_QUESTION_TYPES:
        return bool(get_question_accepted_answers(question))
    return False


def score_attempt_responses(attempt: Attempt) -> tuple[float, bool]:
    """Score each response using its own question/exam marks and grading rules."""
    total_score = 0.0
    max_score = 0.0
    has_key = False
    partial_blanks = False
    if attempt.user_id:
        user_settings = Setting.get_all_dict(attempt.user_id)
        partial_blanks = str(user_settings.get("partial_blanks", "false")).lower() == "true"

    for resp in attempt.responses:
        q = resp.question
        if not q or q.deleted_at is not None:
            resp.is_correct = None
            continue
        q_exam = q.exam or attempt.exam
        mc, mn = resolve_question_marks(q, q_exam)
        max_score += mc
        qtype = q.question_type or "single_correct"

        if qtype in OPEN_QUESTION_TYPES:
            has_key = has_key or bool(q.model_answer or q.rubric)
            if resp.override_correct is not None:
                resp.review_status = "done"
                resp.is_correct = bool(resp.override_correct)
                awarded = mc if resp.is_correct else 0.0
                resp.marks_awarded = awarded
                total_score += awarded
            elif resp.review_status == "done" and resp.marks_awarded is not None:
                awarded = round(min(mc, max(0.0, float(resp.marks_awarded))), 4)
                resp.marks_awarded = awarded
                resp.is_correct = (awarded >= (0.6 * mc)) if mc > 0 else True
                total_score += awarded
            else:
                if (resp.review_status or "na") == "na":
                    resp.review_status = "pending"
                resp.is_correct = None
            continue

        if not _question_has_key(q) and resp.override_correct is None:
            resp.is_correct = None
            continue
        has_key = True
        grade = evaluate_question_response(
            q,
            resp.chosen_option,
            override_correct=resp.override_correct,
            partial_blanks=partial_blanks,
        )
        resp.is_correct = grade.is_correct
        if grade.is_correct is True:
            total_score += mc * grade.fraction_awarded
        elif grade.is_correct is False:
            if grade.fraction_awarded > 0:
                total_score += mc * grade.fraction_awarded
            else:
                total_score -= mn

    attempt.score = round(total_score, 2)
    attempt.max_score = round(max_score, 2)
    return attempt.score, has_key


def sync_error_entries_for_attempt(attempt: Attempt, is_rescore: bool = False) -> None:
    """Upsert ErrorEntry (one row per user+question) or update retry mastery."""
    if attempt.is_retry and is_rescore:
        return

    for resp in attempt.responses:
        q = resp.question
        if not q:
            continue
        qtype = q.question_type or "single_correct"
        if qtype in OPEN_QUESTION_TYPES:
            if (resp.review_status or "pending") != "done" and resp.override_correct is None:
                continue
        elif not _question_has_key(q) and resp.override_correct is None:
            continue

        attempted = response_has_attempt(resp)

        if attempt.is_retry:
            entry = ErrorEntry.query.filter_by(user_id=attempt.user_id, question_id=q.id).first()
            if entry and attempted:
                entry.times_retried += 1
                entry.last_attempt_id = attempt.id
                if resp.is_correct is True:
                    if entry.status == "Unresolved":
                        entry.status = "Revised"
                    elif entry.status == "Revised" and entry.times_retried >= 2:
                        entry.status = "Mastered"
                    entry.next_review_at = compute_next_review_at(entry.times_retried)
                else:
                    entry.status = "Unresolved"
                    entry.next_review_at = compute_next_review_at(0)
            continue

        existing = ErrorEntry.query.filter_by(user_id=attempt.user_id, question_id=q.id).first()
        if resp.is_correct is True or not attempted:
            # Remove entry created from this attempt on rescore if now correct or skipped/unsolved
            if is_rescore and existing and existing.attempt_id == attempt.id:
                db.session.delete(existing)
            continue

        if resp.is_correct is False and attempted:
            q_exam = q.exam or attempt.exam
            if existing:
                if not is_rescore and existing.last_attempt_id != attempt.id:
                    existing.miss_count = (existing.miss_count or 1) + 1
                    existing.last_attempt_id = attempt.id
                    existing.status = "Unresolved"
                    existing.next_review_at = compute_next_review_at(0)
            else:
                db.session.add(
                    ErrorEntry(
                        user_id=attempt.user_id,
                        question_id=q.id,
                        attempt_id=attempt.id,
                        last_attempt_id=attempt.id,
                        miss_count=1,
                        first_missed_at=utcnow(),
                        exam_type=q_exam.type,
                        status="Unresolved",
                        next_review_at=compute_next_review_at(0),
                        times_retried=0,
                    )
                )


def _finalize_attempt_obj(attempt: Attempt, submitted_at: datetime | None = None) -> None:
    attempt.status = "submitted"
    attempt.submitted_at = submitted_at or utcnow()
    attempt.remaining_sec = 0
    u_row = db.session.get(User, attempt.user_id) if attempt.user_id else None
    u_tz = u_row.timezone if u_row else None
    attempt.local_date = to_local_date(attempt.submitted_at, get_zone(u_tz))
    score_attempt_responses(attempt)
    sync_error_entries_for_attempt(attempt, is_rescore=False)


def finalize_expired_attempts(user_id: int | None = None) -> int:
    now = utcnow()
    query = Attempt.query.filter(
        Attempt.status == "in_progress",
        Attempt.ends_at.isnot(None),
        Attempt.ends_at <= now,
    )
    if user_id is not None:
        query = query.filter(Attempt.user_id == user_id)
    expired = query.all()
    for att in expired:
        _finalize_attempt_obj(att, submitted_at=att.ends_at or now)
    if expired:
        db.session.commit()
    return len(expired)


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            return jsonify({"error": "Only the administrator can perform this action."}), 403
        return fn(*args, **kwargs)
    return wrapper


def admin_pin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            return jsonify({"error": "Only the administrator can perform this action."}), 403
        raw_tok = request.cookies.get(ADMIN_UNLOCK_COOKIE)
        st = get_unlock_state(current_user.id, raw_tok, slide=True)
        if not st["unlocked"]:
            pin_set = bool(get_stored_pin_hash())
            return jsonify({
                "code": "admin_locked",
                "error": "Admin PIN unlock required.",
                "pin_set": pin_set,
            }), 423
        return fn(*args, **kwargs)
    return wrapper


def _get_or_init_invite_code(app: Flask) -> str:
    row = Setting.query.filter_by(user_id=None, key="invite_code").first()
    if row and row.value:
        return row.value
    env_code = (app.config.get("INVITE_CODE") or "").strip()
    if env_code:
        Setting.set_many(None, {"invite_code": env_code})
        return env_code
    generated = f"EF-{secrets.token_urlsafe(6).upper()}"
    Setting.set_many(None, {"invite_code": generated})
    app.logger.warning("INVITE_CODE not set; generated initial invite code: %s", generated)
    return generated


def _get_csrf_token() -> str:
    tok = session.get("csrf_token")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["csrf_token"] = tok
    return tok


