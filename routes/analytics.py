"""Blueprint routes for ExamForge."""

from __future__ import annotations


from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload

from models import (
    ArenaDailyNote,
    Attempt,
    Exam,
    Note,
    Question,
    Response,
    Takeaway,
    db,
)
from services.analytics import (
    get_attempt_deep_analysis,
    get_dashboard_summary,
)
from services.review import attempt_local_date, get_zone, to_local_date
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
    tz = get_zone(current_user.timezone)
    exam_ids = list({q.exam_id for q in rows if q.exam_id})
    latest_attempt_by_exam = {}
    if exam_ids:
        att_rows = (
            Attempt.query.filter(
                Attempt.user_id == current_user.id,
                Attempt.exam_id.in_(exam_ids),
                Attempt.status == "submitted",
            )
            .order_by(Attempt.submitted_at.desc(), Attempt.id.desc())
            .all()
        )
        for att in att_rows:
            if att.exam_id not in latest_attempt_by_exam:
                latest_attempt_by_exam[att.exam_id] = att

    results = []
    for q in rows:
        note_txt = q.note_rel.text if q.note_rel and q.note_rel.deleted_at is None else ""
        att = latest_attempt_by_exam.get(q.exam_id)
        results.append({
            "result_type": "question",
            "question_id": q.id,
            "exam_id": q.exam_id,
            "attempt_id": att.id if att else None,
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
            "url": f"/solutions/{att.id}?q={q.id}" if att else "/solutions",
        })

    if q_str:
        like_pat = f"%{q_str}%"
        tk_joined = (
            db.session.query(Takeaway, Question, Exam)
            .join(Question, Takeaway.question_id == Question.id)
            .join(Exam, Question.exam_id == Exam.id)
            .filter(
                Takeaway.user_id == current_user.id,
                Takeaway.excluded.is_(False),
                Takeaway.text.ilike(like_pat),
                Exam.user_id == current_user.id,
                Exam.deleted_at.is_(None),
                Question.deleted_at.is_(None),
            )
            .order_by(Takeaway.updated_at.desc(), Takeaway.id.desc())
            .limit(15)
            .all()
        )
        tk_qids = [tk.question_id for tk, _, _ in tk_joined]
        tk_date_by_qid = {}
        if tk_qids:
            resp_att_rows = (
                Response.query.join(Attempt, Response.attempt_id == Attempt.id)
                .options(joinedload(Response.attempt))
                .filter(
                    Response.user_id == current_user.id,
                    Response.question_id.in_(tk_qids),
                    Attempt.user_id == current_user.id,
                    Attempt.status == "submitted",
                )
                .order_by(Attempt.submitted_at.desc(), Attempt.id.desc())
                .all()
            )
            for resp in resp_att_rows:
                if resp.question_id not in tk_date_by_qid and resp.attempt:
                    tk_date_by_qid[resp.question_id] = attempt_local_date(resp.attempt, current_user.timezone).isoformat()

        for tk, q_obj, ex_obj in tk_joined:
            day_str = tk_date_by_qid.get(tk.question_id)
            if not day_str and q_obj is not None:
                dt = q_obj.starred_at or q_obj.created_at or (ex_obj.created_at if ex_obj else None)
                if dt is not None:
                    day_str = to_local_date(dt, tz).isoformat()
            if not day_str:
                day_str = to_local_date(tk.updated_at, tz).isoformat()
            results.append({
                "result_type": "takeaway",
                "takeaway_id": tk.id,
                "question_id": tk.question_id,
                "date": day_str,
                "title": f"Q{q_obj.number} · {q_obj.subject or 'General'}" if q_obj else "Takeaway",
                "exam_title": ex_obj.title if ex_obj else "",
                "subject": q_obj.subject if q_obj else "",
                "topic": q_obj.topic if q_obj else "",
                "text": tk.text,
                "snippet": tk.text,
                "url": f"/day/{day_str}",
            })

        dn_rows = (
            ArenaDailyNote.query.filter(
                ArenaDailyNote.user_id == current_user.id,
                or_(
                    ArenaDailyNote.content_md.ilike(like_pat),
                    ArenaDailyNote.title.ilike(like_pat),
                ),
            )
            .order_by(ArenaDailyNote.local_date.desc(), ArenaDailyNote.id.desc())
            .limit(15)
            .all()
        )
        for dn in dn_rows:
            snippet = (dn.content_md or dn.title or "").strip().replace("\n", " ")[:200]
            results.append({
                "result_type": "day_note",
                "note_id": dn.id,
                "date": dn.local_date,
                "title": dn.title or f"Day note · {dn.local_date}",
                "is_day_note": bool(dn.is_day_note),
                "text": snippet,
                "snippet": snippet,
                "url": f"/day/{dn.local_date}",
            })

    return jsonify({"results": results})

