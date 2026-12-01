"""Blueprint routes for ExamForge."""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_login import current_user, login_required

from models import (
    Attempt,
    ErrorEntry,
    Exam,
    Note,
    Question,
    Response,
    Setting,
    db,
    utcnow,
)
from schemas import (
    ImportBackupSchema,
    SettingsUpdateSchema,
)
from services.hosting import compute_total_upload_bytes
from services.job_manager import (
    recompute_user_storage,
)
from routes.helpers import (
    DURATION_MAP,
)

bp = Blueprint('backup', __name__)


@bp.get("/api/backup/export")
@login_required
def export_backup():
    """Export full user data (exams, questions, attempts, responses, errors, notes, stars, settings) + images as ZIP."""
    exams = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).all()
    attempts = Attempt.query.filter_by(user_id=current_user.id).all()
    errors = ErrorEntry.query.filter_by(user_id=current_user.id).all()
    notes = Note.query.filter_by(user_id=current_user.id).filter(Note.deleted_at.is_(None)).all()

    payload = {
        "exported_at": utcnow().isoformat(),
        "settings": Setting.get_all_dict(current_user.id),
        "timezone": current_user.timezone,
        "exams": [e.to_dict(include_questions=True) for e in exams],
        "attempts": [
            {
                **a.to_dict(),
                "responses": [r.to_dict() for r in a.responses],
            }
            for a in attempts
        ],
        "errors": [
            {
                "question_id": e.question_id,
                "attempt_id": e.attempt_id,
                "last_attempt_id": e.last_attempt_id,
                "miss_count": e.miss_count,
                "exam_type": e.exam_type,
                "reason_tag": e.reason_tag,
                "status": e.status,
                "note": e.note,
                "times_retried": e.times_retried,
            }
            for e in errors
        ],
        "notes": [{"question_id": n.question_id, "text": n.text} for n in notes],
    }

    if request.args.get("format") == "json":
        return jsonify(payload)

    buf = io.BytesIO()
    user_upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("backup.json", json.dumps(payload, indent=2, ensure_ascii=False))
        if user_upload_dir.exists():
            for fp in user_upload_dir.rglob("*"):
                if fp.is_file() and fp.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                    rel = fp.relative_to(user_upload_dir)
                    zf.write(fp, arcname=f"images/{rel}")
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name="examforge_backup.zip")

