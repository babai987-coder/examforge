"""Blueprint routes for ExamForge."""

from __future__ import annotations


import hmac
import os

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user

from models import (
    Attempt,
    ErrorEntry,
    Exam,
    Setting,
    User,
    db,
)
from schemas import (
    ChangePasswordSchema,
    LoginSchema,
    RegisterSchema,
)
from services.analytics import (
    get_zone,
)
from services.error_entries import apply_wrong_attempt_error_filter
from services.seed import seed_demo_for_user
from routes.helpers import (
    _db_rate_limit_check,
    _db_rate_limit_record_failure,
    _db_rate_limit_reset,
    _get_csrf_token,
    _get_or_init_invite_code,
)
from services.admin_pin import clear_unlock_cookie, compute_ip_hash, revoke_unlock
from services.sessions import create_user_session, end_current_session, record_login_event

bp = Blueprint('auth', __name__)


@bp.post("/api/auth/register")
def register():
    body = RegisterSchema.model_validate(request.get_json(silent=True) or {})
    uname = body.username.strip().lower()
    bucket = f"reg|{request.remote_addr or 'local'}|{uname}"
    ok, err_msg = _db_rate_limit_check(bucket)
    if not ok:
        return jsonify({"error": err_msg}), 429

    expected_code = _get_or_init_invite_code(current_app)
    if not hmac.compare_digest(body.invite_code.strip(), expected_code):
        _db_rate_limit_record_failure(bucket)
        return jsonify({"error": "That invite code is not valid. Ask your friend for the current invite code."}), 403

    if User.query.filter_by(username=uname).first():
        return jsonify({"error": "That username is already taken. Please pick another one."}), 409

    _db_rate_limit_reset(bucket)
    is_admin = uname == (current_app.config.get("ADMIN_USERNAME") or "admin").strip().lower()
    tz_name = str(get_zone(body.timezone))
    user = User(username=uname, is_admin=is_admin, active=True, timezone=tz_name)
    user.set_password(body.password)
    db.session.add(user)
    db.session.commit()

    seed_demo_for_user(user.id)
    login_user(user, remember=True)
    create_user_session(user, update_login_ts=True)
    return jsonify({"user": user.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]), "csrf_token": _get_csrf_token()}), 201

@bp.post("/api/auth/login")
def login():
    body = LoginSchema.model_validate(request.get_json(silent=True) or {})
    uname = body.username.strip().lower()
    ip_hash = compute_ip_hash()
    bucket = f"login|{request.remote_addr or 'local'}|{uname}"
    ok, err_msg = _db_rate_limit_check(bucket)
    if not ok:
        record_login_event(None, uname, False, ip_hash)
        return jsonify({"error": err_msg}), 429

    user = User.query.filter_by(username=uname).first()
    if not user or not user.check_password(body.password):
        _db_rate_limit_record_failure(bucket)
        record_login_event(user.id if user else None, uname, False, ip_hash)
        return jsonify({"error": "Incorrect username or password. Please try again."}), 401
    if not user.active:
        record_login_event(user.id, uname, False, ip_hash)
        return jsonify({"error": "This account has been disabled. Contact the administrator."}), 403

    _db_rate_limit_reset(bucket)
    if body.timezone:
        new_tz = str(get_zone(body.timezone))
        if new_tz != (user.timezone or "UTC"):
            user.timezone = new_tz
            db.session.commit()
            from services.review import recompute_user_attempt_local_dates

            recompute_user_attempt_local_dates(user.id, new_tz)
        else:
            user.timezone = new_tz
            db.session.commit()
    revoke_unlock(user_id=user.id)
    login_user(user, remember=True)
    create_user_session(user, update_login_ts=True)
    record_login_event(user.id, uname, True, ip_hash)
    resp = jsonify({"user": user.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]), "csrf_token": _get_csrf_token()})
    clear_unlock_cookie(resp)
    return resp

@bp.post("/api/auth/logout")
@login_required
def logout():
    end_current_session(reason="logout")
    revoke_unlock(user_id=current_user.id)
    logout_user()
    resp = jsonify({"logged_out": True})
    clear_unlock_cookie(resp)
    return resp

@bp.post("/api/auth/change-password")
@login_required
def change_password():
    body = ChangePasswordSchema.model_validate(request.get_json(silent=True) or {})
    if not current_user.check_password(body.current_password):
        return jsonify({"error": "Current password is incorrect."}), 400
    if current_user.must_change_password and body.new_password == body.current_password:
        return jsonify({"error": "New password must be different from your temporary password."}), 400
    current_user.set_password(body.new_password)
    current_user.must_change_password = False
    db.session.commit()
    revoke_unlock(user_id=current_user.id)
    resp = jsonify({"changed": True, "user": current_user.to_dict(current_app.config["STORAGE_QUOTA_BYTES"])})
    clear_unlock_cookie(resp)
    return resp

