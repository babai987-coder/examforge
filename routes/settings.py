"""Blueprint routes for ExamForge."""

from __future__ import annotations


from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from models import (
    Setting,
    db,
)
from schemas import (
    SettingsUpdateSchema,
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
        current_user.timezone = str(get_zone(updates.pop("timezone")))
        db.session.commit()
    if updates:
        Setting.set_many(current_user.id, updates)
    s = Setting.get_all_dict(current_user.id)
    s["timezone"] = current_user.timezone or "UTC"
    return jsonify({"settings": s})

