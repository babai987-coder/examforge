"""Blueprint routes for ExamForge."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import case, func
from werkzeug.utils import secure_filename

from models import (
    Attempt,
    Exam,
    Note,
    Question,
    db,
    utcnow,
)
from schemas import (
    AnswerKeyGridSchema,
    PublishExamSchema,
    UpdateExamSchema,
    UpdateQuestionSchema,
)
from services.importers.pdf_importer import PdfImporter, validate_user_upload_path
from services.job_manager import (
    recompute_user_storage,
)
from routes.helpers import (
    DURATION_MAP,
    finalize_expired_attempts,
    score_attempt_responses,
    sync_error_entries_for_attempt,
)

bp = Blueprint('exams', __name__)


@bp.post("/api/exams/publish")
@login_required
def publish_exam():
    payload = PublishExamSchema.model_validate(request.get_json(silent=True) or {})
    for qd in payload.questions:
        for path_val in (qd.image_path, qd.page_image_path):
            try:
                validate_user_upload_path(current_app.config["UPLOAD_FOLDER"], current_user.id, path_val)
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400

    exam = Exam(
        user_id=current_user.id,
        title=payload.title.strip(),
        type=payload.type,
        duration_min=payload.duration_min or DURATION_MAP[payload.type],
        marks_correct=payload.marks_correct,
        marks_negative=payload.marks_negative,
        shuffle_questions=payload.shuffle_questions,
        shuffle_options=payload.shuffle_options,
        source=payload.source,
        pdf_filename=payload.pdf_filename,
    )
    db.session.add(exam)
    db.session.flush()

    for qd in payload.questions:
        normalized_opts = {k: str(qd.options.get(k, "")).strip() for k in ("A", "B", "C", "D")}
        q = Question(
            exam_id=exam.id,
            number=qd.number,
            question_type=qd.question_type,
            text=qd.text.strip() or f"Question {qd.number}",
            image_path=qd.image_path,
            page_image_path=qd.page_image_path,
            is_snapshot=qd.is_snapshot,
            correct_option=(qd.correct_option or "").strip() or None,
            explanation=qd.explanation.strip(),
            subject=qd.subject.strip() or "General",
            topic=qd.topic.strip() or "General",
            difficulty=(qd.difficulty or "").strip() or None,
            passage=(qd.passage or "").strip() or None,
            confidence=qd.confidence,
        )
        q.options = normalized_opts
        db.session.add(q)

    db.session.commit()
    return jsonify({"exam": exam.to_dict(include_questions=True)}), 201

@bp.get("/api/exams")
@login_required
def list_exams():
    finalize_expired_attempts(current_user.id)
    exam_type = request.args.get("type")
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))

    query = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).order_by(Exam.created_at.desc())
    if exam_type in DURATION_MAP:
        query = query.filter_by(type=exam_type)
    pag = query.paginate(page=page, per_page=per_page, error_out=False)
    exam_ids = [e.id for e in pag.items]

    q_stats: dict[int, tuple[int, int]] = {}
    att_stats: dict[int, tuple[int, float | None, int | None]] = {}
    if exam_ids:
        for eid, q_cnt, key_cnt in (
            db.session.query(
                Question.exam_id,
                func.count(Question.id),
                func.sum(case((Question.correct_option.isnot(None), 1), else_=0)),
            )
            .filter(Question.exam_id.in_(exam_ids), Question.deleted_at.is_(None))
            .group_by(Question.exam_id)
            .all()
        ):
            q_stats[eid] = (int(q_cnt or 0), int(key_cnt or 0))

        for eid, sub_cnt, best_sc, in_prog_id in (
            db.session.query(
                Attempt.exam_id,
                func.sum(case(((Attempt.status == "submitted") & (Attempt.is_retry.is_(False)), 1), else_=0)),
                func.max(case(((Attempt.status == "submitted") & (Attempt.is_retry.is_(False)), Attempt.score), else_=None)),
                func.max(case(((Attempt.status == "in_progress") & (Attempt.is_retry.is_(False)), Attempt.id), else_=None)),
            )
            .filter(Attempt.exam_id.in_(exam_ids), Attempt.user_id == current_user.id)
            .group_by(Attempt.exam_id)
            .all()
        ):
            att_stats[eid] = (int(sub_cnt or 0), best_sc, in_prog_id)

    exams_out = []
    for e in pag.items:
        q_cnt, key_cnt = q_stats.get(e.id, (0, 0))
        sub_cnt, best_sc, in_prog_id = att_stats.get(e.id, (0, None, None))
        exams_out.append({
            "id": e.id,
            "user_id": e.user_id,
            "title": e.title,
            "type": e.type,
            "duration_min": e.duration_min,
            "marks_correct": e.marks_correct,
            "marks_negative": e.marks_negative,
            "shuffle_questions": e.shuffle_questions,
            "shuffle_options": e.shuffle_options,
            "source": e.source,
            "pdf_filename": e.pdf_filename,
            "is_demo": bool(e.is_demo),
            "created_at": e.created_at.isoformat() if e.created_at else None,
            "question_count": q_cnt,
            "attempt_count": sub_cnt,
            "best_score": best_sc,
            "max_score": round(q_cnt * e.marks_correct, 2),
            "in_progress_attempt_id": in_prog_id,
            "has_answer_key": key_cnt > 0,
        })

    trash_count = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.isnot(None)).count()
    return jsonify({"exams": exams_out, "total": pag.total, "page": page, "trash_count": trash_count})

@bp.get("/api/exams/<int:exam_id>")
@login_required
def get_exam(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    return jsonify({"exam": exam.to_dict(include_questions=True)})

@bp.patch("/api/exams/<int:exam_id>")
@login_required
def update_exam(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    body = UpdateExamSchema.model_validate(request.get_json(silent=True) or {})
    marks_changed = (
        (body.marks_correct is not None and body.marks_correct != exam.marks_correct)
        or (body.marks_negative is not None and body.marks_negative != exam.marks_negative)
    )
    for field, val in body.model_dump(exclude_none=True).items():
        setattr(exam, field, val)
    if marks_changed:
        for att in exam.attempts:
            if att.status == "submitted" and not att.is_retry:
                score_attempt_responses(att)
    db.session.commit()
    return jsonify({"exam": exam.to_dict()})

@bp.delete("/api/exams/<int:exam_id>")
@login_required
def delete_exam(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    exam.deleted_at = utcnow()
    db.session.commit()
    return jsonify({"deleted": True, "can_undo": True, "exam_id": exam_id})

@bp.post("/api/exams/<int:exam_id>/restore")
@login_required
def restore_exam(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    exam.deleted_at = None
    db.session.commit()
    return jsonify({"restored": True, "exam": exam.to_dict()})

@bp.post("/api/exams/empty-trash")
@login_required
def empty_trash():
    trashed = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.isnot(None)).all()
    purged = 0
    for ex in trashed:
        for q in ex.questions:
            for rel in (q.image_path, q.page_image_path):
                if rel:
                    p = Path(current_app.config["UPLOAD_FOLDER"]) / rel
                    if p.exists():
                        shutil.rmtree(p.parent, ignore_errors=True)
        db.session.delete(ex)
        purged += 1
    db.session.commit()
    used = recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"purged": purged, "storage_bytes": used})

@bp.post("/api/exams/remove-demo")
@login_required
def remove_demo_data():
    demos = Exam.query.filter_by(user_id=current_user.id, is_demo=True).all()
    removed = 0
    for ex in demos:
        db.session.delete(ex)
        removed += 1
    db.session.commit()
    return jsonify({"removed": removed})

# ------------------------------------------------------------------
# Attempts (Partial Unique Index, rev-based Autosave, 10s Grace, Cross-Exam Retry)
# ------------------------------------------------------------------
@bp.post("/api/exams/<int:exam_id>/answer-key")
@login_required
def apply_answer_key(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    answers: dict[int, str] = {}

    if request.is_json:
        body = AnswerKeyGridSchema.model_validate(request.get_json(silent=True) or {})
        answers = {int(k): v for k, v in body.answers.items()}
    elif "file" in request.files:
        file = request.files["file"]
        safe_name = secure_filename(file.filename or "answer_key.pdf")
        tmp_path = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / f"ak_{uuid.uuid4().hex[:8]}_{safe_name}"
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        file.save(str(tmp_path))
        try:
            active_q_count = len([q for q in exam.questions if q.deleted_at is None])
            answers = PdfImporter.parse_answer_key_pdf(tmp_path, expected_count=active_q_count or None)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            tmp_path.unlink(missing_ok=True)
    else:
        return jsonify({"error": "Please upload an answer-key PDF or fill in the manual grid."}), 400

    if not answers:
        return jsonify({"error": "We couldn't find any answers (A/B/C/D) in that file."}), 400

    updated = 0
    for q in exam.questions:
        if q.number in answers:
            q.correct_option = answers[q.number]
            updated += 1

    # Re-score ONLY non-retry submitted attempts and adjust ErrorEntry accordingly
    for att in exam.attempts:
        if att.status == "submitted" and not att.is_retry:
            score_attempt_responses(att)
            sync_error_entries_for_attempt(att, is_rescore=True)

    db.session.commit()
    return jsonify({"updated_questions": updated, "answers": answers})

@bp.post("/api/exams/<int:exam_id>/solutions")
@login_required
def upload_solutions_pdf(exam_id: int):
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    if "file" not in request.files:
        return jsonify({"error": "Please select a solutions PDF file."}), 400

    file = request.files["file"]
    safe_name = secure_filename(file.filename or "solutions.pdf")
    tmp_path = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / f"sol_{uuid.uuid4().hex[:8]}_{safe_name}"
    tmp_path.parent.mkdir(parents=True, exist_ok=True)
    file.save(str(tmp_path))

    try:
        parsed = PdfImporter.parse_solutions_pdf(
            tmp_path, upload_dir=current_app.config["UPLOAD_FOLDER"], user_id=current_user.id
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        tmp_path.unlink(missing_ok=True)

    solutions_map: dict[int, str] = parsed.get("solutions", {})
    sol_pages: list[str] = parsed.get("page_images", [])
    mapped_count = 0

    for idx, q in enumerate(exam.questions):
        if q.number in solutions_map and solutions_map[q.number].strip():
            q.explanation = solutions_map[q.number].strip()
            mapped_count += 1
        elif sol_pages and not q.page_image_path:
            q.page_image_path = sol_pages[min(idx, len(sol_pages) - 1)]

    db.session.commit()
    recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"mapped_count": mapped_count, "total_questions": len(exam.questions), "fallback_pages": sol_pages})

@bp.patch("/api/questions/<int:question_id>")
@login_required
def update_question(question_id: int):
    q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id, Question.deleted_at.is_(None)).first()
    if not q:
        return jsonify({"error": "Question not found."}), 404
    body = UpdateQuestionSchema.model_validate(request.get_json(silent=True) or {})

    if body.starred is not None:
        q.starred = body.starred
    if "correct_option" in (request.get_json(silent=True) or {}):
        q.correct_option = body.correct_option
    if body.explanation is not None:
        q.explanation = body.explanation
    if body.subject is not None:
        q.subject = body.subject.strip() or "General"
    if body.topic is not None:
        q.topic = body.topic.strip() or "General"
    if body.note is not None:
        if q.note_rel:
            q.note_rel.text = body.note
            q.note_rel.deleted_at = None
        else:
            db.session.add(Note(user_id=current_user.id, question_id=q.id, text=body.note))
        for err in q.error_entries:
            if err.user_id == current_user.id:
                err.note = body.note

    db.session.commit()
    return jsonify({"question": q.to_dict(include_answer=True)})

@bp.delete("/api/questions/<int:question_id>")
@login_required
def delete_question(question_id: int):
    q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id).first()
    if not q:
        return jsonify({"error": "Question not found."}), 404
    q.deleted_at = utcnow()
    db.session.commit()
    return jsonify({"deleted": True, "can_undo": True, "question_id": question_id})

@bp.post("/api/questions/<int:question_id>/restore")
@login_required
def restore_question(question_id: int):
    q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id).first()
    if not q:
        return jsonify({"error": "Question not found."}), 404
    q.deleted_at = None
    db.session.commit()
    return jsonify({"restored": True, "question": q.to_dict()})

# ------------------------------------------------------------------
# Analytics, Errors (SQL Filter + Paginate), Search (SQL ILIKE), Settings, ZIP Backup
# ------------------------------------------------------------------
