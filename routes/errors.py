"""Blueprint routes for ExamForge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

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
    attempt_id_filter = request.args.get("attempt_id", type=int)
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(200, max(1, request.args.get("per_page", 100, type=int)))

    att_q_ids: list[int] | None = None
    att_exam_id: int | None = None
    if attempt_id_filter:
        target_att = Attempt.query.filter_by(id=attempt_id_filter, user_id=current_user.id).first()
        if not target_att:
            return jsonify({"errors": [], "total": 0, "page": page})
        att_exam_id = target_att.exam_id
        att_q_ids = [
            qid for (qid,) in db.session.query(Response.question_id).filter(Response.attempt_id == target_att.id).all()
        ]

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
    if attempt_id_filter:
        q = q.filter(
            or_(
                ErrorEntry.attempt_id == attempt_id_filter,
                ErrorEntry.last_attempt_id == attempt_id_filter,
            )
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

    pag = q.paginate(page=page, per_page=max(per_page, 200), error_out=False)
    wrong_items = list(pag.items)
    seen_qids = {e.question_id for e in wrong_items}

    # Include Starred questions from Answers & Solutions (even if answered right or skipped)
    star_q = (
        Question.query.join(Exam, Question.exam_id == Exam.id)
        .options(joinedload(Question.exam), selectinload(Question.note_rel))
        .filter(
            Exam.user_id == current_user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            Question.starred.is_(True),
        )
    )
    if seen_qids:
        star_q = star_q.filter(Question.id.notin_(seen_qids))
    if attempt_id_filter:
        if att_q_ids:
            star_q = star_q.filter(Question.id.in_(att_q_ids))
        elif att_exam_id:
            star_q = star_q.filter(Question.exam_id == att_exam_id)
        else:
            star_q = star_q.filter(Question.id == -1)
    if exam_type in DURATION_MAP:
        star_q = star_q.filter(Exam.type == exam_type)
    if subject:
        star_q = star_q.filter(func.lower(Question.subject) == subject.lower())
    if topic_path:
        star_q = star_q.filter(Question.topic_path.ilike(f"{topic_path}%"))
    if qtag:
        star_q = star_q.filter(Question.tags_json.ilike(f'%"{qtag}"%'))
    if year_raw and year_raw.isdigit():
        star_q = star_q.filter(Question.year == int(year_raw))
    if source_q:
        star_q = star_q.filter(Question.source.ilike(f"%{source_q}%"))
    if query_text:
        like_pat = f"%{query_text}%"
        star_q = star_q.filter(
            or_(
                Question.text.ilike(like_pat),
                Question.subject.ilike(like_pat),
                Question.topic.ilike(like_pat),
                Question.topic_path.ilike(like_pat),
                Question.explanation.ilike(like_pat),
                Question.correct_option.ilike(like_pat),
                Exam.title.ilike(like_pat),
            )
        )
    starred_questions = star_q.order_by(Question.id.desc()).limit(200).all()
    starred_qids = [sq.id for sq in starred_questions]

    star_entry_map: dict[int, ErrorEntry] = {}
    star_resp_map: dict[int, Response] = {}
    if starred_qids:
        for se in ErrorEntry.query.filter(
            ErrorEntry.user_id == current_user.id,
            ErrorEntry.question_id.in_(starred_qids),
        ).all():
            star_entry_map[se.question_id] = se
        star_resps = (
            Response.query.join(Attempt, Response.attempt_id == Attempt.id)
            .filter(
                Response.user_id == current_user.id,
                Response.question_id.in_(starred_qids),
            )
            .order_by(Attempt.is_retry.asc(), Attempt.submitted_at.desc(), Response.id.desc())
            .all()
        )
        for sr in star_resps:
            if sr.question_id not in star_resp_map:
                star_resp_map[sr.question_id] = sr

    # Batch-load linked responses and shared groups in two queries (zero N+1)
    pairs = [(e.last_attempt_id or e.attempt_id, e.question_id) for e in wrong_items]
    resp_map: dict[tuple[int, int], Response] = {}
    if pairs:
        att_ids = list({p[0] for p in pairs})
        q_ids = list({p[1] for p in pairs})
        for r in Response.query.filter(Response.attempt_id.in_(att_ids), Response.question_id.in_(q_ids)).all():
            resp_map[(r.attempt_id, r.question_id)] = r

    grp_map: dict[tuple[int, str], QuestionGroup] = {}
    grp_exam_ids = list(
        {e.question.exam_id for e in wrong_items if e.question and e.question.group_id}
        | {sq.exam_id for sq in starred_questions if sq.group_id}
    )
    if grp_exam_ids:
        for grp in QuestionGroup.query.filter(QuestionGroup.exam_id.in_(grp_exam_ids)).all():
            grp_map[(grp.exam_id, grp.group_key)] = grp
            grp_map[(grp.exam_id, str(grp.id))] = grp

    combined_dicts = [
        e.to_dict(
            resp=resp_map.get((e.last_attempt_id or e.attempt_id, e.question_id)),
            group=grp_map.get((e.question.exam_id, e.question.group_id)) if e.question and e.question.group_id else None,
        )
        for e in wrong_items
    ]

    local_eod_utc = None
    if due_today:
        tz = get_zone(current_user.timezone)
        today_local = datetime.now(timezone.utc).astimezone(tz).date()
        local_eod_utc = (
            datetime.combine(today_local + timedelta(days=1), datetime.min.time(), tzinfo=tz)
            .astimezone(timezone.utc)
            .replace(tzinfo=None)
        )

    for sq in starred_questions:
        se = star_entry_map.get(sq.id)
        sr = star_resp_map.get(sq.id)
        eff_status = se.status if se else "Unresolved"
        eff_tag = (se.reason_tag or "") if se else ""
        eff_next_rev = se.next_review_at if se else None
        if status and eff_status != status:
            continue
        if tag and eff_tag != tag:
            continue
        if due_today and (eff_status == "Mastered" or (eff_next_rev is not None and eff_next_rev >= local_eod_utc)):
            continue
        grp = grp_map.get((sq.exam_id, sq.group_id)) if sq.group_id else None
        note_txt = (se.note if se else "") or (sq.note_rel.text if sq.note_rel and sq.note_rel.deleted_at is None else "")
        created_dt = (se.created_at if se and se.created_at else None) or (sq.exam.created_at if sq.exam else None) or sq.created_at
        combined_dicts.append({
            "id": se.id if se else None,
            "question_id": sq.id,
            "attempt_id": (se.last_attempt_id or se.attempt_id) if se else (sr.attempt_id if sr else None),
            "last_attempt_id": (se.last_attempt_id or se.attempt_id) if se else (sr.attempt_id if sr else None),
            "miss_count": int(se.miss_count or 1) if se else 0,
            "first_missed_at": se.first_missed_at.isoformat() if se and se.first_missed_at else None,
            "exam_id": sq.exam_id,
            "exam_title": sq.exam.title if sq.exam else "",
            "exam_type": sq.exam.type if sq.exam else "1h",
            "reason_tag": eff_tag,
            "status": eff_status,
            "note": note_txt,
            "next_review_at": eff_next_rev.isoformat() if eff_next_rev else None,
            "times_retried": int(se.times_retried or 0) if se else 0,
            "created_at": created_dt.isoformat() if created_dt else None,
            "chosen_option": sr.chosen_option if sr else None,
            "answer_text": sr.answer_text if sr else None,
            "response_status": sr.status if sr else None,
            "response_id": sr.id if sr else None,
            "override_correct": sr.override_correct if sr else None,
            "is_correct": sr.is_correct if sr else None,
            "is_starred": True,
            "is_wrong_attempt": False,
            "time_spent_sec": sr.time_spent_sec if sr else 0,
            "group": grp.to_dict() if grp else None,
            "question": sq.to_dict(include_answer=True),
        })

    combined_dicts.sort(key=lambda item: (item.get("created_at") or "", int(item.get("question_id") or 0)), reverse=True)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page

    return jsonify({
        "errors": combined_dicts[start_idx:end_idx],
        "total": len(combined_dicts),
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

@bp.patch("/api/errors/question/<int:question_id>")
@login_required
def update_error_by_question(question_id: int):
    """Save status/reason/note for a starred question in Error Analysis even without an existing ErrorEntry row."""
    q = (
        Question.query.join(Exam, Question.exam_id == Exam.id)
        .filter(
            Question.id == question_id,
            Exam.user_id == current_user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
        )
        .first()
    )
    if not q:
        return jsonify({"error": "Question not found."}), 404
    body = UpdateErrorSchema.model_validate(request.get_json(silent=True) or {})
    if body.note is not None:
        if q.note_rel:
            q.note_rel.text = body.note
            q.note_rel.deleted_at = None
        else:
            db.session.add(Note(user_id=current_user.id, question_id=q.id, text=body.note))

    entry = ErrorEntry.query.filter_by(user_id=current_user.id, question_id=q.id).first()
    if entry is None:
        resp = (
            Response.query.join(Attempt, Response.attempt_id == Attempt.id)
            .filter(Response.user_id == current_user.id, Response.question_id == q.id)
            .order_by(Attempt.submitted_at.desc(), Response.id.desc())
            .first()
        )
        att_id = resp.attempt_id if resp else None
        if att_id is None:
            att = (
                Attempt.query.filter_by(user_id=current_user.id, exam_id=q.exam_id)
                .order_by(Attempt.started_at.desc(), Attempt.id.desc())
                .first()
            )
            att_id = att.id if att else None
        if att_id is not None:
            entry = ErrorEntry(
                user_id=current_user.id,
                question_id=q.id,
                attempt_id=att_id,
                last_attempt_id=att_id,
                miss_count=0,
                first_missed_at=utcnow(),
                exam_type=q.exam.type if q.exam else "1h",
                status="Unresolved",
                times_retried=0,
            )
            db.session.add(entry)
    if entry is not None:
        if body.reason_tag is not None:
            entry.reason_tag = body.reason_tag or None
        if body.status is not None:
            entry.status = body.status
        if body.note is not None:
            entry.note = body.note
    db.session.commit()
    return jsonify({"error_entry": entry.to_dict() if entry is not None else {"question_id": q.id, "note": body.note or ""}})

@bp.post("/api/errors/retry")
@login_required
def create_retry_quiz():
    body = RetryErrorsSchema.model_validate(request.get_json(silent=True) or {})
    unique_questions: list[Question] = []
    seen_qids: set[int] = set()

    query = apply_wrong_attempt_error_filter(ErrorEntry.query.filter_by(user_id=current_user.id))
    has_explicit = bool(body.error_ids or body.question_ids)
    if body.error_ids:
        query = query.filter(ErrorEntry.id.in_(body.error_ids))
    elif has_explicit:
        query = None
    elif body.exam_type in DURATION_MAP:
        query = query.filter(ErrorEntry.exam_type == body.exam_type, ErrorEntry.status != "Mastered")
    else:
        query = query.filter(ErrorEntry.status != "Mastered")

    if query is not None:
        entries = query.options(joinedload(ErrorEntry.question).joinedload(Question.exam)).all()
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

    if body.error_ids:
        starred_from_eids = (
            ErrorEntry.query.join(Question, ErrorEntry.question_id == Question.id)
            .join(Exam, Question.exam_id == Exam.id)
            .options(joinedload(ErrorEntry.question).joinedload(Question.exam))
            .filter(
                ErrorEntry.user_id == current_user.id,
                ErrorEntry.id.in_(body.error_ids),
                Question.starred.is_(True),
                Question.deleted_at.is_(None),
                Exam.deleted_at.is_(None),
            )
            .all()
        )
        for e in starred_from_eids:
            if e.question and e.question.id not in seen_qids:
                seen_qids.add(e.question.id)
                unique_questions.append(e.question)

    if body.question_ids:
        extra_qs = (
            Question.query.join(Exam, Question.exam_id == Exam.id)
            .options(joinedload(Question.exam))
            .filter(
                Question.id.in_(body.question_ids),
                Exam.user_id == current_user.id,
                Exam.deleted_at.is_(None),
                Question.deleted_at.is_(None),
            )
            .all()
        )
        for q in extra_qs:
            if q.id not in seen_qids:
                seen_qids.add(q.id)
                unique_questions.append(q)
    elif not has_explicit:
        star_qs = (
            Question.query.join(Exam, Question.exam_id == Exam.id)
            .options(joinedload(Question.exam))
            .filter(
                Exam.user_id == current_user.id,
                Exam.deleted_at.is_(None),
                Question.deleted_at.is_(None),
                Question.starred.is_(True),
            )
        )
        if body.exam_type in DURATION_MAP:
            star_qs = star_qs.filter(Exam.type == body.exam_type)
        for q in star_qs.all():
            if q.id not in seen_qids:
                seen_qids.add(q.id)
                unique_questions.append(q)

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

