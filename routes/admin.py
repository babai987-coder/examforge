"""Blueprint routes for ExamForge."""

from __future__ import annotations

import io
import secrets
import shutil
import uuid
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file, session, stream_with_context
from flask_login import current_user

from models import (
    AdminAudit,
    AdminPinAttempt,
    ArenaAchievement,
    ArenaAffirmation,
    ArenaAffirmationLog,
    ArenaDailyNote,
    ArenaGoal,
    ArenaMilestone,
    ArenaRoutine,
    ArenaSubject,
    ArenaTask,
    ArenaTimeLog,
    ArenaTopic,
    ArenaVisionItem,
    Asset,
    Attempt,
    ErrorEntry,
    Exam,
    ExamTarget,
    LoginEvent,
    Note,
    ParseJob,
    Question,
    Response as ExamResponse,
    Setting,
    Takeaway,
    User,
    UserSession,
    db,
)
from schemas import (
    AdminPinChangeSchema,
    AdminPinSetSchema,
    AdminPinUnlockSchema,
    HostingExtendedSchema,
    HostingUpdateSchema,
    RevokeSessionsSchema,
    UserRoleSchema,
)
from services.admin_pin import (
    ADMIN_UNLOCK_COOKIE,
    MAX_LIFETIME_SEC,
    IDLE_TIMEOUT_SEC,
    clear_unlock_cookie,
    compute_ip_hash,
    create_unlock,
    format_mm_ss,
    get_lockout_state,
    get_stored_pin_hash,
    get_unlock_state,
    hash_pin,
    record_admin_audit,
    record_pin_attempt,
    revoke_unlock,
    set_stored_pin_hash,
    set_unlock_cookie,
    validate_pin_rules,
    verify_pin_constant_time,
)
from services.admin_users import (
    build_user_detail,
    build_users_overview,
    generate_users_csv,
)
from services.sessions import (
    SESSION_COOKIE_SID_KEY,
    hash_sid,
    revoke_user_sessions,
)
from services.backup import create_safe_snapshot
from services.hosting import (
    build_hosting_calendar_ics,
    get_admin_timezone_name,
    get_hosting_status,
    mark_hosting_extended,
    stream_full_backup_zip,
    validate_hosting_payload,
)
from routes.helpers import (
    APP_VERSION,
    _get_or_init_invite_code,
    admin_pin_required,
    admin_required,
)

bp = Blueprint('admin', __name__)


@bp.get("/api/admin/users")
@admin_pin_required
def admin_list_users():
    users = User.query.order_by(User.created_at.asc()).all()
    return jsonify({
        "users": [u.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]) for u in users],
        "invite_code": _get_or_init_invite_code(current_app),
    })


@bp.get("/api/admin/users/overview")
@admin_pin_required
def admin_users_overview():
    data = build_users_overview(
        storage_quota_bytes=current_app.config["STORAGE_QUOTA_BYTES"],
        search=request.args.get("search", ""),
        status=request.args.get("status", ""),
        sort=request.args.get("sort", ""),
    )
    data["invite_code"] = _get_or_init_invite_code(current_app)
    return jsonify(data)


