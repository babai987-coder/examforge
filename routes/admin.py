"""Blueprint routes for ExamForge."""

from __future__ import annotations

import io
import secrets
import shutil
import uuid
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file, stream_with_context
from flask_login import current_user

from models import (
    Asset,
    Attempt,
    ErrorEntry,
    Exam,
    Note,
    ParseJob,
    Question,
    Response as ExamResponse,
    Setting,
    User,
    db,
)
from schemas import (
    HostingExtendedSchema,
    HostingUpdateSchema,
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
    admin_required,
)

bp = Blueprint('admin', __name__)


@bp.get("/api/admin/users")
@admin_required
def admin_list_users():
    users = User.query.order_by(User.created_at.asc()).all()
    return jsonify({
        "users": [u.to_dict(current_app.config["STORAGE_QUOTA_BYTES"]) for u in users],
        "invite_code": _get_or_init_invite_code(current_app),
    })

@bp.post("/api/admin/users/<int:uid>/toggle")
@admin_required
def admin_toggle_user(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    if u.id == current_user.id:
        return jsonify({"error": "You cannot disable your own admin account."}), 400
    u.active = not u.active
    db.session.commit()
    return jsonify({"user": u.to_dict(current_app.config["STORAGE_QUOTA_BYTES"])})

@bp.delete("/api/admin/users/<int:uid>")
@admin_required
def admin_delete_user(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    if u.id == current_user.id:
        return jsonify({"error": "You cannot delete your own admin account."}), 400

    # FK-safe deletion order: Asset -> ErrorEntry -> Response -> Attempt -> Note -> Question -> Exam -> Setting -> ParseJob -> User
    exam_ids_subq = db.session.query(Exam.id).filter_by(user_id=u.id)
    Asset.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ErrorEntry.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ExamResponse.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Attempt.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Note.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Question.query.filter(Question.exam_id.in_(exam_ids_subq)).delete(synchronize_session=False)
    Exam.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    Setting.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    ParseJob.query.filter_by(user_id=u.id).delete(synchronize_session=False)
    db.session.delete(u)
    db.session.commit()
    shutil.rmtree(Path(current_app.config["UPLOAD_FOLDER"]) / str(uid), ignore_errors=True)
    return jsonify({"deleted": True})

@bp.post("/api/admin/users/<int:uid>/reset-password")
@admin_required
def admin_reset_password(uid: int):
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "User not found."}), 404
    temp_pw = secrets.token_urlsafe(9)
    u.set_password(temp_pw)
    u.must_change_password = True
    db.session.commit()
    return jsonify({"username": u.username, "temporary_password": temp_pw})

@bp.post("/api/admin/invite-code/regenerate")
@admin_required
def admin_regen_invite():
    new_code = f"EF-{secrets.token_urlsafe(6).upper()}"
    Setting.set_many(None, {"invite_code": new_code})
    return jsonify({"invite_code": new_code})

@bp.get("/api/admin/backup")
@admin_required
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


@bp.get("/api/admin/hosting")
@admin_required
def admin_get_hosting():
    return jsonify(_build_admin_hosting_payload())


@bp.put("/api/admin/hosting")
@admin_required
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
@admin_required
def admin_mark_hosting_extended():
    raw = request.get_json(silent=True) or {}
    body = HostingExtendedSchema.model_validate(raw)
    try:
        mark_hosting_extended(expiry_date=body.expiry_date, tz_name=get_admin_timezone_name())
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_build_admin_hosting_payload())


@bp.get("/api/admin/hosting/calendar.ics")
@admin_required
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
@admin_required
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

# ------------------------------------------------------------------
# Diagnostics & PDF Import
# ------------------------------------------------------------------
