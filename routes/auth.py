"""Blueprint routes for ExamForge."""

from __future__ import annotations


import hmac

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user

from models import (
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
        user.timezone = str(get_zone(body.timezone))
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

@bp.post("/api/auth/onboarding-done")
@login_required
def mark_onboarding_done():
    current_user.onboarding_done = True
    db.session.commit()
    return jsonify({"onboarding_done": True})

# ------------------------------------------------------------------
# Admin Endpoints (FK-safe delete + safe sqlite3 snapshot download)
# ------------------------------------------------------------------