@bp.get("/api/auth/me")
def auth_me():
    csrf = _get_csrf_token()
    if not current_user.is_authenticated:
        return jsonify({"authenticated": False, "user": None, "csrf_token": csrf})
    return jsonify({"authenticated": True, "user": current_user.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]), "csrf_token": csrf})


@bp.get("/api/bootstrap")
def app_bootstrap():
    """Single-round-trip shell bootstrap payload: auth, settings, resume attempt, counts, reminder & arena summary."""
    csrf = _get_csrf_token()
    config_payload = {
        "version": current_app.config.get("APP_VERSION", "2.10.0"),
        "markdown_import_enabled": bool(
            current_app.config.get("MARKDOWN_IMPORT", False) or os.getenv("MARKDOWN_IMPORT", "0").strip() == "1"
        ),
    }
    if not current_user.is_authenticated:
        return jsonify({
            "authenticated": False,
            "csrf_token": csrf,
            "user": None,
            "settings": None,
            "resume_attempt": None,
            "hosting_reminder": None,
            "admin_pin": None,
            "counts": None,
            "arena": None,
            "target_countdown": None,
            "config": config_payload,
        })

    settings_dict = Setting.get_all_dict(current_user.id)
    settings_dict["timezone"] = current_user.timezone or "UTC"

    resume_row = (
        db.session.query(Attempt, Exam.title)
        .join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == current_user.id,
            Attempt.status == "in_progress",
            Attempt.is_retry.is_(False),
            Exam.deleted_at.is_(None),
        )
        .order_by(Attempt.started_at.desc())
        .first()
    )
    resume_attempt = None
    if resume_row:
        att, ex_title = resume_row
        resume_attempt = {
            "id": att.id,
            "exam_id": att.exam_id,
            "exam_title": ex_title,
            "started_at": att.started_at.isoformat() if att.started_at else None,
            "ends_at": att.ends_at.isoformat() if att.ends_at else None,
            "remaining_sec": att.remaining_sec,
        }

    exams_cnt = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).count()
    attempts_cnt = Attempt.query.filter_by(user_id=current_user.id, status="submitted", is_retry=False).count()
    unresolved_errors_cnt = apply_wrong_attempt_error_filter(
        ErrorEntry.query.filter(
            ErrorEntry.user_id == current_user.id,
            ErrorEntry.status != "Mastered",
        )
    ).count()

    hosting_reminder = None
    admin_pin = None
    if current_user.is_admin:
        from services.admin_pin import ADMIN_UNLOCK_COOKIE, get_lockout_state, get_stored_pin_hash, get_unlock_state
        from services.hosting import get_admin_timezone_name, get_hosting_status

        ip_hash = compute_ip_hash()
        pin_set = bool(get_stored_pin_hash())
        unlock_st = get_unlock_state(current_user.id, request.cookies.get(ADMIN_UNLOCK_COOKIE), slide=False)
        lock_st = get_lockout_state(current_user.id, ip_hash)
        admin_pin = {
            "pin_set": pin_set,
            "unlocked": unlock_st["unlocked"],
            "unlock_expires_in": unlock_st["unlock_expires_in"],
            "locked_out_for": lock_st["locked_for"],
        }
        h = get_hosting_status(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
            tz_name=get_admin_timezone_name(),
        )
        hosting_reminder = {
            "state": h["state"],
            "days_left": h["days_left"],
            "backup_state": h["backup_state"],
            "disk_state": h["disk"]["state"],
            "backup_age_days": h.get("backup_age_days"),
        }

    from services.arena import get_arena_bootstrap_summary
    from services.targets import get_bootstrap_countdown_summary

    arena_summary = get_arena_bootstrap_summary(current_user.id, current_user.timezone)
    target_countdown = get_bootstrap_countdown_summary(current_user.id, current_user.timezone)

    return jsonify({
        "authenticated": True,
        "csrf_token": csrf,
        "user": current_user.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]),
        "settings": settings_dict,
        "resume_attempt": resume_attempt,
        "hosting_reminder": hosting_reminder,
        "admin_pin": admin_pin,
        "counts": {
            "exams": exams_cnt,
            "attempts": attempts_cnt,
            "unresolved_errors": unresolved_errors_cnt,
        },
        "arena": arena_summary,
        "target_countdown": target_countdown,
        "config": config_payload,
    })

@bp.post("/api/auth/onboarding-done")
@login_required
def mark_onboarding_done():
    current_user.onboarding_done = True
    db.session.commit()
    return jsonify({"onboarding_done": True})

# ------------------------------------------------------------------
# Admin Endpoints (FK-safe delete + safe sqlite3 snapshot download)
# ------------------------------------------------------------------
