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
    ErrorEntry,
    Exam,
    Question,
    Response,
    db,
    utcnow,
)
from schemas import (
    CHOICE_QUESTION_TYPES,
    AutosaveSchema,
    OverrideResponseSchema,
    SelfReviewSchema,
)
from routes.helpers import (
    GRACE_PERIOD_SEC,
    _finalize_attempt_obj,
    finalize_expired_attempts,
    score_attempt_responses,
    sync_error_entries_for_attempt,
)
from services.grading import OPEN_QUESTION_TYPES, TYPED_QUESTION_TYPES, evaluate_question_response, resolve_question_marks
from services.grading_stem import compute_rubric_keyword_hints

bp = Blueprint('attempts', __name__)


def _clean_chosen_for_question(question: Question | None, raw_val: str | None) -> str | None:
    qtype = (question.question_type if question else None) or "single_correct"
    if qtype in OPEN_QUESTION_TYPES:
        return None
    if raw_val is None:
        return None
    if qtype in TYPED_QUESTION_TYPES:
        parts = str(raw_val).split(";;")
        for part in parts:
            if len(part) > 500:
                q_lbl = f"Q{question.number} " if question else ""
                raise ValueError(f"{q_lbl}typed answer exceeds 500 characters per blank.")
        return str(raw_val) if any(p.strip() for p in parts) else None
    s = str(raw_val).strip()
    if len(s) > 60:
        raise ValueError("Choice answer must be 60 characters or fewer.")
    return s or None


def _clean_answer_attachments(raw_atts: list[dict] | None) -> list[dict]:
    if not raw_atts or not isinstance(raw_atts, list):
        return []
    cleaned: list[dict] = []
    for item in raw_atts[:5]:
        if not isinstance(item, dict):
            continue
        akey = str(item.get("asset_key") or "").strip()[:128]
        if not akey:
            continue
        cleaned.append(
            {
                "asset_key": akey,
                "storage": "server" if item.get("storage") == "server" else "device",
                "name": str(item.get("name") or "attachment.png")[:120],
                "mime_type": str(item.get("mime_type") or "image/png")[:64],
                "byte_size": int(item.get("byte_size") or 0),
            }
        )
    return cleaned