@bp.post("/api/backup/import")
@login_required
def import_backup():
    """Restore from ZIP (or JSON) with Pydantic validation, ID remapping, de-duplication & quota enforcement."""
    restored_folder_id = f"restored_{uuid.uuid4().hex[:10]}"
    dest_img_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / restored_folder_id
    img_remap: dict[str, str] = {}

    if "file" in request.files:
        f = request.files["file"]
        raw_bytes = f.read()
        if len(raw_bytes) > 25 * 1024 * 1024:
            return jsonify({"error": "Backup file exceeds 25 MB limit."}), 413
        if recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"]) + len(raw_bytes) > current_app.config["STORAGE_QUOTA_BYTES"]:
            return jsonify({"error": "Not enough storage quota to restore this backup."}), 413
        max_total_bytes = int(current_app.config.get("MAX_TOTAL_STORAGE_BYTES") or (450 * 1024 * 1024))
        if compute_total_upload_bytes(current_app.config["UPLOAD_FOLDER"]) + len(raw_bytes) > max_total_bytes:
            return jsonify({"error": "The server's storage is almost full. Delete old tests or ask the admin for a backup."}), 413
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
        except zipfile.BadZipFile:
            return jsonify({"error": "Invalid ZIP backup file."}), 400
        with zf:
            if "backup.json" not in zf.namelist():
                return jsonify({"error": "ZIP is missing backup.json."}), 400
            data = json.loads(zf.read("backup.json").decode("utf-8"))
            for name in zf.namelist():
                if name.startswith("images/") and not name.endswith("/"):
                    if ".." in Path(name).parts or name.startswith("/"):
                        continue
                    dest_img_dir.mkdir(parents=True, exist_ok=True)
                    fname = Path(name).name
                    (dest_img_dir / fname).write_bytes(zf.read(name))
                    old_rel_suffix = name[len("images/"):]
                    img_remap[old_rel_suffix] = f"{current_user.id}/{restored_folder_id}/{fname}"
    else:
        data = request.get_json(silent=True) or {}

    body = ImportBackupSchema.model_validate(data)
    if body.settings:
        allowed_s = SettingsUpdateSchema.model_validate(body.settings).model_dump(exclude_none=True)
        Setting.set_many(current_user.id, allowed_s)

    def _remap_img(orig_path: str | None) -> str | None:
        if not orig_path:
            return None
        for suffix, new_p in img_remap.items():
            if orig_path.endswith(suffix):
                return new_p
        return None

    exam_id_map: dict[int, int] = {}
    q_id_map: dict[int, int] = {}
    att_id_map: dict[int, int] = {}
    imported_exams = 0

    for ed in body.exams:
        title = str(ed.get("title", "Imported Exam"))[:200]
        # De-duplicate by title + created_at
        existing_ex = Exam.query.filter_by(user_id=current_user.id, title=title).filter(Exam.deleted_at.is_(None)).first()
        if existing_ex:
            if ed.get("id"):
                exam_id_map[int(ed["id"])] = existing_ex.id
            for qd in ed.get("questions") or []:
                match_q = Question.query.filter_by(exam_id=existing_ex.id, number=int(qd.get("number", 1))).first()
                if match_q and qd.get("id"):
                    q_id_map[int(qd["id"])] = match_q.id
            continue

        exam = Exam(
            user_id=current_user.id,
            title=title,
            type=ed.get("type", "1h") if ed.get("type") in DURATION_MAP else "1h",
            duration_min=int(ed.get("duration_min", 60)),
            marks_correct=float(ed.get("marks_correct", 4.0)),
            marks_negative=float(ed.get("marks_negative", 0.0)),
            shuffle_questions=bool(ed.get("shuffle_questions", False)),
            shuffle_options=bool(ed.get("shuffle_options", False)),
            source="pdf",
            pdf_filename=ed.get("pdf_filename"),
            is_demo=bool(ed.get("is_demo", False)),
        )
        db.session.add(exam)
        db.session.flush()
        if ed.get("id"):
            exam_id_map[int(ed["id"])] = exam.id

        for qd in ed.get("questions") or []:
            q = Question(
                exam_id=exam.id,
                number=int(qd.get("number", 1)),
                question_type=qd.get("question_type", "single_correct"),
                text=str(qd.get("text", "")),
                image_path=_remap_img(qd.get("image_path")),
                page_image_path=_remap_img(qd.get("page_image_path")),
                is_snapshot=bool(qd.get("is_snapshot", False)),
                correct_option=qd.get("correct_option"),
                explanation=str(qd.get("explanation", "")),
                subject=str(qd.get("subject", "General"))[:100],
                topic=str(qd.get("topic", "General"))[:100],
                confidence=float(qd.get("confidence", 1.0)),
                starred=bool(qd.get("starred", False)),
            )
            q.options = qd.get("options") or {}
            db.session.add(q)
            db.session.flush()
            if qd.get("id"):
                q_id_map[int(qd["id"])] = q.id
            if qd.get("note"):
                db.session.add(Note(user_id=current_user.id, question_id=q.id, text=str(qd["note"])))
        imported_exams += 1

    for ad in body.attempts:
        new_eid = exam_id_map.get(int(ad["exam_id"])) if ad.get("exam_id") else None
        if not new_eid:
            continue
        att = Attempt(
            user_id=current_user.id,
            exam_id=new_eid,
            status=ad.get("status", "submitted"),
            score=float(ad.get("score", 0.0)),
            max_score=float(ad.get("max_score", 0.0)),
            time_spent_sec=int(ad.get("time_spent_sec", 0)),
            remaining_sec=int(ad.get("remaining_sec", 0)),
            tab_switches=int(ad.get("tab_switches", 0)),
            is_retry=bool(ad.get("is_retry", False)),
            submitted_at=utcnow(),
        )
        db.session.add(att)
        db.session.flush()
        if ad.get("id"):
            att_id_map[int(ad["id"])] = att.id
        for rd in ad.get("responses") or []:
            new_qid = q_id_map.get(int(rd["question_id"])) if rd.get("question_id") else None
            if not new_qid:
                continue
            db.session.add(
                Response(
                    user_id=current_user.id,
                    attempt_id=att.id,
                    question_id=new_qid,
                    chosen_option=rd.get("chosen_option"),
                    status=rd.get("status", "not_visited"),
                    marked=bool(rd.get("marked", False)),
                    time_spent_sec=int(rd.get("time_spent_sec", 0)),
                    is_correct=rd.get("is_correct"),
                    rev=int(rd.get("rev", 0)),
                )
            )

    for errd in body.errors:
        new_qid = q_id_map.get(int(errd["question_id"])) if errd.get("question_id") else None
        new_aid = att_id_map.get(int(errd["attempt_id"])) if errd.get("attempt_id") else None
        if not new_qid or not new_aid:
            continue
        if not ErrorEntry.query.filter_by(user_id=current_user.id, question_id=new_qid).first():
            db.session.add(
                ErrorEntry(
                    user_id=current_user.id,
                    question_id=new_qid,
                    attempt_id=new_aid,
                    last_attempt_id=new_aid,
                    miss_count=int(errd.get("miss_count", 1)),
                    exam_type=errd.get("exam_type", "1h"),
                    reason_tag=errd.get("reason_tag") or None,
                    status=errd.get("status", "Unresolved"),
                    note=str(errd.get("note", "")),
                    times_retried=int(errd.get("times_retried", 0)),
                )
            )

    db.session.commit()
    recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"imported_exams": imported_exams})

