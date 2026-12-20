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
from services.importers.core import MAX_PDF_PAGES, check_markdown_diagnostics
from services.importers.markdown_importer import (
    MAX_MARKDOWN_BYTES,
    parse_ipynb_notebook,
    parse_json_exam,
    parse_markdown,
    parse_markdown_zip,
)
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
        exam_type_req = (
            (request.form.get("exam_type") if not request.is_json else None)
            or ((request.get_json(silent=True) or {}).get("exam_type") if request.is_json else None)
        )
        eff_type = exam_type_req if exam_type_req in {"1h", "2h", "3h"} else "1h"

        if "file" in request.files:
            up_file = request.files["file"]
            fname = secure_filename(up_file.filename or "import.md")
            raw_bytes = up_file.read()
            if not raw_bytes or len(raw_bytes) > 25 * 1024 * 1024:
                return jsonify({"error": "Uploaded file is empty or exceeds size limit."}), 400
            low = fname.lower()
            try:
                if low.endswith(".zip"):
                    job_id = uuid.uuid4().hex[:12]
                    quota = int(current_app.config["STORAGE_QUOTA_BYTES"])
                    used = recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
                    if used + len(raw_bytes) > quota:
                        return jsonify({"error": "Storage quota exceeded. Free up space first."}), 413
                    result = parse_markdown_zip(
                        raw_bytes,
                        upload_dir=current_app.config["UPLOAD_FOLDER"],
                        user_id=current_user.id,
                        job_id=job_id,
                        filename=fname,
                    )
                    result["job_id"] = job_id
                elif low.endswith(".json"):
                    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
                        return jsonify({"error": "JSON file exceeds 2 MB limit."}), 413
                    result = parse_json_exam(raw_bytes.decode("utf-8", errors="replace"), filename=fname)
                elif low.endswith(".ipynb"):
                    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
                        return jsonify({"error": "Notebook file exceeds 2 MB limit."}), 413
                    result = parse_ipynb_notebook(raw_bytes.decode("utf-8", errors="replace"), filename=fname)
                elif low.endswith((".md", ".markdown", ".txt")):
                    if len(raw_bytes) > MAX_MARKDOWN_BYTES:
                        return jsonify({"error": "File exceeds 2 MB limit."}), 413
                    result = parse_markdown(raw_bytes.decode("utf-8", errors="replace"), filename=fname)
                else:
                    return jsonify({"error": "Unsupported file type. Upload .md, .txt, .zip, .json, or .ipynb."}), 400
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            if result.get("exam_meta") is None:
                result["exam_meta"] = {}
            result["exam_meta"]["type"] = result["exam_meta"].get("type") or eff_type
            return jsonify(result), 200

        body = request.get_json(silent=True) or {}
        try:
            if isinstance(body.get("json_data"), dict):
                result = parse_json_exam(json.dumps(body["json_data"]), filename=body.get("filename") or "import.json")
            else:
                result = parse_markdown(body.get("markdown", ""))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if result.get("exam_meta") is None:
            result["exam_meta"] = {}
        result["exam_meta"]["type"] = result["exam_meta"].get("type") or eff_type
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
        from services.importers.pdf_importer import crop_page_region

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
        from services.importers.pdf_importer import PdfImporter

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
    from services.sample_pdf import build_sample_v1_1_pdf_bytes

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
    from services.sample_pdf import get_generator_prompt_text

    return Response(
        get_generator_prompt_text(),
        mimetype="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ExamForge_AI_Formatter_Prompt_V1_1.txt"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/api/import/generator-prompt-v1-2")
@login_required
def download_generator_prompt_v1_2():
    """Download the STEM Format V1.2 AI generator prompt."""
    from services.sample_pdf import get_generator_prompt_text

    prompt_path = Path(current_app.root_path) / "docs" / "GENERATOR_PROMPT_V1_2.txt"
    text = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else get_generator_prompt_text()
    return Response(
        text,
        mimetype="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ExamForge_AI_Formatter_Prompt_V1_2_STEM.txt"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/api/import/sample-stem.md")
@login_required
def download_sample_stem_md():
    """Download the original 30-question ML/DL STEM sample paper in Format V1.2 Markdown."""
    from services.sample_stem import get_sample_stem_markdown

    return Response(
        get_sample_stem_markdown(),
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ExamForge_Sample_V1_2_ML_DL_30Q.md"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/api/import/sample-stem.json")
@login_required
def download_sample_stem_json():
    """Download the original 30-question ML/DL STEM sample paper in Format V1.2 JSON."""
    from services.sample_stem import get_sample_stem_json_bytes

    return Response(
        get_sample_stem_json_bytes(),
        mimetype="application/json; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ExamForge_Sample_V1_2_ML_DL_30Q.json"',
            "Cache-Control": "no-store",
        },
    )


@bp.get("/api/import/sample-stem.pdf")
@login_required
def download_sample_stem_pdf():
    """Download the original 30-question ML/DL STEM sample paper as a structured Format V1.2 PDF."""
    from services.sample_stem import build_sample_v1_2_pdf_bytes

    pdf_bytes = build_sample_v1_2_pdf_bytes()
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name="ExamForge_Sample_V1_2_ML_DL_30Q.pdf",
    )


