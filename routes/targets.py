"""Owner-only routes for Exam Targets, Dashboard Countdown, and Rule-Based Study Planner."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from pydantic import ValidationError

from models import ExamTarget, db
from schemas import ExamTargetCreateSchema, ExamTargetUpdateSchema
from services.targets import (
    add_plan_to_arena_idempotent,
    build_rule_based_study_plan,
    create_goal_from_target,
    get_user_targets_payload,
)

bp = Blueprint("targets", __name__)


@bp.get("/api/targets")
@login_required
def list_targets():
    tid_raw = request.args.get("target_id")
    tid = int(tid_raw) if (tid_raw and tid_raw.isdigit()) else None
    return jsonify(get_user_targets_payload(current_user.id, current_user.timezone, target_id=tid))


@bp.post("/api/targets")
@login_required
def create_target():
    try:
        body = ExamTargetCreateSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    try:
        exam_d = date.fromisoformat(body.exam_date)
    except ValueError:
        return jsonify({"error": "Invalid exam_date (expected YYYY-MM-DD)."}), 400

    has_any_pinned = (
        ExamTarget.query.filter_by(user_id=current_user.id, active=True, pinned=True).first()
        is not None
    )
    should_pin = bool(body.pinned) or (bool(body.active) and not has_any_pinned)
    if should_pin:
        ExamTarget.query.filter_by(user_id=current_user.id).update({"pinned": False}, synchronize_session=False)

    t = ExamTarget(
        user_id=current_user.id,
        name=body.name,
        exam_date=exam_d,
        target_metric=body.target_metric,
        target_value=float(body.target_value),
        daily_questions_goal=int(body.daily_questions_goal),
        daily_hours_goal=float(body.daily_hours_goal),
        pinned=should_pin,
        active=bool(body.active),
    )
    db.session.add(t)
    db.session.commit()
    return jsonify({
        "target": t.to_dict(),
        **get_user_targets_payload(current_user.id, current_user.timezone, target_id=t.id),
    }), 201


@bp.patch("/api/targets/<int:target_id>")
@login_required
def update_target(target_id: int):
    t = ExamTarget.query.filter_by(id=target_id, user_id=current_user.id).first()
    if not t:
        return jsonify({"error": "Exam target not found."}), 404

    try:
        body = ExamTargetUpdateSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    if body.name is not None:
        t.name = body.name.strip()[:120]
    if body.exam_date is not None:
        try:
            t.exam_date = date.fromisoformat(body.exam_date)
        except ValueError:
            return jsonify({"error": "Invalid exam_date."}), 400
    if body.target_metric is not None:
        t.target_metric = body.target_metric
    if body.target_value is not None:
        t.target_value = float(body.target_value)
    if body.daily_questions_goal is not None:
        t.daily_questions_goal = int(body.daily_questions_goal)
    if body.daily_hours_goal is not None:
        t.daily_hours_goal = float(body.daily_hours_goal)
    if body.active is not None:
        t.active = bool(body.active)
        if not t.active:
            t.pinned = False
    if body.pinned is True:
        ExamTarget.query.filter(ExamTarget.user_id == current_user.id, ExamTarget.id != t.id).update(
            {"pinned": False}, synchronize_session=False
        )
        t.pinned = True
    elif body.pinned is False:
        t.pinned = False

    db.session.commit()
    return jsonify({
        "target": t.to_dict(),
        **get_user_targets_payload(current_user.id, current_user.timezone, target_id=t.id),
    })


@bp.delete("/api/targets/<int:target_id>")
@login_required
def delete_target(target_id: int):
    t = ExamTarget.query.filter_by(id=target_id, user_id=current_user.id).first()
    if not t:
        return jsonify({"error": "Exam target not found."}), 404
    db.session.delete(t)
    db.session.commit()
    return jsonify({
        "deleted": True,
        **get_user_targets_payload(current_user.id, current_user.timezone),
    })


@bp.get("/api/targets/<int:target_id>/plan")
@login_required
def preview_target_plan(target_id: int):
    res = build_rule_based_study_plan(current_user.id, target_id, current_user.timezone)
    if "error" in res:
        return jsonify(res), 404
    return jsonify(res)


@bp.post("/api/targets/<int:target_id>/plan/add-to-arena")
@login_required
def push_target_plan_to_arena(target_id: int):
    res = add_plan_to_arena_idempotent(current_user.id, target_id, current_user.timezone)
    if "error" in res:
        return jsonify(res), 404
    return jsonify(res)


@bp.post("/api/targets/<int:target_id>/create-goal")
@login_required
def create_arena_goal_for_target(target_id: int):
    res = create_goal_from_target(current_user.id, target_id, current_user.timezone)
    if "error" in res:
        return jsonify(res), 404
    return jsonify(res)

