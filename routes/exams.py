"""Blueprint routes for ExamForge."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import case, func
from sqlalchemy.orm import selectinload
from werkzeug.utils import secure_filename

from models import (
    Asset,
    Attempt,
    Exam,
    Note,
    Question,
    QuestionGroup,
    Setting,
    compute_asset_key,
    db,
    utcnow,
)
from schemas import (
    CHOICE_QUESTION_TYPES,
    AcceptAlternativeSchema,
    AlignKeySchema,
    AnswerKeyGridSchema,
    PublishExamSchema,
    UpdateExamSchema,
    UpdateQuestionSchema,
    validate_answer_for_question,
    validate_choice_options,
)
from services.grading import (
    TYPED_QUESTION_TYPES,
    get_question_accepted_answers,
    parse_answer_key_expression,
    resolve_question_marks,
)
from services.importers.core import validate_user_upload_path
from services.importers.markdown_importer import export_exam_as_json, export_exam_as_markdown
from services.job_manager import (
    compute_sha256,
    recompute_user_storage,
)
from services.key_alignment import build_alignment_preview, entries_to_map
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

    eff_dur = payload.duration_min or DURATION_MAP[payload.type]
    if payload.submit_unlock_minutes is not None:
        unlock_min = int(payload.submit_unlock_minutes)
    else:
        user_settings = Setting.get_all_dict(current_user.id)
        try:
            unlock_min = max(0, int(user_settings.get("default_submit_unlock_minutes", "10")))
        except (TypeError, ValueError):
            unlock_min = 10
        unlock_min = min(unlock_min, eff_dur)

    exam = Exam(
        user_id=current_user.id,
        title=payload.title.strip(),
        type=payload.type,
        duration_min=eff_dur,
        marks_correct=payload.marks_correct,
        marks_negative=payload.marks_negative,
        submit_unlock_minutes=unlock_min,
        shuffle_questions=payload.shuffle_questions,
        shuffle_options=payload.shuffle_options,
        source=payload.source,
        pdf_filename=payload.pdf_filename,
    )
    exam.marks_by_type = payload.marks_by_type
    exam.key_meta = payload.key_meta or {}
    db.session.add(exam)
    db.session.flush()

    grp_by_key: dict[str, QuestionGroup] = {}
    passage_to_key: dict[str, str] = {}
    for gd in payload.groups:
        gkey = gd.group_id.strip()[:64]
        grp = QuestionGroup(
            exam_id=exam.id,
            group_key=gkey,
            title=gd.title.strip()[:200] or None,
            content=gd.content,
            content_format=gd.content_format,
        )
        grp.figures = [fg.model_dump() for fg in gd.figures]
        db.session.add(grp)
        grp_by_key[gkey] = grp
        if (gd.content or "").strip():
            passage_to_key[gd.content.strip()] = gkey

    for qd in payload.questions:
        normalized_opts = dict(qd.options or {})
        raw_gid = (qd.group_id or "").strip()[:64] or None
        raw_passage = (qd.passage or "").strip() or None
        if raw_gid and raw_gid not in grp_by_key and raw_passage:
            gfmt = "md" if (qd.content_format == "md" or ("|" in raw_passage and "\n" in raw_passage)) else "plain"
            grp = QuestionGroup(
                exam_id=exam.id,
                group_key=raw_gid,
                title=None,
                content=raw_passage,
                content_format=gfmt,
            )
            db.session.add(grp)
            grp_by_key[raw_gid] = grp
            passage_to_key[raw_passage] = raw_gid
        elif not raw_gid and raw_passage:
            if raw_passage in passage_to_key:
                raw_gid = passage_to_key[raw_passage]
            else:
                raw_gid = f"grp_auto_{len(grp_by_key) + 1}"[:64]
                gfmt = "md" if (qd.content_format == "md" or ("|" in raw_passage and "\n" in raw_passage)) else "plain"
                grp = QuestionGroup(
                    exam_id=exam.id,
                    group_key=raw_gid,
                    title=None,
                    content=raw_passage,
                    content_format=gfmt,
                )
                db.session.add(grp)
                grp_by_key[raw_gid] = grp
                passage_to_key[raw_passage] = raw_gid
        elif raw_gid and raw_gid in grp_by_key and not raw_passage:
            raw_passage = (grp_by_key[raw_gid].content or "").strip() or None

        q = Question(
            exam_id=exam.id,
            number=qd.number,
            source_number=qd.source_number if qd.source_number is not None else qd.number,
            question_type=qd.question_type,
            text=qd.text.strip() or f"Question {qd.number}",
            image_path=qd.image_path,
            page_image_path=qd.page_image_path,
            is_snapshot=qd.is_snapshot,
            option_label_style=qd.option_label_style,
            correct_option=(qd.correct_option or "").strip() or None,
            answer_source=qd.answer_source or "manual",
            answer_kind=qd.answer_kind or "text",
            abs_tol=float(qd.abs_tol or 0.0),
            rel_tol=float(qd.rel_tol or 0.0),
            blank_count=max(1, int(qd.blank_count or 1)),
            marks_correct=qd.marks_correct,
            marks_negative=qd.marks_negative,
            explanation=(qd.explanation or "").strip(),
            takeaway=(qd.takeaway or "").strip()[:300] or None,
            subject=qd.subject.strip() or "General",
            topic=qd.topic.strip() or "General",
            topic_path=(qd.topic_path or "").strip()[:300] or None,
            year=qd.year,
            source=(qd.source or "").strip()[:200] or None,
            content_format=qd.content_format or "plain",
            model_answer=(qd.model_answer or "").strip() or None,
            word_min=qd.word_min,
            word_max=qd.word_max,
            group_id=raw_gid,
            difficulty=(qd.difficulty or "").strip() or None,
            passage=raw_passage,
            confidence=qd.confidence,
            low_confidence=(bool(qd.low_confidence) if qd.low_confidence is not None else float(qd.confidence or 1.0) < 0.7),
        )
        q.options = normalized_opts
        q.accepted_answers = qd.accepted_answers or []
        q.tags = [str(t).strip()[:60] for t in (qd.tags or []) if str(t).strip()][:30]
        q.rubric = [r.model_dump() for r in (qd.rubric or [])]
        q.figures = [fg.model_dump() for fg in (qd.figures or [])]
        q.parse_warnings = [str(w).strip()[:300] for w in (qd.parse_warnings or []) if str(w).strip()][:30]
        db.session.add(q)
        db.session.flush()

        upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        for kind, rel_p in (("diagram", q.image_path), ("page", q.page_image_path)):
            if not rel_p:
                continue
            norm_rel = rel_p.replace("\\", "/")
            akey = compute_asset_key(current_user.id, norm_rel)
            existing_asset = Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first()
            if existing_asset is not None:
                if existing_asset.exam_id is None:
                    existing_asset.exam_id = exam.id
                if existing_asset.question_id is None:
                    existing_asset.question_id = q.id
            else:
                fp = upload_root / norm_rel
                sha = compute_sha256(fp) if fp.is_file() else None
                sz = fp.stat().st_size if fp.is_file() else 0
                low = norm_rel.lower()
                mime = "image/png" if low.endswith(".png") else ("image/jpeg" if low.endswith((".jpg", ".jpeg")) else "image/webp")
                parts = norm_rel.split("/")
                jid = parts[1] if len(parts) >= 2 else None
                db.session.add(
                    Asset(
                        user_id=current_user.id,
                        exam_id=exam.id,
                        question_id=q.id,
                        job_id=jid,
                        kind=kind,
                        asset_key=akey,
                        sha256=sha,
                        mime_type=mime,
                        byte_size=sz,
                        rel_path=norm_rel,
                        storage="server",
                    )
                )

    db.session.commit()
    return jsonify({"exam": exam.to_dict(include_questions=True)}), 201

@bp.get("/api/exams")
@login_required
def list_exams():
    finalize_expired_attempts(current_user.id)
    exam_type = request.args.get("type")
    sort_dir = (request.args.get("sort") or "newest").strip().lower()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))

    order_cols = (Exam.created_at.asc(), Exam.id.asc()) if sort_dir == "oldest" else (Exam.created_at.desc(), Exam.id.desc())
    query = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).order_by(*order_cols)
    if exam_type in DURATION_MAP:
        query = query.filter_by(type=exam_type)
    pag = query.paginate(page=page, per_page=per_page, error_out=False)
    exam_ids = [e.id for e in pag.items]

    q_stats: dict[int, tuple[int, int]] = {}
    q_marks_rows: dict[int, list[tuple[str, float | None]]] = {}
    att_stats: dict[int, tuple[int, float | None, int | None]] = {}
    if exam_ids:
        for eid, q_cnt, key_cnt in (
            db.session.query(
                Question.exam_id,
                func.count(Question.id),
                func.sum(
                    case(
                        ((Question.correct_option.isnot(None)) | (Question.accepted_answers_json != "[]"), 1),
                        else_=0,
                    )
                ),
            )
            .filter(Question.exam_id.in_(exam_ids), Question.deleted_at.is_(None))
            .group_by(Question.exam_id)
            .all()
        ):
            q_stats[eid] = (int(q_cnt or 0), int(key_cnt or 0))

        for eid, qtype, qmc, cnt in (
            db.session.query(Question.exam_id, Question.question_type, Question.marks_correct, func.count(Question.id))
            .filter(Question.exam_id.in_(exam_ids), Question.deleted_at.is_(None))
            .group_by(Question.exam_id, Question.question_type, Question.marks_correct)
            .all()
        ):
            q_marks_rows.setdefault(eid, []).append((qtype or "single_correct", qmc, int(cnt or 0)))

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
        by_type = e.marks_by_type or {}
        computed_max = 0.0
        for qtype, qmc, cnt in q_marks_rows.get(e.id, []):
            if qmc is not None:
                computed_max += float(qmc) * cnt
            elif isinstance(by_type.get(qtype), dict) and by_type[qtype].get("correct") is not None:
                computed_max += float(by_type[qtype]["correct"]) * cnt
            else:
                computed_max += float(e.marks_correct) * cnt
        exams_out.append({
            "id": e.id,
            "user_id": e.user_id,
            "title": e.title,
            "type": e.type,
            "duration_min": e.duration_min,
            "marks_correct": e.marks_correct,
            "marks_negative": e.marks_negative,
            "marks_by_type": by_type,
            "submit_unlock_minutes": int(e.submit_unlock_minutes if e.submit_unlock_minutes is not None else 10),
            "shuffle_questions": e.shuffle_questions,
            "shuffle_options": e.shuffle_options,
            "source": e.source,
            "pdf_filename": e.pdf_filename,
            "is_demo": bool(e.is_demo),
            "created_at": e.created_at.isoformat() if e.created_at else None,
            "question_count": q_cnt,
            "attempt_count": sub_cnt,
            "best_score": best_sc,
            "max_score": round(computed_max, 2),
            "in_progress_attempt_id": in_prog_id,
            "has_answer_key": key_cnt > 0,
        })

    trash_count = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.isnot(None)).count()
    return jsonify({"exams": exams_out, "total": pag.total, "page": page, "trash_count": trash_count})

@bp.get("/api/exams/<int:exam_id>")
@login_required
def get_exam(exam_id: int):
    exam = (
        Exam.query.options(
            selectinload(Exam.questions).selectinload(Question.note_rel),
            selectinload(Exam.questions).selectinload(Question.assets),
            selectinload(Exam.attempts),
        )
        .filter_by(id=exam_id, user_id=current_user.id)
        .filter(Exam.deleted_at.is_(None))
        .first()
    )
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
    if body.submit_unlock_minutes is not None and body.submit_unlock_minutes > int(exam.duration_min or 60):
        return jsonify({"error": f"submit_unlock_minutes cannot exceed exam duration ({exam.duration_min} min)."}), 400
    marks_changed = (
        (body.marks_correct is not None and body.marks_correct != exam.marks_correct)
        or (body.marks_negative is not None and body.marks_negative != exam.marks_negative)
        or (body.marks_by_type is not None and body.marks_by_type != exam.marks_by_type)
    )
    for field, val in body.model_dump(exclude_none=True).items():
        setattr(exam, field, val)
    if marks_changed:
        active_qs = [q for q in exam.questions if q.deleted_at is None]
        new_max = round(sum(resolve_question_marks(q, exam)[0] for q in active_qs), 2)
        for att in exam.attempts:
            if att.status == "submitted" and not att.is_retry:
                score_attempt_responses(att)
                sync_error_entries_for_attempt(att, is_rescore=True)
            elif att.status == "in_progress" and not att.is_retry:
                att.max_score = new_max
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
        Asset.query.filter_by(exam_id=ex.id).delete(synchronize_session=False)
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

    uploaded_entries: list[dict] = []
    source_is_pdf = False
    if request.is_json:
        body = AnswerKeyGridSchema.model_validate(request.get_json(silent=True) or {})
        answers = {int(k): v for k, v in body.answers.items()}
    elif "file" in request.files:
        source_is_pdf = True
        file = request.files["file"]
        safe_name = secure_filename(file.filename or "answer_key.pdf")
        tmp_path = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / f"ak_{uuid.uuid4().hex[:8]}_{safe_name}"
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        file.save(str(tmp_path))
        try:
            from services.importers.pdf_importer import PdfImporter

            active_q_count = len([q for q in exam.questions if q.deleted_at is None])
            uploaded_entries = PdfImporter.parse_answer_key_entries_pdf(tmp_path, expected_count=active_q_count or None)
            answers = entries_to_map(uploaded_entries)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            tmp_path.unlink(missing_ok=True)
    else:
        return jsonify({"error": "Please upload an answer-key PDF or fill in the manual grid."}), 400

    if not answers:
        return jsonify({"error": "We couldn't find any valid answers in that file."}), 400

    normalized_answers: dict[int, str] = {}
    q_by_num = {q.number: q for q in exam.questions if q.deleted_at is None}
    try:
        for q_num, raw_val in answers.items():
            q_obj = q_by_num.get(q_num)
            if q_obj:
                norm_val = validate_answer_for_question(
                    raw_val,
                    q_obj.question_type or "single_correct",
                    q_obj.options,
                    had_numeric_labels=(q_obj.option_label_style == "numeric"),
                    question_number=q_num,
                    allow_low_confidence=bool(q_obj.low_confidence),
                )
                if norm_val is not None:
                    normalized_answers[q_num] = norm_val
            else:
                normalized_answers[q_num] = raw_val
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    updated = 0
    for q in exam.questions:
        if q.deleted_at is None and q.number in normalized_answers:
            q.correct_option = normalized_answers[q.number]
            q.answer_source = "pdf_unverified" if source_is_pdf else "verified"
            if (q.question_type or "") in TYPED_QUESTION_TYPES:
                had_acc = bool(q.accepted_answers)
                parsed_ak = parse_answer_key_expression(
                    q.correct_option,
                    question_type=q.question_type,
                    hint_answer_kind=q.answer_kind if had_acc else None,
                )
                q.accepted_answers = parsed_ak["accepted_answers"]
                if parsed_ak["abs_tol"] > 0:
                    q.abs_tol = parsed_ak["abs_tol"]
                q.blank_count = max(int(q.blank_count or 1), parsed_ak["blank_count"])
                if not had_acc:
                    q.answer_kind = parsed_ak["answer_kind"]
            updated += 1

    if source_is_pdf and uploaded_entries:
        km = dict(exam.key_meta or {})
        km["raw_entries"] = uploaded_entries
        km["strategy"] = km.get("strategy") or "BY_NUMBER"
        km["unverified"] = True
        exam.key_meta = km
    elif not source_is_pdf:
        km = dict(exam.key_meta or {})
        km["unverified"] = False
        exam.key_meta = km

    # Re-score ONLY non-retry submitted attempts and adjust ErrorEntry accordingly
    for att in exam.attempts:
        if att.status == "submitted" and not att.is_retry:
            score_attempt_responses(att)
            sync_error_entries_for_attempt(att, is_rescore=True)

    db.session.commit()
    return jsonify({"updated_questions": updated, "answers": normalized_answers, "key_meta": exam.key_meta})


@bp.post("/api/exams/<int:exam_id>/align-key")
@login_required
def align_exam_answer_key(exam_id: int):
    """Preview or apply key alignment (BY_NUMBER vs POSITIONAL, global/range shifts, edits) to a published test."""
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404

    active_qs = sorted(
        [q for q in exam.questions if q.deleted_at is None],
        key=lambda item: (item.number, item.id),
    )
    if not active_qs:
        return jsonify({"error": "This test has no active questions."}), 400

    km = dict(exam.key_meta or {})
    if "file" in request.files:
        file = request.files["file"]
        safe_name = secure_filename(file.filename or "answer_key.pdf")
        tmp_path = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / f"align_{uuid.uuid4().hex[:8]}_{safe_name}"
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        file.save(str(tmp_path))
        try:
            from services.importers.pdf_importer import PdfImporter

            raw_entries = PdfImporter.parse_answer_key_entries_pdf(tmp_path, expected_count=None)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            tmp_path.unlink(missing_ok=True)
        q_dicts = [q.to_dict(include_answer=True) for q in active_qs]
        preview_data = build_alignment_preview(q_dicts, raw_entries)
        km["raw_entries"] = raw_entries
        km["unverified"] = True
        exam.key_meta = km
        db.session.commit()
        return jsonify({"alignment": preview_data, "key_meta": exam.key_meta})

    body = AlignKeySchema.model_validate(request.get_json(silent=True) or {})
    raw_entries = (
        body.raw_entries
        if body.raw_entries is not None
        else list(km.get("raw_entries") or km.get("key_entries") or [])
    )
    if not raw_entries:
        use_pos_num = km.get("strategy") == "POSITIONAL"
        raw_entries = [
            {
                "index": idx,
                "key_num": int(q.number if use_pos_num else (q.source_number or q.number)),
                "raw_answer": q.correct_option,
            }
            for idx, q in enumerate(active_qs)
            if q.correct_option
        ]

    q_dicts = [q.to_dict(include_answer=True) for q in active_qs]
    preview_data = build_alignment_preview(
        q_dicts,
        raw_entries,
        strategy=body.strategy,
        global_shift=body.global_shift,
        range_shifts=body.range_shifts,
        overrides=body.overrides,
    )
    if body.preview:
        return jsonify({"alignment": preview_data})

    rows = preview_data.get("rows") or []
    updated = 0
    for q, row in zip(active_qs, rows):
        raw_val = row.get("proposed_answer")
        if raw_val:
            try:
                norm_val = validate_answer_for_question(
                    raw_val,
                    q.question_type or "single_correct",
                    q.options,
                    had_numeric_labels=(q.option_label_style == "numeric"),
                    question_number=q.number,
                    allow_low_confidence=True,
                )
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            q.correct_option = norm_val
            q.answer_source = "verified" if body.mark_verified else "pdf_unverified"
            if (q.question_type or "") in TYPED_QUESTION_TYPES and q.correct_option:
                had_acc = bool(q.accepted_answers)
                parsed_ak = parse_answer_key_expression(
                    q.correct_option,
                    question_type=q.question_type,
                    hint_answer_kind=q.answer_kind if had_acc else None,
                )
                q.accepted_answers = parsed_ak["accepted_answers"]
                if parsed_ak["abs_tol"] > 0:
                    q.abs_tol = parsed_ak["abs_tol"]
                q.blank_count = max(int(q.blank_count or 1), parsed_ak["blank_count"])
                if not had_acc:
                    q.answer_kind = parsed_ak["answer_kind"]
            updated += 1
        else:
            q.correct_option = None
            q.accepted_answers = []
            q.answer_source = "manual"

    km["raw_entries"] = raw_entries
    km["strategy"] = preview_data.get("strategy") or body.strategy or "BY_NUMBER"
    km["unverified"] = not body.mark_verified
    km["summary"] = preview_data.get("summary")
    exam.key_meta = km

    for att in exam.attempts:
        if att.status == "submitted" and not att.is_retry:
            score_attempt_responses(att)
            sync_error_entries_for_attempt(att, is_rescore=True)

    db.session.commit()
    return jsonify({
        "updated_questions": updated,
        "alignment": preview_data,
        "exam": exam.to_dict(include_questions=True),
    })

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
        from services.importers.pdf_importer import PdfImporter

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
    raw_json = request.get_json(silent=True) or {}
    body = UpdateQuestionSchema.model_validate(raw_json)
    scoring_changed = False

    if body.starred is not None:
        was_starred = bool(q.starred)
        q.starred = body.starred
        if body.starred:
            if not was_starred or q.starred_at is None:
                q.starred_at = utcnow()
        else:
            q.starred_at = None
    if body.takeaway is not None:
        q.takeaway = body.takeaway.strip()[:300] or None
    if body.question_type is not None:
        new_qt = "tita" if body.question_type == "numerical" else body.question_type
        if new_qt != (q.question_type or "single_correct"):
            q.question_type = new_qt
            scoring_changed = True
            if body.question_type == "numerical" and body.answer_kind is None:
                q.answer_kind = "number"
        if new_qt in TYPED_QUESTION_TYPES:
            q.options = {}
    if body.option_label_style is not None:
        q.option_label_style = body.option_label_style
    if body.options is not None and (q.question_type or "single_correct") in CHOICE_QUESTION_TYPES:
        try:
            q.options = validate_choice_options(body.options, is_snapshot=bool(q.is_snapshot), question_number=q.number)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
    if body.answer_kind is not None:
        if body.answer_kind != q.answer_kind:
            scoring_changed = True
        q.answer_kind = body.answer_kind
    if body.abs_tol is not None:
        if float(body.abs_tol) != float(q.abs_tol or 0.0):
            scoring_changed = True
        q.abs_tol = float(body.abs_tol)
    if body.rel_tol is not None:
        if float(body.rel_tol) != float(q.rel_tol or 0.0):
            scoring_changed = True
        q.rel_tol = float(body.rel_tol)
    if body.blank_count is not None:
        if int(body.blank_count) != int(q.blank_count or 1):
            scoring_changed = True
        q.blank_count = max(1, int(body.blank_count))
    if body.clear_marks_override:
        if q.marks_correct is not None or q.marks_negative is not None:
            scoring_changed = True
        q.marks_correct = None
        q.marks_negative = None
    else:
        if "marks_correct" in raw_json:
            if body.marks_correct != q.marks_correct:
                scoring_changed = True
            q.marks_correct = body.marks_correct
        if "marks_negative" in raw_json:
            if body.marks_negative != q.marks_negative:
                scoring_changed = True
            q.marks_negative = body.marks_negative

    if "accepted_answers" in raw_json and body.accepted_answers is not None:
        cleaned_acc = [
            [str(a).strip() for a in grp if str(a or "").strip()]
            for grp in body.accepted_answers
            if isinstance(grp, list)
        ]
        cleaned_acc = [g for g in cleaned_acc if g]
        for grp in cleaned_acc:
            for alt in grp:
                if len(alt) > 500:
                    return jsonify({"error": "Accepted answer alternative exceeds 500 characters."}), 400
        q.accepted_answers = cleaned_acc
        if cleaned_acc and body.blank_count is None:
            q.blank_count = max(int(q.blank_count or 1), len(cleaned_acc))
        if cleaned_acc:
            canonical = " ;; ".join(" | ".join(g) for g in cleaned_acc)
            if float(q.abs_tol or 0.0) > 0:
                canonical = f"{canonical} ±{float(q.abs_tol):g}"
            q.correct_option = canonical
        scoring_changed = True

    if "correct_option" in raw_json and not ("accepted_answers" in raw_json and body.accepted_answers):
        try:
            q.correct_option = validate_answer_for_question(
                body.correct_option,
                q.question_type or "single_correct",
                q.options,
                had_numeric_labels=(q.option_label_style == "numeric"),
                question_number=q.number,
                allow_low_confidence=bool(q.low_confidence),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if (q.question_type or "") in TYPED_QUESTION_TYPES:
            if q.correct_option:
                parsed_ak = parse_answer_key_expression(
                    q.correct_option,
                    question_type=q.question_type,
                    hint_answer_kind=body.answer_kind or q.answer_kind,
                )
                q.accepted_answers = parsed_ak["accepted_answers"]
                if body.abs_tol is None and parsed_ak["abs_tol"] > 0:
                    q.abs_tol = parsed_ak["abs_tol"]
                if body.blank_count is None:
                    q.blank_count = max(1, parsed_ak["blank_count"])
                if body.answer_kind is None and not q.answer_kind:
                    q.answer_kind = parsed_ak["answer_kind"]
            else:
                q.accepted_answers = []
        scoring_changed = True

    if body.explanation is not None:
        q.explanation = body.explanation
    if body.subject is not None:
        q.subject = body.subject.strip() or "General"
    if body.topic is not None:
        q.topic = body.topic.strip() or "General"
    if body.topic_path is not None:
        q.topic_path = body.topic_path.strip()[:300] or None
    if body.tags is not None:
        q.tags = [str(t).strip()[:60] for t in body.tags if str(t).strip()][:30]
    if "year" in raw_json:
        q.year = body.year
    if "source" in raw_json:
        q.source = body.source.strip()[:200] if body.source else None
    if body.content_format is not None:
        q.content_format = body.content_format
    if "model_answer" in raw_json:
        q.model_answer = body.model_answer
    if body.rubric is not None:
        q.rubric = [r.model_dump() for r in body.rubric]
    if "word_min" in raw_json:
        q.word_min = body.word_min
    if "word_max" in raw_json:
        q.word_max = body.word_max
    if body.figures is not None:
        q.figures = [fg.model_dump() for fg in body.figures]
    if "group_id" in raw_json:
        q.group_id = body.group_id.strip()[:64] if body.group_id else None
    if body.low_confidence is not None:
        q.low_confidence = bool(body.low_confidence)
    if body.answer_source is not None:
        q.answer_source = body.answer_source
    if body.source_number is not None:
        q.source_number = body.source_number
    if body.parse_warnings is not None:
        q.parse_warnings = [str(w).strip()[:300] for w in body.parse_warnings if str(w).strip()][:30]
    if body.note is not None:
        if q.note_rel:
            q.note_rel.text = body.note
            q.note_rel.deleted_at = None
        else:
            db.session.add(Note(user_id=current_user.id, question_id=q.id, text=body.note))
        for err in q.error_entries:
            if err.user_id == current_user.id:
                err.note = body.note

    if scoring_changed and q.exam:
        for att in q.exam.attempts:
            if att.status == "submitted" and not att.is_retry:
                score_attempt_responses(att)
                sync_error_entries_for_attempt(att, is_rescore=True)

    db.session.commit()
    return jsonify({"question": q.to_dict(include_answer=True)})


@bp.post("/api/questions/<int:question_id>/accept-alternative")
@login_required
def accept_alternative_answer(question_id: int):
    q = (
        Question.query.join(Exam)
        .filter(Question.id == question_id, Exam.user_id == current_user.id, Question.deleted_at.is_(None))
        .first()
    )
    if not q:
        return jsonify({"error": "Question not found."}), 404
    if (q.question_type or "") not in TYPED_QUESTION_TYPES:
        return jsonify({"error": "Accepted alternatives are only supported for typed-answer questions."}), 400

    body = AcceptAlternativeSchema.model_validate(request.get_json(silent=True) or {})
    ans = body.answer.strip()
    if not ans:
        return jsonify({"error": "Answer text cannot be empty."}), 400

    total_blanks = max(1, int(q.blank_count or 1))
    if body.blank_index >= total_blanks:
        return jsonify({"error": f"Blank index {body.blank_index + 1} exceeds question blank count ({total_blanks})."}), 400

    acc = [list(g) for g in get_question_accepted_answers(q)]
    while len(acc) < total_blanks:
        acc.append([])
    if ans not in acc[body.blank_index]:
        acc[body.blank_index].append(ans)
    q.accepted_answers = acc
    canonical = " ;; ".join(" | ".join(g) for g in acc if g)
    if float(q.abs_tol or 0.0) > 0:
        canonical = f"{canonical} ±{float(q.abs_tol):g}"
    q.correct_option = canonical or q.correct_option

    log = list(q.audit_log)
    log.append(
        {
            "action": "accept_alternative",
            "blank_index": body.blank_index,
            "answer": ans,
            "user_id": current_user.id,
            "username": current_user.username,
            "at": utcnow().isoformat(),
        }
    )
    q.audit_log = log

    updated_attempts = 0
    for att in q.exam.attempts:
        if att.status == "submitted" and not att.is_retry:
            score_attempt_responses(att)
            sync_error_entries_for_attempt(att, is_rescore=True)
            updated_attempts += 1

    db.session.commit()
    return jsonify({"question": q.to_dict(include_answer=True), "updated_attempts": updated_attempts})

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


@bp.get("/api/exams/<int:exam_id>/export.json")
@login_required
def export_exam_json(exam_id: int):
    """Export one exam cleanly as lossless Format V1.2 JSON."""
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    payload = export_exam_as_json(exam)
    safe_title = secure_filename(exam.title) or f"exam_{exam.id}"
    return Response(
        response=json.dumps(payload, indent=2, ensure_ascii=False),
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}.json"'},
    )


@bp.get("/api/exams/<int:exam_id>/export.md")
@login_required
def export_exam_markdown(exam_id: int):
    """Export one exam cleanly as Format V1.2 Markdown."""
    exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
    if not exam:
        return jsonify({"error": "Test not found."}), 404
    md_str = export_exam_as_markdown(exam)
    safe_title = secure_filename(exam.title) or f"exam_{exam.id}"
    return Response(
        response=md_str,
        mimetype="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}.md"'},
    )

# ------------------------------------------------------------------
# Analytics, Errors (SQL Filter + Paginate), Search (SQL ILIKE), Settings, ZIP Backup
# ------------------------------------------------------------------