@bp.get("/api/import/samples")
@login_required
def list_import_samples():
    """Return built-in original STEM samples and Format V1.2/V1.1 prompts for the Format Panel."""
    from services.sample_pdf import get_generator_prompt_text
    from services.sample_stem import get_sample_stem_markdown

    prompt_path = Path(current_app.root_path) / "docs" / "GENERATOR_PROMPT_V1_2.txt"
    prompt_v12 = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else ""
    prompt_v11 = get_generator_prompt_text()
    guide_path = Path(current_app.root_path) / "docs" / "FORMAT_V1_2.md"
    guide_md = guide_path.read_text(encoding="utf-8") if guide_path.is_file() else ""
    full_md = get_sample_stem_markdown()
    # Build focused quick samples (original content) covering math/code, charts/diagrams, and written answers
    math_code_sample = "\n".join([
        "FORMAT: V1.2",
        "EXAM TITLE: ML Math & PyTorch Quick Sample",
        "EXAM TYPE: 15m",
        "MARKS PER CORRECT: 4",
        "NEGATIVE MARKING: 1",
        "SUBMIT UNLOCK: 0",
        "",
        "## Deep Learning / Autograd",
        "Q1. What output shape does `nn.Conv2d(3, 16, kernel_size=3, padding=1)` produce on input shape `(8, 3, 32, 32)`? {type=tita answer_kind=tuple}",
        "```python",
        "import torch.nn as nn",
        "layer = nn.Conv2d(3, 16, kernel_size=3, padding=1)",
        "```",
        "",
        "S1. Answer: (8, 16, 32, 32). With stride 1 and padding 1 on kernel 3, spatial dimensions remain 32x32.",
    ])
    written_sample = "\n".join([
        "FORMAT: V1.2",
        "EXAM TITLE: Gradient Vanishing & Normalization Sample",
        "EXAM TYPE: 15m",
        "MARKS PER CORRECT: 5",
        "NEGATIVE MARKING: 0",
        "SUBMIT UNLOCK: 0",
        "",
        "## Deep Learning / Normalization",
        "Q1. Explain why LayerNorm is preferred over BatchNorm in Transformer decoder blocks. {type=long_answer marks=5 word_min=40 word_max=180}",
        "Model answer:",
        "LayerNorm normalizes across the hidden feature dimension independently for each token position and batch item, avoiding cross-token leakage and small-batch variance.",
        "Rubric:",
        "- Normalizes per token across hidden features rather than batch dimension (2 marks) [keywords: token, feature, batch]",
        "- Works consistently for variable sequence lengths and inference batch size 1 (2 marks) [keywords: variable, sequence, inference]",
        "- Prevents causal future token leakage across sequences (1 mark) [keywords: causal, leakage]",
    ])
    di_va_dm_sample = "\n".join([
        "FORMAT: V1.2",
        "EXAM TITLE: Verbal Passage, DM Caselet & DI Pie Chart Sample",
        "EXAM TYPE: 1h",
        "MARKS PER CORRECT: 4",
        "NEGATIVE MARKING: 1",
        "SUBMIT UNLOCK: 0",
        "",
        "## Verbal Ability",
        ":::group 1-1 title=\"Passage: Scientific Revisability\"",
        "Progress in empirical inquiry rarely comes from clinging to comfortable models; instead, disciplined falsification highlights subtle discrepancies that refine explanatory frameworks.",
        ":::",
        "Q1. {type=passage difficulty=Easy} According to the passage, what primarily drives progress in empirical inquiry?",
        "A) Disciplined falsification exposing model discrepancies",
        "B) Avoiding anomaly detection",
        "C) Ignoring empirical discrepancies",
        "D) Preserving unexamined assumptions",
        "",
        "## Quantitative Ability & Data Interpretation",
        ":::group 2-3 title=\"DI: Quarterly Widget Share (Pie Chart)\"",
        "The chart and table show the percentage distribution of 400 widgets produced across four shifts.",
        "",
        "| Shift | Share | Widgets |",
        "| :--- | :---: | :---: |",
        "| Morning | 35% | 140 |",
        "| Afternoon | 25% | 100 |",
        "| Evening | 25% | 100 |",
        "| Night | 15% | 60 |",
        "",
        "```chart",
        '{"type":"pie","title":"Shift Production Share (%)","labels":["Morning","Afternoon","Evening","Night"],"datasets":[{"label":"Share (%)","data":[35,25,25,15]}]}',
        "```",
        ":::",
        "Q2. {type=passage difficulty=Easy} How many widgets were produced during the Morning shift?",
        "A) 100",
        "B) 120",
        "C) 140",
        "D) 160",
        "",
        "Q3. {type=passage difficulty=Medium} What is the ratio of Night shift output to Afternoon shift output?",
        "A) 3 : 5",
        "B) 2 : 5",
        "C) 3 : 4",
        "D) 4 : 5",
        "",
        "=== ANSWER KEY ===",
        "1. A",
        "2. C",
        "3. A",
        "",
        "=== SOLUTIONS ===",
        "S1. Answer: A. Disciplined falsification exposes discrepancies that refine frameworks.",
        "S2. Answer: C. 35% of 400 = 140 widgets.",
        "S3. Answer: A. 60 : 100 simplifies cleanly to 3 : 5.",
    ])
    return jsonify({
        "prompt_v12": prompt_v12,
        "prompt_v11": prompt_v11,
        "guide_md": guide_md,
        "samples": [
            {"id": "ml_dl_30q", "title": "ML & Deep Learning 30Q Bank (Full V1.2)", "count": 30, "markdown": full_md},
            {"id": "math_code_mini", "title": "PyTorch & Tensor Shape Mini Sample", "count": 1, "markdown": math_code_sample},
            {"id": "written_rubric_mini", "title": "Written Answer & Rubric Sample", "count": 1, "markdown": written_sample},
            {"id": "di_va_dm_mini", "title": "Verbal Passage + DI Table & Pie Chart Sample", "count": 3, "markdown": di_va_dm_sample},
        ],
    })


@bp.post("/api/import/markdown/check")
@login_required
def live_check_markdown():
    """Live server-side syntax check for Markdown/Format V1.2 panel."""
    if not current_app.config.get("MARKDOWN_IMPORT", False) and os.getenv("MARKDOWN_IMPORT", "0").strip() != "1":
        return jsonify({"error": "Markdown import is disabled."}), 404
    body = request.get_json(silent=True) or {}
    md_text = str(body.get("markdown") or "")
    if len(md_text.encode("utf-8")) > MAX_MARKDOWN_BYTES:
        return jsonify({"error": "Markdown exceeds 2 MB limit."}), 413
    return jsonify(check_markdown_diagnostics(md_text))


# ------------------------------------------------------------------
# Exams CRUD (SQL Aggregate Subqueries — Zero N+1) + Demo + Trash
# ------------------------------------------------------------------
