"""Blueprint routes for ExamForge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from models import (
    Attempt,
    ErrorEntry,
    Exam,
    Note,
    Question,
    QuestionGroup,
    Response,
    db,
    utcnow,
)
from schemas import (
    RetryErrorsSchema,
    UpdateErrorSchema,
)
from services.analytics import (
    get_zone,
)
from services.error_entries import apply_wrong_attempt_error_filter
from services.grading import resolve_question_marks
from routes.helpers import (
    DURATION_MAP,
    finalize_expired_attempts,
)

bp = Blueprint('errors', __name__)


@bp.get("/api/errors")
@login_required
def list_errors():
    finalize_expired_attempts(current_user.id)
    exam_type = request.args.get("type", "all")
    subject = request.args.get("subject", "").strip()
    status = request.args.get("status", "").strip()
    tag = request.args.get("tag", "").strip()
    topic_path = request.args.get("topic_path", "").strip()
    qtag = request.args.get("qtag", "").strip()
    year_raw = request.args.get("year", "").strip()
    source_q = request.args.get("source", "").strip()
    query_text = request.args.get("q", "").strip()
    due_today = request.args.get("due_today") == "1"
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(200, max(1, request.args.get("per_page", 100, type=int)))

    q = apply_wrong_attempt_error_filter(
        ErrorEntry.query.join(Question, ErrorEntry.question_id == Question.id)
        .join(Exam, Question.exam_id == Exam.id)
        .options(
            joinedload(ErrorEntry.question).joinedload(Question.exam),
            joinedload(ErrorEntry.question).selectinload(Question.note_rel),
        )
        .filter(ErrorEntry.user_id == current_user.id, Question.deleted_at.is_(None), Exam.deleted_at.is_(None))
        .order_by(ErrorEntry.created_at.desc())
    )
    if exam_type in DURATION_MAP:
        q = q.filter(ErrorEntry.exam_type == exam_type)
    if status:
        q = q.filter(ErrorEntry.status == status)
    if tag:
        q = q.filter(ErrorEntry.reason_tag == tag)
    if subject:
        q = q.filter(func.lower(Question.subject) == subject.lower())
    if topic_path:
        q = q.filter(Question.topic_path.ilike(f"{topic_path}%"))
    if qtag:
        q = q.filter(Question.tags_json.ilike(f'%"{qtag}"%'))
    if year_raw and year_raw.isdigit():
        q = q.filter(Question.year == int(year_raw))
    if source_q:
        q = q.filter(Question.source.ilike(f"%{source_q}%"))
    if query_text:
        like_pat = f"%{query_text}%"
        q = q.filter(
            or_(
                Question.text.ilike(like_pat),
                Question.subject.ilike(like_pat),
                Question.topic.ilike(like_pat),
                Question.topic_path.ilike(like_pat),
                Question.explanation.ilike(like_pat),
                Question.correct_option.ilike(like_pat),
                Exam.title.ilike(like_pat),
                ErrorEntry.note.ilike(like_pat),
            )
        )
    if due_today:
        tz = get_zone(current_user.timezone)
        today_local = datetime.now(timezone.utc).astimezone(tz).date()
        local_eod_utc = datetime.combine(today_local + timedelta(days=1), datetime.min.time(), tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
        q = q.filter(
            ErrorEntry.status != "Mastered",
            or_(ErrorEntry.next_review_at.is_(None), ErrorEntry.next_review_at < local_eod_utc),
        )

    pag = q.paginate(page=page, per_page=per_page, error_out=False)

    # Batch-load linked responses and shared groups in two queries (zero N+1)
    pairs = [(e.last_attempt_id or e.attempt_id, e.question_id) for e in pag.items]
    resp_map: dict[tuple[int, int], Response] = {}
    if pairs:
        att_ids = list({p[0] for p in pairs})
        q_ids = list({p[1] for p in pairs})
        for r in Response.query.filter(Response.attempt_id.in_(att_ids), Response.question_id.in_(q_ids)).all():
            resp_map[(r.attempt_id, r.question_id)] = r

    grp_map: dict[tuple[int, str], QuestionGroup] = {}
    grp_exam_ids = list({e.question.exam_id for e in pag.items if e.question and e.question.group_id})
    if grp_exam_ids:
        for grp in QuestionGroup.query.filter(QuestionGroup.exam_id.in_(grp_exam_ids)).all():
            grp_map[(grp.exam_id, grp.group_key)] = grp
            grp_map[(grp.exam_id, str(grp.id))] = grp

    return jsonify({
        "errors": [
            e.to_dict(
                resp=resp_map.get((e.last_attempt_id or e.attempt_id, e.question_id)),
                group=grp_map.get((e.question.exam_id, e.question.group_id)) if e.question and e.question.group_id else None,
            )
            for e in pag.items
        ],
        "total": pag.total,
        "page": page,
    })

@bp.patch("/api/errors/<int:error_id>")
@login_required
def update_error(error_id: int):
    entry = ErrorEntry.query.filter_by(id=error_id, user_id=current_user.id).first()
    if not entry:
        return jsonify({"error": "Error entry not found."}), 404
    body = UpdateErrorSchema.model_validate(request.get_json(silent=True) or {})
    if body.reason_tag is not None:
        entry.reason_tag = body.reason_tag or None
    if body.status is not None:
        entry.status = body.status
    if body.note is not None:
        entry.note = body.note
        if entry.question:
            if entry.question.note_rel:
                entry.question.note_rel.text = entry.note
                entry.question.note_rel.deleted_at = None
            else:
                db.session.add(Note(user_id=current_user.id, question_id=entry.question.id, text=entry.note))
    db.session.commit()
    return jsonify({"error_entry": entry.to_dict()})

@bp.post("/api/errors/retry")
@login_required
def create_retry_quiz():
    body = RetryErrorsSchema.model_validate(request.get_json(silent=True) or {})
    query = apply_wrong_attempt_error_filter(ErrorEntry.query.filter_by(user_id=current_user.id))
    if body.error_ids:
        query = query.filter(ErrorEntry.id.in_(body.error_ids))
    elif body.exam_type in DURATION_MAP:
        query = query.filter(ErrorEntry.exam_type == body.exam_type, ErrorEntry.status != "Mastered")
    else:
        query = query.filter(ErrorEntry.status != "Mastered")

    entries = query.options(joinedload(ErrorEntry.question).joinedload(Question.exam)).all()
    unique_questions: list[Question] = []
    seen_qids: set[int] = set()
    for e in entries:
        if (
            e.question
            and e.question.deleted_at is None
            and e.question.exam
            and e.question.exam.deleted_at is None
            and e.question.id not in seen_qids
        ):
            seen_qids.add(e.question.id)
            unique_questions.append(e.question)

    if not unique_questions:
        return jsonify({"error": "No unresolved error questions available to practice right now."}), 400

    base_exam = unique_questions[0].exam
    now = utcnow()
    rem_sec = max(len(unique_questions) * 90, 300)
    attempt = Attempt(
        user_id=current_user.id,
        exam_id=base_exam.id,
        started_at=now,
        ends_at=now + timedelta(seconds=rem_sec),
        status="in_progress",
        max_score=round(sum(resolve_question_marks(q, q.exam)[0] for q in unique_questions), 2),
        remaining_sec=rem_sec,
        is_retry=True,
    )
    db.session.add(attempt)
    db.session.flush()

    for q in unique_questions:
        db.session.add(
            Response(
                user_id=current_user.id,
                attempt_id=attempt.id,
                question_id=q.id,
                status="not_visited",
                marked=False,
                time_spent_sec=0,
                rev=0,
            )
        )
    db.session.commit()
    return jsonify({"attempt_id": attempt.id, "question_count": len(unique_questions)}), 201

