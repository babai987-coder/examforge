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
    topic_path = (request.args.get("topic_path") or "").strip()
    tag = (request.args.get("tag") or "").strip()
    year_raw = (request.args.get("year") or "").strip()
    source_q = (request.args.get("source") or "").strip()

    if not any([q_str, topic_path, tag, year_raw, source_q]):
        return jsonify({"results": []})

    query = (
        Question.query.join(Exam, Question.exam_id == Exam.id)
        .outerjoin(Note, Question.id == Note.question_id)
        .options(joinedload(Question.exam), selectinload(Question.note_rel))
        .filter(
            Exam.user_id == current_user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
        )
    )
    if q_str:
        like_pat = f"%{q_str}%"
        query = query.filter(
            or_(
                Question.text.ilike(like_pat),
                Question.subject.ilike(like_pat),
                Question.topic.ilike(like_pat),
                Question.topic_path.ilike(like_pat),
                Note.text.ilike(like_pat),
            )
        )
    if topic_path:
        query = query.filter(
            or_(
                Question.topic_path.ilike(f"{topic_path}%"),
                Question.topic_path.ilike(f"%{topic_path}%"),
                Question.subject.ilike(f"%{topic_path}%"),
            )
        )
    if tag:
        query = query.filter(Question.tags_json.ilike(f'%"{tag}"%'))
    if year_raw and year_raw.isdigit():
        query = query.filter(Question.year == int(year_raw))
    if source_q:
        query = query.filter(Question.source.ilike(f"%{source_q}%"))

    rows = query.limit(50).all()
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
            "topic_path": q.topic_path,
            "tags": q.tags,
            "year": q.year,
            "source": q.source,
            "text": q.text,
            "note": note_txt,
            "starred": q.starred,
        })
    return jsonify({"results": results})

