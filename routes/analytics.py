"""Blueprint routes for ExamForge."""

from __future__ import annotations


from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload

from models import (
    Exam,
    Note,
    Question,
)
from services.analytics import (
    get_attempt_deep_analysis,
    get_dashboard_summary,
)
from routes.helpers import (
    finalize_expired_attempts,
)

bp = Blueprint('analytics', __name__)


@bp.get("/api/analytics/summary")
@login_required
def analytics_summary():
    finalize_expired_attempts(current_user.id)
    exam_type = request.args.get("type", "all")
    return jsonify(get_dashboard_summary(current_user.id, exam_type, current_user.timezone))

@bp.get("/api/analytics/attempt/<int:attempt_id>")
@login_required
def analytics_attempt(attempt_id: int):
    return jsonify(get_attempt_deep_analysis(attempt_id, current_user.id))

@bp.get("/api/search")
@login_required
def global_search():
    q_str = (request.args.get("q") or "").strip()
    if not q_str:
        return jsonify({"results": []})
    like_pat = f"%{q_str}%"
    rows = (
        Question.query.join(Exam, Question.exam_id == Exam.id)
        .outerjoin(Note, Question.id == Note.question_id)
        .options(joinedload(Question.exam), selectinload(Question.note_rel))
        .filter(
            Exam.user_id == current_user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            or_(
                Question.text.ilike(like_pat),
                Question.subject.ilike(like_pat),
                Question.topic.ilike(like_pat),
                Note.text.ilike(like_pat),
            ),
        )
        .limit(40)
        .all()
    )
    results = []
    for q in rows:
        note_txt = q.note_rel.text if q.note_rel and q.note_rel.deleted_at is None else ""
        results.append({
            "question_id": q.id,
            "exam_id": q.exam_id,
            "exam_title": q.exam.title if q.exam else "",
            "number": q.number,
            "subject": q.subject,
            "topic": q.topic,
            "text": q.text,
            "note": note_txt,
            "starred": q.starred,
        })
    return jsonify({"results": results})

