"""Blueprint routes for ExamForge."""

from __future__ import annotations


import json

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from models import (
    Setting,
    db,
)
from schemas import (
    SettingsUpdateSchema,
    validate_marks_by_type,
)
from services.analytics import (
    get_zone,
)

bp = Blueprint('settings', __name__)


@bp.get("/api/settings")
@login_required
def get_settings():
    s = Setting.get_all_dict(current_user.id)
    s["timezone"] = current_user.timezone or "UTC"
    return jsonify({"settings": s})

@bp.put("/api/settings")
@login_required
def update_settings():
    body = SettingsUpdateSchema.model_validate(request.get_json(silent=True) or {})
    updates = body.model_dump(exclude_none=True)
    if "timezone" in updates:
        new_tz = str(get_zone(updates.pop("timezone")))
        if new_tz != (current_user.timezone or "UTC"):
            current_user.timezone = new_tz
            db.session.commit()
            from services.review import recompute_user_attempt_local_dates

            recompute_user_attempt_local_dates(current_user.id, new_tz)
        else:
            current_user.timezone = new_tz
            db.session.commit()
    if "default_submit_unlock_minutes" in updates:
        raw_val = updates["default_submit_unlock_minutes"]
        try:
            unlock_int = int(str(raw_val).strip())
        except (TypeError, ValueError):
            return jsonify({"error": "Default submit unlock minutes must be a non-negative integer."}), 400
        if unlock_int < 0 or unlock_int > 600:
            return jsonify({"error": "Default submit unlock minutes must be between 0 and 600."}), 400
        updates["default_submit_unlock_minutes"] = str(unlock_int)
    if "partial_blanks" in updates:
        val = updates["partial_blanks"]
        updates["partial_blanks"] = "true" if str(val).lower() in ("true", "1", "yes") else "false"
    if "marks_by_type" in updates:
        raw_mbt = updates["marks_by_type"]
        try:
            parsed_mbt = json.loads(raw_mbt) if isinstance(raw_mbt, str) else raw_mbt
            cleaned_mbt = validate_marks_by_type(parsed_mbt)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        updates["marks_by_type"] = json.dumps(cleaned_mbt, ensure_ascii=False)
    if updates:
        Setting.set_many(current_user.id, updates)
    s = Setting.get_all_dict(current_user.id)
    s["timezone"] = current_user.timezone or "UTC"
    return jsonify({"settings": s})

