"""Blueprint routes for ExamForge."""

from __future__ import annotations

import io
import json
import os
import shutil
import uuid
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from models import (
    Asset,
    ParseJob,
    compute_asset_key,
    db,
)
from schemas import (
    CropRegionSchema,
    ReparseImportSchema,
    ReparsePageSchema,
)
from services.hosting import compute_total_upload_bytes
from services.importers.markdown_importer import parse_markdown
from services.importers.pdf_importer import MAX_PDF_PAGES, PdfImporter, crop_page_region
from services.sample_pdf import build_sample_v1_1_pdf_bytes, get_generator_prompt_text
from services.job_manager import (
    compute_sha256,
    get_job_for_user,
    recompute_user_storage,
    submit_pdf_parse_job,
)
from routes.helpers import (
    APP_VERSION,
)

bp = Blueprint('imports', __name__)


@bp.get("/api/diagnostics")
@login_required
def diagnostics():
    jobs = ParseJob.query.filter_by(user_id=current_user.id).order_by(ParseJob.created_at.desc()).limit(10).all()
    total_jobs = ParseJob.query.filter_by(user_id=current_user.id).count()
    cache_hits = ParseJob.query.filter_by(user_id=current_user.id, cache_hit=True).count()
    last_report = {}
    if jobs:
        try:
            last_report = json.loads(jobs[0].report_json or "{}")
        except Exception:
            last_report = {}
    return jsonify({
        "version": APP_VERSION,
        "total_parses": total_jobs,
        "cache_hits": cache_hits,
        "last_parse_report": last_report,
        "last_filename": jobs[0].filename if jobs else None,
        "backup": current_app.config.get("LAST_BACKUP_INFO", {}),
    })

@bp.post("/api/import")
@login_required
def import_questions():
    source = (request.form.get("source") or (request.json.get("source") if request.is_json else None) or "pdf").strip().lower()
    if source == "markdown":
        if not current_app.config.get("MARKDOWN_IMPORT", False) and os.getenv("MARKDOWN_IMPORT", "0").strip() != "1":
            return jsonify({"error": "Markdown import is disabled."}), 404
        body = request.get_json(silent=True) or {}
        try:
            result = parse_markdown(body.get("markdown", ""))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        result["exam_meta"]["type"] = result["exam_meta"].get("type") or (body.get("exam_type") if body.get("exam_type") in {"1h", "2h", "3h"} else "1h")
        return jsonify(result), 200
    if source != "pdf":
        return jsonify({"error": f"Import source '{source}' is not supported."}), 400

    if "file" not in request.files:
        return jsonify({"error": "Please choose a PDF file to upload."}), 400
    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "No PDF file selected."}), 400

    orig_name = secure_filename(file.filename)
    if not orig_name.lower().endswith(".pdf"):
        return jsonify({"error": "Please upload a PDF file (.pdf). Other file types are not supported."}), 400

    job_id = uuid.uuid4().hex[:12]
    job_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    saved_pdf = job_dir / f"{uuid.uuid4().hex}.pdf"
    file.save(str(saved_pdf))

    quota = current_app.config["STORAGE_QUOTA_BYTES"]
    real_used = recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    if real_used > quota:
        shutil.rmtree(job_dir, ignore_errors=True)
        recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
        return jsonify({
            "error": "You have reached your 200 MB storage limit. Empty trash or permanently delete unused tests to free up space."
        }), 413

    max_total_bytes = int(current_app.config.get("MAX_TOTAL_STORAGE_BYTES") or (450 * 1024 * 1024))
    total_used = compute_total_upload_bytes(current_app.config["UPLOAD_FOLDER"])
    if total_used > max_total_bytes:
        shutil.rmtree(job_dir, ignore_errors=True)
        recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
        return jsonify({
            "error": "The server's storage is almost full. Delete old tests or ask the admin for a backup."
        }), 413

    storage_warning = None
    if max_total_bytes > 0 and total_used >= 0.80 * max_total_bytes:
        pct = round((total_used / max_total_bytes) * 100.0, 1)
        storage_warning = f"Server storage is {pct}% full (over 80%). Delete old tests or ask the admin for a backup."

    ocr_lang = (request.form.get("ocr_lang") or "eng").strip()
    file_hash = compute_sha256(saved_pdf)
    parse_executor = current_app.config.get("PARSE_EXECUTOR", "process")
    max_pdf_pages = int(current_app.config.get("MAX_PDF_PAGES", MAX_PDF_PAGES))

    try:
        job_state = submit_pdf_parse_job(
            db_uri=current_app.config["SQLALCHEMY_DATABASE_URI"],
            job_id=job_id,
            user_id=current_user.id,
            pdf_path=saved_pdf,
            filename=orig_name,
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            cache_dir=current_app.config["CACHE_FOLDER"],
            ocr_lang=ocr_lang,
            sha256=file_hash,
            parse_executor=parse_executor,
            max_pdf_pages=max_pdf_pages,
        )
    except ValueError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
        return jsonify({"error": str(exc)}), 400

    recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    if storage_warning:
        job_state["storage_warning"] = storage_warning
    if parse_executor == "inline":
        if job_state.get("status") == "failed":
            return jsonify({"error": job_state.get("error") or "PDF parse failed.", **job_state}), 400
        return jsonify(job_state), 200
    return jsonify(job_state), 202


