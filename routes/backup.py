"""Blueprint routes for ExamForge."""

from __future__ import annotations

import hashlib
import io
import json
import uuid
import zipfile
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_login import current_user, login_required

from models import (
    ArenaDailyNote,
    Asset,
    Attempt,
    ErrorEntry,
    Exam,
    ExamTarget,
    Note,
    Question,
    QuestionGroup,
    Response,
    Setting,
    Takeaway,
    compute_asset_key,
    db,
    utcnow,
)
from schemas import (
    ImportBackupSchema,
    SettingsUpdateSchema,
)
from services.analytics import get_zone, to_local_date
from services.hosting import compute_total_upload_bytes
from services.job_manager import (
    recompute_user_storage,
)
from routes.helpers import (
    DURATION_MAP,
)

bp = Blueprint('backup', __name__)

BACKUP_MANIFEST_VERSION = 2
BACKUP_SCHEMA_REVISION = "a7c9e24b1d30"


def _parse_iso_dt(val: str | None):
    if not val:
        return None
    try:
        from datetime import datetime, timezone

        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        return None


@bp.get("/api/backup/export")
@login_required
def export_backup():
    """Export full user data (exams, questions, attempts, responses, errors, notes, takeaways, day_notes, stars, settings) + images as ZIP."""
    exams = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).all()
    attempts = Attempt.query.filter_by(user_id=current_user.id).all()
    errors = ErrorEntry.query.filter_by(user_id=current_user.id).all()
    notes = Note.query.filter_by(user_id=current_user.id).filter(Note.deleted_at.is_(None)).all()
    takeaways = Takeaway.query.filter_by(user_id=current_user.id).all()
    day_notes = (
        ArenaDailyNote.query.filter_by(user_id=current_user.id)
        .order_by(ArenaDailyNote.local_date.desc(), ArenaDailyNote.is_day_note.desc(), ArenaDailyNote.id.asc())
        .all()
    )
    exam_targets = ExamTarget.query.filter_by(user_id=current_user.id).order_by(ExamTarget.id.asc()).all()
    assets = Asset.query.filter_by(user_id=current_user.id).all()
    exported_at = utcnow().isoformat()
    app_version = current_app.config.get("APP_VERSION", "2.4.0")

    manifest = {
        "manifest_version": BACKUP_MANIFEST_VERSION,
        "app_version": app_version,
        "schema_revision": BACKUP_SCHEMA_REVISION,
        "exported_at": exported_at,
        "counts": {
            "exams": len(exams),
            "attempts": len(attempts),
            "errors": len(errors),
            "notes": len(notes),
            "takeaways": len(takeaways),
            "day_notes": len(day_notes),
            "exam_targets": len(exam_targets),
            "assets": len(assets),
        },
    }

    payload = {
        "manifest": manifest,
        "exported_at": exported_at,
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
        "takeaways": [t.to_dict() for t in takeaways],
        "day_notes": [dn.to_dict() for dn in day_notes],
        "exam_targets": [et.to_dict() for et in exam_targets],
        "assets": [a.to_dict() for a in assets],
    }

    if request.args.get("format") == "json":
        return jsonify(payload)

    buf = io.BytesIO()
    user_upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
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
            if "manifest.json" in zf.namelist():
                try:
                    zip_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                    mv = int(zip_manifest.get("manifest_version", 1) or 1)
                    if mv > BACKUP_MANIFEST_VERSION:
                        return jsonify({"error": f"Unsupported backup manifest version {mv}."}), 400
                except (ValueError, KeyError, TypeError):
                    return jsonify({"error": "Invalid manifest.json in backup ZIP."}), 400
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
    manifest_ver = int((body.manifest or {}).get("manifest_version", 1) or 1)
    if manifest_ver > BACKUP_MANIFEST_VERSION:
        return jsonify({"error": f"Unsupported backup manifest version {manifest_ver}."}), 400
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
            submit_unlock_minutes=max(0, int(ed.get("submit_unlock_minutes", 10))),
            shuffle_questions=bool(ed.get("shuffle_questions", False)),
            shuffle_options=bool(ed.get("shuffle_options", False)),
            source="pdf",
            pdf_filename=ed.get("pdf_filename"),
            is_demo=bool(ed.get("is_demo", False)),
        )
        from schemas import validate_marks_by_type
        from services.grading import TYPED_QUESTION_TYPES, parse_answer_key_expression

        if ed.get("marks_by_type"):
            exam.marks_by_type = validate_marks_by_type(ed.get("marks_by_type"))
        if isinstance(ed.get("key_meta"), dict):
            exam.key_meta = ed.get("key_meta")
        db.session.add(exam)
        db.session.flush()
        for gd in ed.get("groups") or []:
            gkey = str(gd.get("group_id") or gd.get("group_key") or "").strip()[:64]
            if not gkey:
                continue
            grp = QuestionGroup(
                exam_id=exam.id,
                group_key=gkey,
                title=str(gd.get("title") or "")[:200] or None,
                content=str(gd.get("content") or ""),
                content_format="md" if gd.get("content_format") == "md" else "plain",
            )
            grp.figures = gd.get("figures") if isinstance(gd.get("figures"), list) else []
            db.session.add(grp)
        if ed.get("id"):
            exam_id_map[int(ed["id"])] = exam.id

        for qd in ed.get("questions") or []:
            raw_qtype = str(qd.get("question_type", "single_correct") or "single_correct")
            qtype = "tita" if raw_qtype == "numerical" else raw_qtype
            akind = str(qd.get("answer_kind") or ("number" if raw_qtype == "numerical" else "text"))
            q = Question(
                exam_id=exam.id,
                number=int(qd.get("number", 1)),
                source_number=int(qd["source_number"]) if qd.get("source_number") is not None else None,
                question_type=qtype,
                text=str(qd.get("text", "")),
                image_path=_remap_img(qd.get("image_path")),
                page_image_path=_remap_img(qd.get("page_image_path")),
                is_snapshot=bool(qd.get("is_snapshot", False)),
                option_label_style=str(qd.get("option_label_style") or "alpha"),
                correct_option=qd.get("correct_option"),
                answer_source=str(qd.get("answer_source") or "manual")[:40],
                answer_kind=akind,
                abs_tol=float(qd.get("abs_tol", 0.0) or 0.0),
                rel_tol=float(qd.get("rel_tol", 0.0) or 0.0),
                blank_count=max(1, int(qd.get("blank_count", 1) or 1)),
                marks_correct=float(qd["marks_correct"]) if qd.get("marks_correct") is not None else None,
                marks_negative=float(qd["marks_negative"]) if qd.get("marks_negative") is not None else None,
                explanation=str(qd.get("explanation", "")),
                subject=str(qd.get("subject", "General"))[:100],
                topic=str(qd.get("topic", "General"))[:100],
                topic_path=(str(qd.get("topic_path") or "").strip()[:300] or None),
                year=int(qd["year"]) if qd.get("year") is not None else None,
                source=(str(qd.get("source") or "").strip()[:200] or None),
                content_format="md" if qd.get("content_format") == "md" else "plain",
                model_answer=str(qd.get("model_answer") or "") or None,
                word_min=int(qd["word_min"]) if qd.get("word_min") is not None else None,
                word_max=int(qd["word_max"]) if qd.get("word_max") is not None else None,
                group_id=(str(qd.get("group_id") or "").strip()[:64] or None),
                confidence=float(qd.get("confidence", 1.0)),
                low_confidence=(
                    bool(qd.get("low_confidence"))
                    if qd.get("low_confidence") is not None
                    else float(qd.get("confidence", 1.0)) < 0.7
                ),
                starred=bool(qd.get("starred", False)),
                starred_at=_parse_iso_dt(qd.get("starred_at")) if qd.get("starred") else None,
                takeaway=(str(qd.get("takeaway") or "").strip()[:300] or None),
            )
            q.options = qd.get("options") or {}
            q.tags = qd.get("tags") if isinstance(qd.get("tags"), list) else []
            q.rubric = qd.get("rubric") if isinstance(qd.get("rubric"), list) else []
            q.figures = qd.get("figures") if isinstance(qd.get("figures"), list) else []
            pw_list = qd.get("parse_warnings")
            if isinstance(pw_list, list):
                q.parse_warnings = [str(w).strip()[:300] for w in pw_list if str(w).strip()][:30]
            acc = qd.get("accepted_answers")
            if isinstance(acc, list) and acc:
                q.accepted_answers = acc
            elif qtype in TYPED_QUESTION_TYPES and q.correct_option:
                parsed_ak = parse_answer_key_expression(q.correct_option, question_type=qtype, hint_answer_kind=akind)
                q.accepted_answers = parsed_ak["accepted_answers"]
                if q.abs_tol == 0.0 and parsed_ak["abs_tol"] > 0.0:
                    q.abs_tol = parsed_ak["abs_tol"]
                if q.blank_count == 1 and parsed_ak["blank_count"] > 1:
                    q.blank_count = parsed_ak["blank_count"]
            q.audit_log = qd.get("audit_log") if isinstance(qd.get("audit_log"), list) else []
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
        sub_dt = _parse_iso_dt(ad.get("submitted_at")) or utcnow()
        start_dt = _parse_iso_dt(ad.get("started_at")) or sub_dt
        ld_val = None
        if ad.get("local_date"):
            try:
                from datetime import date as _date_cls

                ld_val = _date_cls.fromisoformat(str(ad["local_date"])[:10])
            except ValueError:
                ld_val = None
        if ld_val is None and ad.get("status", "submitted") == "submitted":
            ld_val = to_local_date(sub_dt, get_zone(current_user.timezone))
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
            started_at=start_dt,
            submitted_at=sub_dt if ad.get("status", "submitted") == "submitted" else None,
            local_date=ld_val,
        )
        db.session.add(att)
        db.session.flush()
        if ad.get("id"):
            att_id_map[int(ad["id"])] = att.id
        for rd in ad.get("responses") or []:
            new_qid = q_id_map.get(int(rd["question_id"])) if rd.get("question_id") else None
            if not new_qid:
                continue
            resp_obj = Response(
                user_id=current_user.id,
                attempt_id=att.id,
                question_id=new_qid,
                chosen_option=rd.get("chosen_option"),
                answer_text=rd.get("answer_text"),
                review_status=str(rd.get("review_status") or "na")[:20],
                marks_awarded=float(rd["marks_awarded"]) if rd.get("marks_awarded") is not None else None,
                status=rd.get("status", "not_visited"),
                marked=bool(rd.get("marked", False)),
                time_spent_sec=int(rd.get("time_spent_sec", 0)),
                is_correct=rd.get("is_correct"),
                override_correct=rd.get("override_correct"),
                rev=int(rd.get("rev", 0)),
            )
            resp_obj.self_scores = rd.get("self_scores") if isinstance(rd.get("self_scores"), list) else []
            resp_obj.answer_attachments = rd.get("answer_attachments") if isinstance(rd.get("answer_attachments"), list) else []
            db.session.add(resp_obj)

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

    for nd in body.notes:
        new_qid = q_id_map.get(int(nd["question_id"])) if nd.get("question_id") else None
        if not new_qid or not nd.get("text"):
            continue
        if not Note.query.filter_by(user_id=current_user.id, question_id=new_qid, deleted_at=None).first():
            db.session.add(Note(user_id=current_user.id, question_id=new_qid, text=str(nd["text"])))

    for td in body.takeaways:
        new_qid = q_id_map.get(int(td["question_id"])) if td.get("question_id") else None
        if not new_qid:
            continue
        if not Takeaway.query.filter_by(user_id=current_user.id, question_id=new_qid).first():
            tk_obj = Takeaway(
                user_id=current_user.id,
                question_id=new_qid,
                text=str(td.get("text") or "")[:300],
                source=str(td.get("source") or "auto")[:16] if td.get("source") in {"author", "auto", "user"} else "auto",
                excluded=bool(td.get("excluded", False)),
                pinned=bool(td.get("pinned", False)),
                got_it_count=int(td.get("got_it_count") or 0),
                last_reviewed_at=_parse_iso_dt(td.get("last_reviewed_at")),
                due_at=_parse_iso_dt(td.get("due_at")),
            )
            db.session.add(tk_obj)

    for dnd in body.day_notes:
        d_str = str(dnd.get("local_date") or "").strip()[:10]
        if not d_str:
            continue
        is_dn = bool(dnd.get("is_day_note", True))
        existing_dn = ArenaDailyNote.query.filter_by(
            user_id=current_user.id, local_date=d_str, is_day_note=True
        ).first()
        if existing_dn and is_dn:
            continue
        body_val = str(dnd.get("content_md") if dnd.get("content_md") is not None else dnd.get("body_md") or "")[:20000]
        dn_obj = ArenaDailyNote(
            user_id=current_user.id,
            local_date=d_str,
            title=str(dnd.get("title") or "")[:160],
            content_md=body_val,
            mood=int(dnd["mood"]) if dnd.get("mood") is not None else None,
            energy=int(dnd["energy"]) if dnd.get("energy") is not None else None,
            rev=int(dnd.get("rev") or 0),
            is_day_note=is_dn,
        )
        if isinstance(dnd.get("tags"), list):
            dn_obj.tags = dnd["tags"]
        db.session.add(dn_obj)

    from datetime import date as _date_cls
    for etd in body.exam_targets:
        nm = str(etd.get("name") or "").strip()[:120]
        ed_raw = str(etd.get("exam_date") or "").strip()[:10]
        if not nm or not ed_raw:
            continue
        try:
            ed_val = _date_cls.fromisoformat(ed_raw)
        except ValueError:
            continue
        if ExamTarget.query.filter_by(user_id=current_user.id, name=nm, exam_date=ed_val).first():
            continue
        db.session.add(ExamTarget(
            user_id=current_user.id,
            name=nm,
            exam_date=ed_val,
            target_metric="score" if etd.get("target_metric") == "score" else "percent",
            target_value=float(etd.get("target_value") or 80.0),
            daily_questions_goal=int(etd.get("daily_questions_goal") or 30),
            daily_hours_goal=float(etd.get("daily_hours_goal") or 2.0),
            pinned=bool(etd.get("pinned", False)),
            active=bool(etd.get("active", True)),
        ))

    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    for ad in body.assets:
        new_eid = exam_id_map.get(int(ad["exam_id"])) if ad.get("exam_id") else None
        new_qid = q_id_map.get(int(ad["question_id"])) if ad.get("question_id") else None
        orig_rel = ad.get("rel_path")
        remapped_rel = _remap_img(orig_rel)
        storage = "server" if remapped_rel else str(ad.get("storage") or "device")
        asset_key = str(ad.get("asset_key") or "").strip()
        if remapped_rel:
            asset_key = compute_asset_key(current_user.id, remapped_rel)
        elif not asset_key and orig_rel:
            asset_key = compute_asset_key(current_user.id, orig_rel)
        if not asset_key:
            continue
        sha = ad.get("sha256")
        byte_size = int(ad.get("byte_size") or 0)
        if remapped_rel and (upload_root / remapped_rel).is_file():
            raw = (upload_root / remapped_rel).read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            byte_size = len(raw)
        if not Asset.query.filter_by(user_id=current_user.id, asset_key=asset_key).first():
            db.session.add(
                Asset(
                    user_id=current_user.id,
                    exam_id=new_eid,
                    question_id=new_qid,
                    kind=str(ad.get("kind") or "diagram"),
                    asset_key=asset_key[:64],
                    sha256=str(sha)[:64] if sha else None,
                    mime_type=str(ad.get("mime_type") or "image/webp")[:64],
                    byte_size=byte_size,
                    rel_path=remapped_rel or (str(orig_rel)[:255] if orig_rel else None),
                    storage=storage if storage in {"server", "device"} else "device",
                    acked_at=utcnow() if storage == "device" else None,
                )
            )

    for _old_qid, new_qid in q_id_map.items():
        q_obj = db.session.get(Question, new_qid)
        if not q_obj:
            continue
        for kind_name, rel_p in (("diagram", q_obj.image_path), ("page", q_obj.page_image_path)):
            if not rel_p:
                continue
            akey = compute_asset_key(current_user.id, rel_p)
            if not Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first():
                fpath = upload_root / rel_p
                sha = hashlib.sha256(fpath.read_bytes()).hexdigest() if fpath.is_file() else None
                bs = fpath.stat().st_size if fpath.is_file() else 0
                db.session.add(
                    Asset(
                        user_id=current_user.id,
                        exam_id=q_obj.exam_id,
                        question_id=q_obj.id,
                        kind=kind_name,
                        asset_key=akey,
                        sha256=sha,
                        byte_size=bs,
                        rel_path=rel_p,
                        storage="server",
                    )
                )

    db.session.commit()
    recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"imported_exams": imported_exams})

