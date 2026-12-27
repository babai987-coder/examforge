"""Owner-only API routes for date-wise review timeline, day summaries, notes, takeaways, and calendar."""

from __future__ import annotations

from flask import Blueprint, jsonify, make_response, request
from flask_login import current_user, login_required

from models import Exam, Question
from routes.helpers import finalize_expired_attempts
from schemas import DayNoteUpdateSchema, TakeawayReviewedSchema, TakeawayUpdateSchema
from services.review import (
    compute_etag,
    get_review_calendar,
    get_review_day_detail,
    get_review_days,
    mark_takeaway_reviewed,
    parse_ymd,
    regenerate_day_takeaways,
    upsert_day_note,
    upsert_takeaway,
)

bp = Blueprint("review", __name__)


def _etag_json_response(payload: dict):
    etag = compute_etag(payload)
    inm = request.headers.get("If-None-Match", "")
    if inm == etag or (inm.startswith("W/") and inm[2:] == etag):
        resp = make_response("", 304)
        resp.headers["ETag"] = etag
        resp.headers["Cache-Control"] = "private, no-cache"
        return resp
    resp = make_response(jsonify(payload), 200)
    resp.headers["ETag"] = etag
    resp.headers["Cache-Control"] = "private, no-cache"
    return resp


def _load_owned_question(question_id: int) -> Question | None:
    return (
        Question.query.join(Exam, Question.exam_id == Exam.id)
        .filter(
            Question.id == question_id,
            Exam.user_id == current_user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
        )
        .first()
    )


@bp.get("/api/review/days")
@login_required
def api_review_days():
    finalize_expired_attempts(current_user.id)
    payload = get_review_days(
        current_user,
        section=request.args.get("section", "solutions"),
        from_date=request.args.get("from", ""),
        to_date=request.args.get("to", ""),
        exam_type=request.args.get("type", "all"),
        q_text=request.args.get("q", ""),
        cursor=request.args.get("cursor", ""),
    )
    return _etag_json_response(payload)


@bp.get("/api/review/day/<string:date_str>")
@login_required
def api_review_day_detail(date_str: str):
    day_d = parse_ymd(date_str)
    if day_d is None:
        return jsonify({"error": "Date must be in YYYY-MM-DD format."}), 400
    finalize_expired_attempts(current_user.id)
    payload = get_review_day_detail(current_user, day_d)
    return _etag_json_response(payload)


@bp.put("/api/review/day/<string:date_str>/note")
@login_required
def api_put_day_note(date_str: str):
    day_d = parse_ymd(date_str)
    if day_d is None:
        return jsonify({"error": "Date must be in YYYY-MM-DD format."}), 400
    body = DayNoteUpdateSchema.model_validate(request.get_json(silent=True) or {})
    res, conflict = upsert_day_note(
        current_user.id,
        day_d,
        body_md=body.body_md,
        rev=body.rev,
        title=body.title,
        mood=body.mood,
        energy=body.energy,
    )
    if conflict is not None:
        return jsonify(conflict), 409
    return jsonify(res)


@bp.put("/api/review/takeaways/<int:question_id>")
@login_required
def api_put_takeaway(question_id: int):
    q = _load_owned_question(question_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    body = TakeawayUpdateSchema.model_validate(request.get_json(silent=True) or {})
    tk = upsert_takeaway(
        current_user.id,
        q,
        text=body.text,
        excluded=body.excluded,
        pinned=body.pinned,
    )
    return jsonify({"takeaway": tk})


@bp.post("/api/review/takeaways/<int:question_id>/reviewed")
@login_required
def api_post_takeaway_reviewed(question_id: int):
    q = _load_owned_question(question_id)
    if not q:
        return jsonify({"error": "Question not found."}), 404
    body = TakeawayReviewedSchema.model_validate(request.get_json(silent=True) or {})
    tk = mark_takeaway_reviewed(current_user.id, q, rating=body.rating)
    return jsonify({"takeaway": tk})


@bp.post("/api/review/day/<string:date_str>/takeaways/regenerate")
@login_required
def api_regenerate_day_takeaways(date_str: str):
    day_d = parse_ymd(date_str)
    if day_d is None:
        return jsonify({"error": "Date must be in YYYY-MM-DD format."}), 400
    stats = regenerate_day_takeaways(current_user, day_d)
    return jsonify(stats)


@bp.get("/api/review/calendar")
@login_required
def api_review_calendar():
    finalize_expired_attempts(current_user.id)
    payload = get_review_calendar(current_user, month_str=request.args.get("month", ""))
    return _etag_json_response(payload)

