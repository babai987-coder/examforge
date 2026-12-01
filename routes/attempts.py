"""Blueprint routes for ExamForge."""

from __future__ import annotations

import random
from datetime import timedelta

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from models import (
    Attempt,
    Exam,
    Question,
    Response,
    db,
    utcnow,
)
from schemas import (
    AutosaveSchema,
)
from routes.helpers import (
    GRACE_PERIOD_SEC,
    _finalize_attempt_obj,
    finalize_expired_attempts,
)

bp = Blueprint('attempts', __name__)


@bp.post("/api/exams/<int:exam_id>/attempts")
@login_required
def start_or_resume_attempt(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    data = request.get_json(silent=True) or {}
    if not data.get("force_new", False):
        existing = Attempt.query.filter_by(user_id=current_user.id, exam_id=exam.id, status="in_progress", is_retry=False).first()
        if existing:
            return jsonify({"attempt_id": existing.id, "resumed": True})

    now = utcnow()
    active_qs = [q for q in exam.questions if q.deleted_at is None]
    attempt = Attempt(
        user_id=current_user.id,
        exam_id=exam.id,
        started_at=now,
        ends_at=now + timedelta(minutes=exam.duration_min),
        status="in_progress",
        max_score=round(len(active_qs) * float(exam.marks_correct), 2),
        remaining_sec=exam.duration_min * 60,
        is_retry=False,
    )
    try:
        db.session.add(attempt)
        db.session.flush()
        for q in active_qs:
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
        return jsonify({"attempt_id": attempt.id, "resumed": False}), 201
    except IntegrityError:
        db.session.rollback()
        existing = Attempt.query.filter_by(user_id=current_user.id, exam_id=exam.id, status="in_progress", is_retry=False).first()
        if existing:
            return jsonify({"attempt_id": existing.id, "resumed": True})
        raise

@bp.get("/api/attempts")
@login_required
def list_attempts():
    finalize_expired_attempts(current_user.id)
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
    pag = (
        Attempt.query.options(joinedload(Attempt.exam))
        .filter_by(user_id=current_user.id)
        .order_by(Attempt.started_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    att_ids = [a.id for a in pag.items]
    stats: dict[int, tuple[int, int, int, int, int, int]] = {}
    if att_ids:
        for aid, tot, att_c, corr_c, wr_c, un_c, key_c in (
            db.session.query(
                Response.attempt_id,
                func.count(Response.id),
                func.sum(case((Response.chosen_option.isnot(None), 1), else_=0)),
                func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
                func.sum(case(((Response.chosen_option.isnot(None)) & (Response.is_correct.is_(False)), 1), else_=0)),
                func.sum(case(((Response.chosen_option.isnot(None)) & (Response.is_correct.is_(None)), 1), else_=0)),
                func.sum(case((Question.correct_option.isnot(None), 1), else_=0)),
            )
            .join(Question, Response.question_id == Question.id)
            .filter(Response.attempt_id.in_(att_ids))
            .group_by(Response.attempt_id)
            .all()
        ):
            stats[aid] = (int(tot or 0), int(att_c or 0), int(corr_c or 0), int(wr_c or 0), int(un_c or 0), int(key_c or 0))

    out = []
    for a in pag.items:
        tot, att_c, corr_c, wr_c, un_c, key_c = stats.get(a.id, (0, 0, 0, 0, 0, 0))
        out.append({
            "id": a.id,
            "user_id": a.user_id,
            "exam_id": a.exam_id,
            "exam_title": a.exam.title if a.exam else "",
            "exam_type": a.exam.type if a.exam else "1h",
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "ends_at": a.ends_at.isoformat() if a.ends_at else None,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "status": a.status,
            "score": round(float(a.score or 0.0), 2),
            "max_score": round(float(a.max_score or 0.0), 2),
            "time_spent_sec": a.time_spent_sec,
            "remaining_sec": a.authoritative_remaining_sec(),
            "tab_switches": a.tab_switches,
            "is_retry": a.is_retry,
            "attempted_count": att_c,
            "correct_count": corr_c,
            "wrong_count": wr_c,
            "skipped_count": max(0, tot - att_c),
            "unscored_count": un_c,
            "has_answer_key": key_c > 0,
            "total_questions": tot,
        })
    return jsonify({"attempts": out, "total": pag.total})

@bp.get("/api/attempts/<int:attempt_id>")
@login_required
def get_attempt(attempt_id: int):
    finalize_expired_attempts(current_user.id)
    attempt = (
        Attempt.query.options(
            joinedload(Attempt.exam),
            selectinload(Attempt.responses)
            .joinedload(Response.question)
            .selectinload(Question.note_rel),
            selectinload(Attempt.responses)
            .joinedload(Response.question)
            .joinedload(Question.exam),
        )
        .filter_by(id=attempt_id, user_id=current_user.id)
        .first()
    )
    if not attempt:
        return jsonify({"error": "Attempt not found."}), 404
    exam = attempt.exam
    include_answer = attempt.status == "submitted"

    # Build question list from attempt.responses so cross-exam retry quizzes work seamlessly
    ordered_resps = [r for r in attempt.responses if r.question and r.question.deleted_at is None]
    if exam.shuffle_questions and attempt.status == "in_progress" and not attempt.is_retry:
        random.Random(attempt.id).shuffle(ordered_resps)
    else:
        ordered_resps.sort(key=lambda r: (r.question.number, r.id))

    questions_out = []
    for r in ordered_resps:
        qd = r.question.to_dict(include_answer=include_answer)
        qd["response"] = r.to_dict()
        questions_out.append(qd)

    return jsonify({"attempt": attempt.to_dict(), "exam": exam.to_dict(), "questions": questions_out})

@bp.post("/api/attempts/<int:attempt_id>/autosave")
@login_required
def autosave_attempt(attempt_id: int):
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.status == "submitted":
        return jsonify({"expired": True, "attempt": attempt.to_dict()})

    now = utcnow()
    if attempt.ends_at and now > attempt.ends_at + timedelta(seconds=GRACE_PERIOD_SEC):
        _finalize_attempt_obj(attempt, submitted_at=attempt.ends_at)
        db.session.commit()
        return jsonify({"expired": True, "attempt": attempt.to_dict()})

    body = AutosaveSchema.model_validate(request.get_json(silent=True) or {})
    if body.time_spent_sec is not None:
        attempt.time_spent_sec = body.time_spent_sec
    if body.tab_switches is not None:
        attempt.tab_switches = body.tab_switches
    attempt.remaining_sec = attempt.authoritative_remaining_sec()

    resp_map = {r.question_id: r for r in attempt.responses}
    for item in body.responses:
        r = resp_map.get(item.question_id)
        if not r:
            continue
        if item.rev <= (r.rev or 0):
            continue
        r.rev = item.rev
        r.chosen_option = item.chosen_option or None
        r.marked = item.marked
        r.status = item.status
        r.time_spent_sec = item.time_spent_sec

    db.session.commit()
    return jsonify({
        "saved": True,
        "expired": False,
        "remaining_sec": attempt.authoritative_remaining_sec(),
        "server_now": utcnow().isoformat(),
    })

@bp.post("/api/attempts/<int:attempt_id>/submit")
@login_required
def submit_attempt(attempt_id: int):
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.status == "submitted":
        return jsonify({
            "attempt": attempt.to_dict(),
            "has_answer_key": any(bool(r.question and r.question.correct_option) for r in attempt.responses),
            "is_personal_best": False,
        })

    now = utcnow()
    within_grace = not attempt.ends_at or now <= attempt.ends_at + timedelta(seconds=GRACE_PERIOD_SEC)
    body = AutosaveSchema.model_validate(request.get_json(silent=True) or {})

    if within_grace:
        if body.time_spent_sec is not None:
            attempt.time_spent_sec = body.time_spent_sec
        if body.tab_switches is not None:
            attempt.tab_switches = body.tab_switches
        if body.responses:
            resp_map = {r.question_id: r for r in attempt.responses}
            for item in body.responses:
                r = resp_map.get(item.question_id)
                if r and item.rev >= (r.rev or 0):
                    r.rev = item.rev
                    r.chosen_option = item.chosen_option or None
                    r.marked = item.marked
                    r.status = item.status
                    r.time_spent_sec = item.time_spent_sec

    prev_best = None
    if not attempt.is_retry:
        prev_best = (
            db.session.query(db.func.max(Attempt.score))
            .filter(
                Attempt.user_id == current_user.id,
                Attempt.exam_id == attempt.exam_id,
                Attempt.status == "submitted",
                Attempt.is_retry.is_(False),
                Attempt.id != attempt.id,
            )
            .scalar()
        )

    _finalize_attempt_obj(attempt, submitted_at=now if within_grace else attempt.ends_at)
    db.session.commit()

    has_key = any(bool(r.question and r.question.correct_option) for r in attempt.responses)
    is_personal_best = bool(not attempt.is_retry and has_key and (prev_best is None or attempt.score > prev_best))
    return jsonify({"attempt": attempt.to_dict(), "has_answer_key": has_key, "is_personal_best": is_personal_best})

# ------------------------------------------------------------------
# Answer Key, Solutions & Questions
# ------------------------------------------------------------------