@bp.delete("/api/import/cache")
@login_required
def clear_import_cache():
    """Clear only the signed-in user's reusable PDF parse cache entries."""
    cache_dir = Path(current_app.config["CACHE_FOLDER"])
    removed = 0
    if cache_dir.exists():
        for cache_file in cache_dir.glob(f"{current_user.id}_*.json"):
            if cache_file.is_file() and not cache_file.is_symlink():
                cache_file.unlink(missing_ok=True)
                removed += 1
    return jsonify({"cleared": removed, "message": f"Cleared {removed} cached PDF parse(s)."})

@bp.get("/api/import/status/<job_id>")
@login_required
def import_status(job_id: str):
    cur = get_job_for_user(job_id, current_user.id)
    if not cur:
        return jsonify({"error": "Import job not found."}), 404
    if cur["status"] == "completed":
        recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify(cur)


@bp.post("/api/import/reparse")
@login_required
def reparse_import_without_cache():
    body = ReparseImportSchema.model_validate(request.get_json(silent=True) or {})
    old_job = ParseJob.query.filter_by(id=body.job_id, user_id=current_user.id).first()
    if not old_job:
        return jsonify({"error": "Import job not found."}), 404
    old_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / body.job_id
    original_pdfs = sorted(old_dir.glob("*.pdf")) if old_dir.exists() else []
    if not original_pdfs:
        return jsonify({"error": "Original PDF for this import is no longer available. Upload it again."}), 404

    new_job_id = uuid.uuid4().hex[:12]
    parse_executor = current_app.config.get("PARSE_EXECUTOR", "process")
    max_pdf_pages = int(current_app.config.get("MAX_PDF_PAGES", MAX_PDF_PAGES))
    try:
        state = submit_pdf_parse_job(
            db_uri=current_app.config["SQLALCHEMY_DATABASE_URI"],
            job_id=new_job_id,
            user_id=current_user.id,
            pdf_path=original_pdfs[0],
            filename=old_job.filename,
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            cache_dir=current_app.config["CACHE_FOLDER"],
            sha256=compute_sha256(original_pdfs[0]),
            skip_cache=True,
            parse_executor=parse_executor,
            max_pdf_pages=max_pdf_pages,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if parse_executor == "inline":
        if state.get("status") == "failed":
            return jsonify({"error": state.get("error") or "PDF re-parse failed.", **state}), 400
        return jsonify(state), 200
    return jsonify(state), 202

@bp.post("/api/import/crop")
@login_required
def manual_crop_question():
    body = CropRegionSchema.model_validate(request.get_json(silent=True) or {})
    try:
        out_rel = crop_page_region(
            current_app.config["UPLOAD_FOLDER"], current_user.id, body.page_image_path, body.x, body.y, body.w, body.h
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    norm_rel = out_rel.replace("\\", "/")
    fp = Path(current_app.config["UPLOAD_FOLDER"]) / norm_rel
    akey = compute_asset_key(current_user.id, norm_rel)
    sha = compute_sha256(fp) if fp.is_file() else None
    sz = fp.stat().st_size if fp.is_file() else 0
    parts = norm_rel.split("/")
    jid = parts[1] if len(parts) >= 2 else None
    if not Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first():
        db.session.add(
            Asset(
                user_id=current_user.id,
                job_id=jid,
                kind="diagram",
                asset_key=akey,
                sha256=sha,
                mime_type="image/webp",
                byte_size=sz,
                rel_path=norm_rel,
                storage="server",
            )
        )
        db.session.commit()
    return jsonify({
        "image_path": out_rel,
        "asset_key": akey,
        "sha256": sha,
        "byte_size": sz,
        "url": f"/uploads/{out_rel}",
    })

@bp.post("/api/import/reparse-page")
@login_required
def reparse_import_page():
    body = ReparsePageSchema.model_validate(request.get_json(silent=True) or {})
    job = ParseJob.query.filter_by(id=body.job_id, user_id=current_user.id).first()
    if not job:
        return jsonify({"error": "Import job not found."}), 404
    job_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(current_user.id) / body.job_id
    pdfs = sorted(job_dir.glob("*.pdf")) if job_dir.exists() else []
    if not pdfs:
        return jsonify({"error": "Original PDF for this import job is no longer available."}), 404
    try:
        importer = PdfImporter(
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            job_id=body.job_id,
            user_id=current_user.id,
        )
        questions = importer.parse_single_page(pdfs[0], body.page_number, mode=body.mode)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"questions": questions, "page_number": body.page_number, "mode": body.mode})


@bp.get("/api/import/sample-pdf")
@login_required
def download_sample_pdf():
    """Download the structured Format V1.1 all-types reference and sample exam PDF."""
    pdf_bytes = build_sample_v1_1_pdf_bytes()
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name="ExamForge_Sample_V1_1_All_Types.pdf",
    )


@bp.get("/api/import/generator-prompt")
@login_required
def download_generator_prompt():
    """Download the AI formatter prompt matching ExamForge Format V1.1."""
    return Response(
        get_generator_prompt_text(),
        mimetype="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ExamForge_AI_Formatter_Prompt_V1_1.txt"',
            "Cache-Control": "no-store",
        },
    )


# ------------------------------------------------------------------
# Exams CRUD (SQL Aggregate Subqueries — Zero N+1) + Demo + Trash
# ------------------------------------------------------------------