def _apply_response_item(resp: Response, item) -> None:
    cleaned_chosen = _clean_chosen_for_question(resp.question, item.chosen_option)
    resp.rev = item.rev
    resp.chosen_option = cleaned_chosen
    qtype = (resp.question.question_type if resp.question else None) or "single_correct"
    if qtype in OPEN_QUESTION_TYPES:
        if item.answer_text is not None:
            raw_txt = str(item.answer_text)
            if len(raw_txt) > 20000:
                raise ValueError(f"Q{resp.question.number} answer exceeds 20,000 characters.")
            resp.answer_text = raw_txt if raw_txt.strip() else None
        if item.answer_attachments is not None:
            resp.answer_attachments = _clean_answer_attachments(item.answer_attachments)
        if resp.review_status in (None, "", "na"):
            resp.review_status = "pending"
    resp.marked = item.marked
    resp.status = item.status
    resp.time_spent_sec = item.time_spent_sec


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
            return jsonify({"attempt_id": existing.id, "resumed": True, "attempt": existing.to_dict()})

    now = utcnow()
    active_qs = [q for q in exam.questions if q.deleted_at is None]
    attempt = Attempt(
        user_id=current_user.id,
        exam_id=exam.id,
        started_at=now,
        ends_at=now + timedelta(minutes=exam.duration_min),
        status="in_progress",
        max_score=round(sum(resolve_question_marks(q, exam)[0] for q in active_qs), 2),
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
        return jsonify({"attempt_id": attempt.id, "resumed": False, "attempt": attempt.to_dict()}), 201
    except IntegrityError:
        db.session.rollback()
        existing = Attempt.query.filter_by(user_id=current_user.id, exam_id=exam.id, status="in_progress", is_retry=False).first()
        if existing:
            return jsonify({"attempt_id": existing.id, "resumed": True, "attempt": existing.to_dict()})
        raise

@bp.get("/api/attempts")
@login_required
def list_attempts():
    finalize_expired_attempts(current_user.id)
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
    attempt_id_filter = request.args.get("attempt_id", type=int)
    sort_dir = (request.args.get("sort") or "newest").strip().lower()
    order_cols = (Attempt.started_at.asc(), Attempt.id.asc()) if sort_dir == "oldest" else (Attempt.started_at.desc(), Attempt.id.desc())
    q_att = (
        Attempt.query.join(Exam, Attempt.exam_id == Exam.id)
        .options(joinedload(Attempt.exam))
        .filter(Attempt.user_id == current_user.id, Exam.deleted_at.is_(None))
    )
    if attempt_id_filter:
        q_att = q_att.filter(Attempt.id == attempt_id_filter)
    pag = q_att.order_by(*order_cols).paginate(page=page, per_page=per_page, error_out=False)
    att_ids = [a.id for a in pag.items]
    stats: dict[int, tuple[int, int, int, int, int, int, int]] = {}
    if att_ids:
        has_ans_expr = (Response.chosen_option.isnot(None)) | (
            Response.answer_text.isnot(None) & (Response.answer_text != "")
        )
        for aid, tot, att_c, corr_c, wr_c, un_c, key_c, pend_c in (
            db.session.query(
                Response.attempt_id,
                func.count(Response.id),
                func.sum(case((has_ans_expr, 1), else_=0)),
                func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
                func.sum(case((has_ans_expr & (Response.is_correct.is_(False)), 1), else_=0)),
                func.sum(case((has_ans_expr & (Response.is_correct.is_(None)), 1), else_=0)),
                func.sum(
                    case(
                        (
                            (Question.correct_option.isnot(None))
                            | (Question.accepted_answers_json != "[]")
                            | (Question.model_answer.isnot(None) & (Question.model_answer != ""))
                            | (Question.rubric_json != "[]"),
                            1,
                        ),
                        else_=0,
                    )
                ),
                func.sum(case((Response.review_status == "pending", 1), else_=0)),
            )
            .join(Question, Response.question_id == Question.id)
            .filter(Response.attempt_id.in_(att_ids))
            .group_by(Response.attempt_id)
            .all()
        ):
            stats[aid] = (
                int(tot or 0),
                int(att_c or 0),
                int(corr_c or 0),
                int(wr_c or 0),
                int(un_c or 0),
                int(key_c or 0),
                int(pend_c or 0),
            )

    now_list = utcnow()
    out = []
    for a in pag.items:
        tot, att_c, corr_c, wr_c, un_c, key_c, pend_c = stats.get(a.id, (0, 0, 0, 0, 0, 0, 0))
        locked, unlocks_in_sec, unlock_at = a.submit_lock_status(now=now_list)
        out.append({
            "id": a.id,
            "user_id": a.user_id,
            "exam_id": a.exam_id,
            "exam_title": a.exam.title if a.exam else "",
            "exam_type": a.exam.type if a.exam else "1h",
            "duration_min": int(a.exam.duration_min or 60) if a.exam else 60,
            "submit_unlock_minutes": a.effective_submit_unlock_minutes(),
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "ends_at": a.ends_at.isoformat() if a.ends_at else None,
            "submit_unlock_at": unlock_at.isoformat() if unlock_at else None,
            "submit_locked": locked,
            "unlocks_in_sec": unlocks_in_sec,
            "server_now": now_list.isoformat(),
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "status": a.status,
            "score": round(float(a.score or 0.0), 2),
            "max_score": round(float(a.max_score or 0.0), 2),
            "time_spent_sec": a.time_spent_sec,
            "remaining_sec": a.authoritative_remaining_sec(now=now_list),
            "tab_switches": a.tab_switches,
            "is_retry": a.is_retry,
            "attempted_count": att_c,
            "correct_count": corr_c,
            "wrong_count": wr_c,
            "skipped_count": max(0, tot - att_c),
            "unscored_count": un_c,
            "pending_review_count": pend_c,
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
    if not attempt or not attempt.exam or attempt.exam.deleted_at is not None:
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
    option_order_map: dict[str, list[str]] = {}
    for r in ordered_resps:
        qd = r.question.to_dict(include_answer=include_answer)
        orig_keys = list((qd.get("options") or {}).keys())
        if (
            exam.shuffle_options
            and attempt.status == "in_progress"
            and qd.get("question_type") in CHOICE_QUESTION_TYPES
            and len(orig_keys) >= 2
        ):
            perm = list(orig_keys)
            random.Random(f"{attempt.id}:{r.question.id}").shuffle(perm)
            qd["option_order"] = perm
        else:
            qd["option_order"] = orig_keys
        option_order_map[str(r.question.id)] = qd["option_order"]
        resp_dict = r.to_dict()
        if include_answer and (r.question.question_type or "") in OPEN_QUESTION_TYPES:
            resp_dict["rubric_hints"] = compute_rubric_keyword_hints(r.answer_text, r.question.rubric)
        qd["response"] = resp_dict
        questions_out.append(qd)

    section_totals: list[dict] = []
    if attempt.status == "submitted":
        from models import Setting
        partial_blanks = str(Setting.get_all_dict(attempt.user_id).get("partial_blanks", "false")).lower() == "true"
        by_subj: dict[str, dict] = {}
        for r in ordered_resps:
            q = r.question
            q_exam = q.exam or exam
            subj = (q.subject or "General").strip() or "General"
            mc, mn = resolve_question_marks(q, q_exam)
            bucket = by_subj.setdefault(subj, {"subject": subj, "earned": 0.0, "max_score": 0.0, "questions": 0})
            bucket["max_score"] += mc
            bucket["questions"] += 1
            if (q.question_type or "") in OPEN_QUESTION_TYPES:
                if r.review_status == "done" and r.marks_awarded is not None:
                    bucket["earned"] += min(mc, max(0.0, float(r.marks_awarded)))
            elif (q.correct_option or q.accepted_answers) or r.override_correct is not None:
                grade = evaluate_question_response(
                    q,
                    r.chosen_option,
                    override_correct=r.override_correct,
                    partial_blanks=partial_blanks,
                )
                if grade.is_correct is True:
                    bucket["earned"] += mc * grade.fraction_awarded
                elif grade.is_correct is False:
                    bucket["earned"] += (mc * grade.fraction_awarded) if grade.fraction_awarded > 0 else -mn
        section_totals = [
            {
                "subject": v["subject"],
                "earned": round(v["earned"], 2),
                "max_score": round(v["max_score"], 2),
                "questions": v["questions"],
            }
            for v in by_subj.values()
        ]

    return jsonify(
        {
            "attempt": attempt.to_dict(),
            "exam": exam.to_dict(),
            "groups": [g.to_dict() for g in (exam.question_groups or [])],
            "questions": questions_out,
            "option_order_map": option_order_map,
            "section_totals": section_totals,
        }
    )

@bp.post("/api/attempts/<int:attempt_id>/autosave")
@login_required
def autosave_attempt(attempt_id: int):
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt or not attempt.exam or attempt.exam.deleted_at is not None:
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
    try:
        for item in body.responses:
            r = resp_map.get(item.question_id)
            if not r:
                continue
            if item.rev <= (r.rev or 0):
                continue
            _apply_response_item(r, item)
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400

    db.session.commit()
    now_res = utcnow()
    locked, unlocks_in_sec, unlock_at = attempt.submit_lock_status(now=now_res)
    return jsonify({
        "saved": True,
        "expired": False,
        "remaining_sec": attempt.authoritative_remaining_sec(now=now_res),
        "ends_at": attempt.ends_at.isoformat() if attempt.ends_at else None,
        "submit_unlock_at": unlock_at.isoformat() if unlock_at else None,
        "submit_locked": locked,
        "unlocks_in_sec": unlocks_in_sec,
        "server_now": now_res.isoformat(),
    })

@bp.post("/api/attempts/<int:attempt_id>/submit")
@login_required
def submit_attempt(attempt_id: int):
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt or not attempt.exam or attempt.exam.deleted_at is not None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.status == "submitted":
        return jsonify({
            "attempt": attempt.to_dict(),
            "has_answer_key": any(bool(r.question and (r.question.correct_option or r.question.accepted_answers)) for r in attempt.responses),
            "is_personal_best": False,
        })

    now = utcnow()
    locked, unlocks_in_sec, unlock_at = attempt.submit_lock_status(now=now)
    if locked:
        return jsonify({
            "error": f"Submit unlocks in {unlocks_in_sec} seconds.",
            "code": "submit_locked",
            "unlocks_in_sec": unlocks_in_sec,
            "submit_unlock_at": unlock_at.isoformat() if unlock_at else None,
            "server_now": now.isoformat(),
        }), 403
    within_grace = not attempt.ends_at or now <= attempt.ends_at + timedelta(seconds=GRACE_PERIOD_SEC)
    body = AutosaveSchema.model_validate(request.get_json(silent=True) or {})

    if within_grace:
        if body.time_spent_sec is not None:
            attempt.time_spent_sec = body.time_spent_sec
        if body.tab_switches is not None:
            attempt.tab_switches = body.tab_switches
        if body.responses:
            resp_map = {r.question_id: r for r in attempt.responses}
            try:
                for item in body.responses:
                    r = resp_map.get(item.question_id)
                    if r and item.rev >= (r.rev or 0):
                        _apply_response_item(r, item)
            except ValueError as exc:
                db.session.rollback()
                return jsonify({"error": str(exc)}), 400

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

    has_key = any(
        bool(
            r.question
            and (
                r.question.correct_option
                or r.question.accepted_answers
                or ((r.question.question_type or "") in OPEN_QUESTION_TYPES and (r.question.model_answer or r.question.rubric))
            )
        )
        for r in attempt.responses
    )
    is_personal_best = bool(not attempt.is_retry and has_key and (prev_best is None or attempt.score > prev_best))
    return jsonify({"attempt": attempt.to_dict(), "has_answer_key": has_key, "is_personal_best": is_personal_best})


@bp.post("/api/attempts/<int:attempt_id>/responses/<int:response_id>/self-review")
@login_required
def self_review_response(attempt_id: int, response_id: int):
    """Score a short_answer/long_answer response using rubric checkboxes (plus keyword hints)."""
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt or not attempt.exam or attempt.exam.deleted_at is not None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.status != "submitted":
        return jsonify({"error": "Self-review is only available after submitting the test."}), 400
    resp = Response.query.filter_by(id=response_id, attempt_id=attempt.id, user_id=current_user.id).first()
    if not resp or not resp.question:
        return jsonify({"error": "Response not found."}), 404
    q = resp.question
    if (q.question_type or "") not in OPEN_QUESTION_TYPES:
        return jsonify({"error": "Self-review applies only to short or long written questions."}), 400

    body = SelfReviewSchema.model_validate(request.get_json(silent=True) or {})
    q_exam = q.exam or attempt.exam
    mc, _mn = resolve_question_marks(q, q_exam)
    rubric = q.rubric or []

    checked_map: dict[int, dict] = {}
    for entry in body.self_scores:
        idx = entry.get("index")
        if isinstance(idx, int):
            checked_map[idx] = entry

    normalized_scores: list[dict] = []
    awarded = 0.0
    if rubric:
        for idx, pt in enumerate(rubric):
            pt_marks = max(0.0, float(pt.get("marks") or 0.0))
            entry = checked_map.get(idx) or {}
            is_chk = bool(entry.get("checked"))
            earned_pt = pt_marks if is_chk else 0.0
            if is_chk and entry.get("marks") is not None:
                try:
                    earned_pt = max(0.0, min(pt_marks, float(entry.get("marks"))))
                except (TypeError, ValueError):
                    earned_pt = pt_marks
            awarded += earned_pt
            normalized_scores.append({"index": idx, "checked": is_chk, "marks": earned_pt})
    else:
        # Fallback: single self-score entry up to max marks if no rubric items
        raw_marks = 0.0
        for entry in body.self_scores:
            if entry.get("checked"):
                raw_marks = float(entry.get("marks") if entry.get("marks") is not None else mc)
                break
        awarded = max(0.0, min(mc, raw_marks))
        normalized_scores = [{"index": 0, "checked": awarded > 0, "marks": awarded}]

    awarded = round(min(mc, max(0.0, awarded)), 2)
    resp.self_scores = normalized_scores
    resp.marks_awarded = awarded
    resp.review_status = body.review_status
    resp.override_correct = None
    resp.is_correct = (awarded >= (0.6 * mc)) if mc > 0 else True

    score_attempt_responses(attempt)
    sync_error_entries_for_attempt(attempt, is_rescore=True)
    db.session.commit()

    err_exists = ErrorEntry.query.filter_by(user_id=current_user.id, question_id=q.id).first() is not None
    resp_dict = resp.to_dict()
    resp_dict["rubric_hints"] = compute_rubric_keyword_hints(resp.answer_text, rubric)
    return jsonify({"attempt": attempt.to_dict(), "response": resp_dict, "error_in_notebook": err_exists})


@bp.post("/api/attempts/<int:attempt_id>/responses/<int:response_id>/override")
@login_required
def override_response_grade(attempt_id: int, response_id: int):
    attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if not attempt or not attempt.exam or attempt.exam.deleted_at is not None:
        return jsonify({"error": "Attempt not found."}), 404
    if attempt.status != "submitted":
        return jsonify({"error": "Only submitted attempts can have response grades overridden."}), 400
    if attempt.is_retry:
        return jsonify({"error": "Retry practice attempts cannot be re-scored."}), 400
    resp = Response.query.filter_by(id=response_id, attempt_id=attempt.id, user_id=current_user.id).first()
    if not resp:
        return jsonify({"error": "Response not found."}), 404

    body = OverrideResponseSchema.model_validate(request.get_json(silent=True) or {})
    resp.override_correct = body.override_correct
    score_attempt_responses(attempt)
    sync_error_entries_for_attempt(attempt, is_rescore=True)
    db.session.commit()
    return jsonify({"attempt": attempt.to_dict(), "response": resp.to_dict()})

# ------------------------------------------------------------------
# Answer Key, Solutions & Questions
# ------------------------------------------------------------------