@bp.get("/api/admin/users/<int:uid>/detail")
@admin_pin_required
def admin_user_detail(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    raw_sid = session.get(SESSION_COOKIE_SID_KEY)
    cur_sid_hash = hash_sid(raw_sid) if raw_sid else None
    detail = build_user_detail(
        u,
        current_sid_hash=cur_sid_hash,
        storage_quota_bytes=current_app.config["STORAGE_QUOTA_BYTES"],
    )
    if u.id != current_user.id:
        record_admin_audit(
            current_user.id,
            "view_user_detail",
            compute_ip_hash(),
            True,
            target_user_id=u.id,
            target_username=u.username,
        )
    return jsonify(detail)


@bp.post("/api/admin/users/<int:uid>/sessions/revoke")
@admin_pin_required
def admin_revoke_user_sessions(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    body = RevokeSessionsSchema.model_validate(request.get_json(silent=True) or {})
    if body.all:
        count, hit_current = revoke_user_sessions(u.id, reason="revoked")
    elif body.session_id is not None:
        target = UserSession.query.filter_by(id=body.session_id, user_id=u.id).first()
        if not target:
            return jsonify({"error": "Session not found."}), 404
        count, hit_current = revoke_user_sessions(u.id, session_id=body.session_id, reason="revoked")
    else:
        return jsonify({"error": "Specify session_id or all=true."}), 400
    record_admin_audit(
        current_user.id,
        "revoke_sessions",
        compute_ip_hash(),
        True,
        target_user_id=u.id,
        target_username=u.username,
    )
    return jsonify({"revoked_count": count, "revoked_current": hit_current})


@bp.post("/api/admin/users/<int:uid>/toggle")
@admin_pin_required
def admin_toggle_user(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    if u.id == current_user.id:
        return jsonify({"error": "You cannot disable your own admin account."}), 400
    if u.is_admin and u.active and User.query.filter_by(is_admin=True, active=True).count() <= 1:
        return jsonify({"error": "Cannot disable the last active admin account."}), 400
    u.active = not u.active
    db.session.commit()
    if not u.active:
        revoke_user_sessions(u.id, reason="user_disabled")
        revoke_unlock(user_id=u.id)
    record_admin_audit(
        current_user.id,
        "toggle_user",
        compute_ip_hash(),
        True,
        target_user_id=u.id,
        target_username=u.username,
    )
    return jsonify({"user": u.to_dict(current_app.config["STORAGE_QUOTA_BYTES"])})


@bp.post("/api/admin/users/<int:uid>/role")
@admin_pin_required
def admin_change_user_role(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    if u.id == current_user.id:
        return jsonify({"error": "You cannot change your own role."}), 400
    body = UserRoleSchema.model_validate(request.get_json(silent=True) or {})
    if u.is_admin and not body.is_admin:
        if User.query.filter_by(is_admin=True).count() <= 1:
            return jsonify({"error": "Cannot remove the last remaining admin user."}), 400
    u.is_admin = bool(body.is_admin)
    db.session.commit()
    if not u.is_admin:
        revoke_unlock(user_id=u.id)
    record_admin_audit(
        current_user.id,
        "role_change",
        compute_ip_hash(),
        True,
        target_user_id=u.id,
        target_username=u.username,
    )
    return jsonify({"user": u.to_dict(current_app.config["STORAGE_QUOTA_BYTES"])})


@bp.delete("/api/admin/users/<int:uid>")
@admin_pin_required
def admin_delete_user(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    if u.id == current_user.id:
        return jsonify({"error": "You cannot delete your own admin account."}), 400
    if u.is_admin and User.query.filter_by(is_admin=True).count() <= 1:
        return jsonify({"error": "Cannot delete the last remaining admin user."}), 400

    target_name = u.username
    # FK-safe deletion order
    exam_ids_subq = db.session.query(Exam.id).filter_by(user_id=u.id)
    Asset.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Takeaway.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ExamTarget.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ErrorEntry.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ExamResponse.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Attempt.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Note.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Question.query.filter(Question.exam_id.in_(exam_ids_subq)).delete(synchronize_session=False)
    Exam.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Setting.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ParseJob.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    UserSession.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    LoginEvent.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    AdminPinAttempt.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    for arena_cls in (
        ArenaAchievement,
        ArenaDailyNote,
        ArenaVisionItem,
        ArenaAffirmationLog,
        ArenaAffirmation,
        ArenaMilestone,
        ArenaGoal,
        ArenaTimeLog,
        ArenaTask,
        ArenaRoutine,
        ArenaTopic,
        ArenaSubject,
    ):
        arena_cls.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    revoke_unlock(user_id=u.id)
    db.session.delete(u)
    db.session.commit()
    shutil.rmtree(Path(current_app.config["UPLOAD_FOLDER"]) / str(uid), ignore_errors=True)
    record_admin_audit(
        current_user.id,
        "delete_user",
        compute_ip_hash(),
        True,
        target_user_id=uid,
        target_username=target_name,
    )
    return jsonify({"deleted": True})


@bp.post("/api/admin/users/<int:uid>/reset-password")
@admin_pin_required
def admin_reset_password(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    temp_pw = secrets.token_urlsafe(9)
    u.set_password(temp_pw)
    u.must_change_password = True
    revoke_unlock(user_id=u.id)
    revoke_user_sessions(u.id, reason="password_reset")
    db.session.commit()
    record_admin_audit(
        current_user.id,
        "reset_password",
        compute_ip_hash(),
        True,
        target_user_id=u.id,
        target_username=u.username,
    )
    return jsonify({"username": u.username, "temporary_password": temp_pw})


@bp.get("/api/admin/users/export.csv")
@admin_pin_required
def admin_export_users_csv():
    csv_body = generate_users_csv(current_app.config["STORAGE_QUOTA_BYTES"])
    record_admin_audit(current_user.id, "export_users_csv", compute_ip_hash(), True)
    return Response(
        csv_body,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="examforge-users.csv"',
            "Cache-Control": "no-store",
        },
    )

@bp.post("/api/admin/invite-code/regenerate")
@admin_pin_required
def admin_regen_invite():
    new_code = f"EF-{secrets.token_urlsafe(6).upper()}"
    Setting.set_many(None, {"invite_code": new_code})
    return jsonify({"invite_code": new_code})

@bp.get("/api/admin/backup")
@admin_pin_required
def admin_download_backup():
    db_file = Path(current_app.config["DB_FILE_PATH"])
    if not db_file.exists():
        return jsonify({"error": "Database file not available for download."}), 404
    snap_path = Path(current_app.config["BACKUP_FOLDER"]) / f"admin_dl_{uuid.uuid4().hex[:8]}.db"
    create_safe_snapshot(db_file, snap_path)
    data = snap_path.read_bytes()
    snap_path.unlink(missing_ok=True)
    return send_file(io.BytesIO(data), mimetype="application/x-sqlite3", as_attachment=True, download_name="examforge_backup.db")


def _build_admin_hosting_payload() -> dict:
    data = get_hosting_status(
        upload_root=current_app.config["UPLOAD_FOLDER"],
        max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
        tz_name=get_admin_timezone_name(),
    )
    data["config"] = {
        "parse_executor": current_app.config.get("PARSE_EXECUTOR", "process"),
        "backup_retention_days": int(current_app.config.get("BACKUP_RETENTION_DAYS", 7)),
        "max_pdf_pages": int(current_app.config.get("MAX_PDF_PAGES", 200)),
        "max_total_storage_mb": int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
    }
    return data


@bp.get("/api/admin/hosting/reminder")
@admin_required
def admin_get_hosting_reminder():
    """Minimal 4-field reminder status safe for admins before PIN unlock."""
    data = get_hosting_status(
        upload_root=current_app.config["UPLOAD_FOLDER"],
        max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
        tz_name=get_admin_timezone_name(),
    )
    return jsonify({
        "state": data["state"],
        "days_left": data["days_left"],
        "backup_state": data["backup_state"],
        "disk_state": data["disk"]["state"],
    })


@bp.get("/api/admin/hosting")
@admin_pin_required
def admin_get_hosting():
    return jsonify(_build_admin_hosting_payload())


@bp.put("/api/admin/hosting")
@admin_pin_required
def admin_put_hosting():
    raw = request.get_json(silent=True) or {}
    body = HostingUpdateSchema.model_validate(raw)
    payload = body.model_dump(exclude_unset=True)
    try:
        validated = validate_hosting_payload(payload, tz_name=get_admin_timezone_name())
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    Setting.set_many(None, validated)
    return jsonify(_build_admin_hosting_payload())


@bp.post("/api/admin/hosting/extended")
@admin_pin_required
def admin_mark_hosting_extended():
    raw = request.get_json(silent=True) or {}
    body = HostingExtendedSchema.model_validate(raw)
    try:
        mark_hosting_extended(expiry_date=body.expiry_date, tz_name=get_admin_timezone_name())
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_build_admin_hosting_payload())


@bp.get("/api/admin/hosting/calendar.ics")
@admin_pin_required
def admin_hosting_calendar_ics():
    status = get_hosting_status(
        upload_root=current_app.config["UPLOAD_FOLDER"],
        max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
        tz_name=get_admin_timezone_name(),
    )
    ics_bytes = build_hosting_calendar_ics(status)
    return Response(
        ics_bytes,
        mimetype="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="examforge-hosting.ics"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/api/admin/backup/full")
@admin_pin_required
def admin_download_full_backup():
    gen = stream_full_backup_zip(
        app_version=APP_VERSION,
        db_file_path=current_app.config["DB_FILE_PATH"],
        upload_dir=current_app.config["UPLOAD_FOLDER"],
        backup_dir=current_app.config["BACKUP_FOLDER"],
    )
    return Response(
        stream_with_context(gen),
        mimetype="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="examforge-full-backup.zip"',
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )


@bp.get("/api/admin/pin/status")
@admin_required
def admin_pin_status():
    ip_hash = compute_ip_hash()
    pin_set = bool(get_stored_pin_hash())
    st = get_unlock_state(current_user.id, request.cookies.get(ADMIN_UNLOCK_COOKIE), slide=False)
    lock = get_lockout_state(current_user.id, ip_hash)
    return jsonify({
        "pin_set": pin_set,
        "unlocked": st["unlocked"],
        "unlock_expires_in": st["unlock_expires_in"],
        "locked_out_for": lock["locked_for"],
    })


@bp.post("/api/admin/pin/unlock")
@admin_required
def admin_pin_unlock():
    body = AdminPinUnlockSchema.model_validate(request.get_json(silent=True) or {})
    ip_hash = compute_ip_hash()
    stored_hash = get_stored_pin_hash()
    lock = get_lockout_state(current_user.id, ip_hash)

    if lock["locked_for"] > 0:
        verify_pin_constant_time(body.pin, stored_hash)
        record_admin_audit(current_user.id, "unlock", ip_hash, False)
        return jsonify({
            "error": f"Too many attempts. Try again in {format_mm_ss(lock['locked_for'])}.",
            "locked_out_for": lock["locked_for"],
            "code": "admin_pin_locked",
        }), 429

    if not stored_hash:
        verify_pin_constant_time(body.pin, None)
        return jsonify({
            "error": "No admin PIN is set yet. Create your admin PIN first.",
            "pin_set": False,
        }), 400

    if not verify_pin_constant_time(body.pin, stored_hash):
        record_pin_attempt(current_user.id, ip_hash, False)
        new_lock = get_lockout_state(current_user.id, ip_hash)
        record_admin_audit(current_user.id, "unlock", ip_hash, False)
        if new_lock["locked_for"] > 0:
            return jsonify({
                "error": f"Too many attempts. Try again in {format_mm_ss(new_lock['locked_for'])}.",
                "locked_out_for": new_lock["locked_for"],
                "code": "admin_pin_locked",
            }), 429
        return jsonify({
            "error": f"Incorrect PIN. {new_lock['attempts_left']} attempts left.",
            "attempts_left": new_lock["attempts_left"],
        }), 401

    record_pin_attempt(current_user.id, ip_hash, True)
    raw_token = create_unlock(current_user.id)
    record_admin_audit(current_user.id, "unlock", ip_hash, True)
    resp = jsonify({
        "pin_set": True,
        "unlocked": True,
        "unlock_expires_in": min(IDLE_TIMEOUT_SEC, MAX_LIFETIME_SEC),
        "locked_out_for": 0,
    })
    set_unlock_cookie(resp, raw_token)
    return resp


@bp.post("/api/admin/pin/lock")
@admin_required
def admin_pin_lock():
    ip_hash = compute_ip_hash()
    revoke_unlock(user_id=current_user.id)
    record_admin_audit(current_user.id, "lock", ip_hash, True)
    resp = jsonify({"unlocked": False})
    clear_unlock_cookie(resp)
    return resp


@bp.post("/api/admin/pin/set")
@admin_required
def admin_pin_set():
    ip_hash = compute_ip_hash()
    if get_stored_pin_hash():
        return jsonify({"error": "An admin PIN is already configured. Use Change PIN instead."}), 409

    body = AdminPinSetSchema.model_validate(request.get_json(silent=True) or {})
    if not current_user.check_password(body.account_password or ""):
        record_admin_audit(current_user.id, "set", ip_hash, False)
        return jsonify({"error": "Account password is incorrect."}), 401

    ok, err_msg = validate_pin_rules(body.new_pin, usernames=[current_user.username])
    if not ok:
        return jsonify({"error": err_msg}), 400

    set_stored_pin_hash(hash_pin(body.new_pin))
    revoke_unlock(all_users=True)
    record_pin_attempt(current_user.id, ip_hash, True)
    raw_token = create_unlock(current_user.id)
    record_admin_audit(current_user.id, "set", ip_hash, True)
    resp = jsonify({
        "pin_set": True,
        "unlocked": True,
        "unlock_expires_in": min(IDLE_TIMEOUT_SEC, MAX_LIFETIME_SEC),
        "locked_out_for": 0,
    })
    set_unlock_cookie(resp, raw_token)
    return resp


@bp.post("/api/admin/pin/change")
@admin_pin_required
def admin_pin_change():
    body = AdminPinChangeSchema.model_validate(request.get_json(silent=True) or {})
    ip_hash = compute_ip_hash()
    stored_hash = get_stored_pin_hash()
    lock = get_lockout_state(current_user.id, ip_hash)

    if lock["locked_for"] > 0:
        verify_pin_constant_time(body.current_pin, stored_hash)
        record_admin_audit(current_user.id, "change", ip_hash, False)
        return jsonify({
            "error": f"Too many attempts. Try again in {format_mm_ss(lock['locked_for'])}.",
            "locked_out_for": lock["locked_for"],
            "code": "admin_pin_locked",
        }), 429

    if not verify_pin_constant_time(body.current_pin, stored_hash):
        record_pin_attempt(current_user.id, ip_hash, False)
        new_lock = get_lockout_state(current_user.id, ip_hash)
        record_admin_audit(current_user.id, "change", ip_hash, False)
        if new_lock["locked_for"] > 0:
            return jsonify({
                "error": f"Too many attempts. Try again in {format_mm_ss(new_lock['locked_for'])}.",
                "locked_out_for": new_lock["locked_for"],
                "code": "admin_pin_locked",
            }), 429
        return jsonify({
            "error": f"Incorrect PIN. {new_lock['attempts_left']} attempts left.",
            "attempts_left": new_lock["attempts_left"],
        }), 401

    ok, err_msg = validate_pin_rules(body.new_pin, usernames=[current_user.username])
    if not ok:
        return jsonify({"error": err_msg}), 400

    set_stored_pin_hash(hash_pin(body.new_pin))
    revoke_unlock(all_users=True)
    record_pin_attempt(current_user.id, ip_hash, True)
    record_admin_audit(current_user.id, "change", ip_hash, True)
    resp = jsonify({"changed": True, "unlocked": False})
    clear_unlock_cookie(resp)
    return resp


@bp.get("/api/admin/security-log")
@admin_pin_required
def admin_security_log():
    rows = AdminAudit.query.order_by(AdminAudit.at.desc(), AdminAudit.id.desc()).limit(50).all()
    return jsonify({"logs": [r.to_dict() for r in rows]})

# ------------------------------------------------------------------
# Diagnostics & PDF Import
# ------------------------------------------------------------------
