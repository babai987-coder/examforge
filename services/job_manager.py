"""DB-backed ParseJob manager with ProcessPoolExecutor (120s timeout), versioned cache, and disk cleanup."""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import threading
from concurrent.futures import ProcessPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

from models import Asset, Exam, ParseJob, Question, User, compute_asset_key, db, utcnow
from services.importers.core import MAX_PDF_PAGES

PARSER_VERSION = "3.1"

logger = logging.getLogger("examforge.jobs")

_PROCESS_POOL: ProcessPoolExecutor | None = None
_PROCESS_POOL_LOCK = threading.Lock()
JOB_TIMEOUT_SEC = 120


def _get_process_pool() -> ProcessPoolExecutor:
    """Lazily initialize ProcessPoolExecutor only when PARSE_EXECUTOR='process'."""
    global _PROCESS_POOL
    if _PROCESS_POOL is None:
        with _PROCESS_POOL_LOCK:
            if _PROCESS_POOL is None:
                _PROCESS_POOL = ProcessPoolExecutor(max_workers=2)
    return _PROCESS_POOL


def compute_sha256(file_path: str | Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_assets_manifest_for_payload(
    payload: dict[str, Any],
    upload_dir: str | Path,
    user_id: int,
    job_id: str | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic asset metadata (asset_key, sha256, byte_size, kind, url) for all images in a parse payload."""
    base = Path(upload_dir).resolve()
    seen: set[str] = set()
    manifest: list[dict[str, Any]] = []

    def _add_rel(rel: str | None, kind: str) -> None:
        if not rel:
            return
        norm_rel = str(rel).replace("\\", "/")
        if norm_rel in seen:
            return
        seen.add(norm_rel)
        fp = (base / norm_rel).resolve()
        try:
            fp.relative_to(base)
        except ValueError:
            return
        if not fp.is_file():
            return
        low = norm_rel.lower()
        mime = "image/png" if low.endswith(".png") else ("image/jpeg" if low.endswith((".jpg", ".jpeg")) else "image/webp")
        manifest.append(
            {
                "asset_key": compute_asset_key(user_id, norm_rel),
                "rel_path": norm_rel,
                "url": f"/uploads/{norm_rel}",
                "sha256": compute_sha256(fp),
                "byte_size": fp.stat().st_size,
                "mime_type": mime,
                "kind": kind,
                "job_id": job_id,
            }
        )

    for rel in payload.get("page_images") or []:
        _add_rel(rel, "page")
    for q in payload.get("questions") or []:
        _add_rel(q.get("image_path"), "diagram")
        _add_rel(q.get("page_image_path"), "page")
    return manifest


def compute_user_disk_bytes(upload_root: str | Path, user_id: int) -> int:
    """Compute real disk bytes of uploads/<user_id>/."""
    user_dir = Path(upload_root) / str(user_id)
    if not user_dir.exists():
        return 0
    total = 0
    for p in user_dir.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def recompute_user_storage(user_id: int, upload_root: str | Path) -> int:
    total = compute_user_disk_bytes(upload_root, user_id)
    u = db.session.get(User, user_id)
    if u:
        u.storage_bytes = total
        db.session.commit()
    return total


def _run_parse_in_process(
    db_uri: str,
    job_id: str,
    user_id: int,
    pdf_path: str,
    filename: str,
    upload_dir: str,
    cache_file_path: str,
    result_file_path: str,
    ocr_lang: str,
    file_hash: str,
    max_pages: int = MAX_PDF_PAGES,
) -> dict[str, Any]:
    """Top-level picklable worker executed in ProcessPoolExecutor, Thread, or Inline."""
    engine = create_engine(db_uri)

    def _update_progress(prog: dict[str, Any]) -> None:
        try:
            with engine.begin() as conn:
                conn.execute(
                    text("UPDATE parse_jobs SET status='processing', pages_done=:pd, total_pages=:tp, updated_at=:now WHERE id=:jid"),
                    {"pd": prog.get("pages_done", 0), "tp": prog.get("total_pages", 0), "now": utcnow(), "jid": job_id},
                )
        except Exception:
            pass

    try:
        from services.importers.pdf_importer import PdfImporter

        importer = PdfImporter(
            upload_dir=upload_dir,
            job_id=job_id,
            user_id=user_id,
            ocr_lang=ocr_lang,
            progress_cb=_update_progress,
        )
        questions = importer.parse(pdf_path, max_pages=max_pages)
        meta = getattr(importer, "last_metadata", {})
        payload = {
            "source": "pdf",
            "filename": filename,
            "job_id": job_id,
            "user_id": user_id,
            "parser_version": PARSER_VERSION,
            "sha256": file_hash,
            "cache_hit": False,
            "questions": questions,
            "page_images": meta.get("page_images", []),
            "page_thumbs": meta.get("page_thumbs", []),
            "detected_answers": meta.get("detected_answers", {}),
            "warnings": meta.get("warnings", []),
            "total_pages": meta.get("page_count") or meta.get("total_pages", 0),
            "validation_report": meta.get("validation") or meta.get("validation_report", {}),
            "format": meta.get("format", "generic"),
            "exam_meta": meta.get("exam_meta"),
            "validation_banner": meta.get("validation_banner"),
            "v1_errors": meta.get("v1_errors", []),
            "has_answer_key": bool(meta.get("has_answer_key", False)),
            "has_solutions": bool(meta.get("has_solutions", False)),
            "coverage": meta.get("coverage"),
            "unassigned_blocks": meta.get("unassigned_blocks", []),
            "key_entries": meta.get("key_entries", []),
            "key_alignment": meta.get("key_alignment"),
        }
        payload["assets"] = build_assets_manifest_for_payload(payload, upload_dir, user_id, job_id=job_id)
        Path(cache_file_path).parent.mkdir(parents=True, exist_ok=True)
        Path(cache_file_path).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        Path(result_file_path).parent.mkdir(parents=True, exist_ok=True)
        Path(result_file_path).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE parse_jobs SET status='completed', pages_done=:tp, total_pages=:tp, "
                    "result_path=:rp, report_json=:rj, updated_at=:now WHERE id=:jid"
                ),
                {
                    "tp": payload["total_pages"],
                    "rp": result_file_path,
                    "rj": json.dumps(payload["validation_report"]),
                    "now": utcnow(),
                    "jid": job_id,
                },
            )
        return {"status": "completed"}
    except Exception as exc:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE parse_jobs SET status='failed', error=:err, updated_at=:now WHERE id=:jid"),
                {"err": str(exc), "now": utcnow(), "jid": job_id},
            )
        return {"status": "failed", "error": str(exc)}
    finally:
        engine.dispose()


def _copy_cached_assets_for_job(
    cached: dict[str, Any], upload_dir: str | Path, user_id: int, new_job_id: str
) -> dict[str, Any]:
    """Copy cached page/diagram images into uploads/<user_id>/<new_job_id>/ so jobs & users never share paths."""
    base = Path(upload_dir)
    dest_dir = base / str(user_id) / new_job_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied = json.loads(json.dumps(cached))
    copied["job_id"] = new_job_id
    copied["user_id"] = user_id
    copied["cache_hit"] = True

    def _copy_rel(rel: str | None) -> str | None:
        if not rel:
            return None
        src = base / rel
        if not src.exists():
            return None
        dst = dest_dir / src.name
        if src.resolve() != dst.resolve():
            shutil.copy2(src, dst)
        return f"{user_id}/{new_job_id}/{src.name}"

    copied["page_images"] = [p for p in (_copy_rel(x) for x in cached.get("page_images") or []) if p]
    copied["page_thumbs"] = [p for p in (_copy_rel(x) for x in cached.get("page_thumbs") or []) if p]
    for q in copied.get("questions") or []:
        q["image_path"] = _copy_rel(q.get("image_path"))
        q["page_image_path"] = _copy_rel(q.get("page_image_path"))
        q["page_thumb_path"] = _copy_rel(q.get("page_thumb_path"))
    copied["assets"] = build_assets_manifest_for_payload(copied, upload_dir, user_id, job_id=new_job_id)
    return copied


def submit_pdf_parse_job(
    db_uri: str,
    job_id: str,
    user_id: int,
    pdf_path: str | Path,
    filename: str,
    upload_dir: str | Path,
    cache_dir: str | Path,
    ocr_lang: str = "eng",
    sha256: str | None = None,
    skip_cache: bool = False,
    parse_executor: str = "process",
    max_pdf_pages: int = MAX_PDF_PAGES,
) -> dict[str, Any]:
    """Check versioned SHA-256+user_id cache; otherwise run via process | thread | inline."""
    executor_mode = (parse_executor or "process").strip().lower()
    if executor_mode not in {"process", "thread", "inline"}:
        executor_mode = "process"

    if executor_mode == "inline":
        from services.importers.pdf_importer import validate_pdf_file

        validate_pdf_file(pdf_path, max_pages=max_pdf_pages)

    file_hash = sha256 or compute_sha256(pdf_path)
    cache_key = f"{user_id}_{PARSER_VERSION}_{file_hash}"
    cache_file = Path(cache_dir) / f"{cache_key}.json"
    result_file = Path(cache_dir) / f"job_{job_id}.json"

    if not skip_cache and cache_file.exists():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if cached.get("parser_version") == PARSER_VERSION and cached.get("user_id") == user_id:
                copied = _copy_cached_assets_for_job(cached, upload_dir, user_id, job_id)
                result_file.parent.mkdir(parents=True, exist_ok=True)
                result_file.write_text(json.dumps(copied, ensure_ascii=False), encoding="utf-8")
                job = ParseJob(
                    id=job_id,
                    user_id=user_id,
                    filename=filename,
                    sha256=file_hash,
                    status="completed",
                    pages_done=copied.get("total_pages", 1),
                    total_pages=copied.get("total_pages", 1),
                    cache_hit=True,
                    result_path=str(result_file),
                    report_json=json.dumps(copied.get("validation_report") or {}),
                )
                db.session.add(job)
                db.session.commit()
                return {
                    "job_id": job_id,
                    "status": "completed",
                    "cache_hit": True,
                    "result": copied,
                }
        except Exception:
            pass

    job = ParseJob(
        id=job_id,
        user_id=user_id,
        filename=filename,
        sha256=file_hash,
        status="queued",
        pages_done=0,
        total_pages=0,
        cache_hit=False,
    )
    db.session.add(job)
    db.session.commit()

    worker_args = (
        db_uri,
        job_id,
        user_id,
        str(pdf_path),
        filename,
        str(upload_dir),
        str(cache_file),
        str(result_file),
        ocr_lang,
        file_hash,
        max_pdf_pages,
    )

    if executor_mode == "inline":
        outcome = _run_parse_in_process(*worker_args)
        db.session.expire_all()
        if outcome.get("status") == "completed":
            cur = get_job_for_user(job_id, user_id)
            return {
                "job_id": job_id,
                "status": "completed",
                "cache_hit": False,
                "result": cur.get("result") if cur else None,
            }
        return {
            "job_id": job_id,
            "status": "failed",
            "cache_hit": False,
            "error": outcome.get("error") or "PDF parse failed.",
            "result": None,
        }

    if executor_mode == "thread":
        t = threading.Thread(
            target=_run_parse_in_process,
            args=worker_args,
            daemon=True,
            name=f"ef-parse-{job_id}",
        )
        t.start()
        return {"job_id": job_id, "status": "queued", "cache_hit": False, "result": None}

    fut = _get_process_pool().submit(_run_parse_in_process, *worker_args)

    def _timeout_watcher() -> None:
        try:
            fut.result(timeout=JOB_TIMEOUT_SEC)
        except FuturesTimeoutError:
            fut.cancel()
            try:
                eng = create_engine(db_uri)
                with eng.begin() as conn:
                    conn.execute(
                        text("UPDATE parse_jobs SET status='failed', error='PDF parsing timed out after 120 seconds.', updated_at=:now WHERE id=:jid AND status!='completed'"),
                        {"now": utcnow(), "jid": job_id},
                    )
                eng.dispose()
            except Exception:
                pass
        except Exception:
            pass

    threading.Thread(target=_timeout_watcher, daemon=True).start()
    return {"job_id": job_id, "status": "queued", "cache_hit": False, "result": None}


def get_job_for_user(job_id: str, user_id: int) -> dict[str, Any] | None:
    job = ParseJob.query.filter_by(id=job_id, user_id=user_id).first()
    if not job:
        return None
    result_data = None
    if job.status == "completed" and job.result_path and Path(job.result_path).exists():
        try:
            result_data = json.loads(Path(job.result_path).read_text(encoding="utf-8"))
        except Exception:
            result_data = None
    return {
        "job_id": job.id,
        "status": job.status,
        "pages_done": job.pages_done,
        "total_pages": job.total_pages,
        "cache_hit": job.cache_hit,
        "error": job.error,
        "result": result_data,
    }


def run_ttl_and_trash_cleanup(upload_root: str | Path, cache_dir: str | Path) -> dict[str, int]:
    """Cleanup finished ParseJobs (>24h), unpublished draft folders (>24h), and soft-deleted exams (>30d)."""
    now = utcnow()
    cutoff_24h = now - timedelta(hours=24)
    cutoff_30d = now - timedelta(days=30)

    removed_jobs = 0
    for j in ParseJob.query.filter(ParseJob.status.in_(["completed", "failed"]), ParseJob.updated_at < cutoff_24h).all():
        if j.result_path:
            Path(j.result_path).unlink(missing_ok=True)
        db.session.delete(j)
        removed_jobs += 1

    # Remove unacknowledged staging Asset rows & files older than 24h
    affected_users: set[int] = set()
    removed_unacked = 0
    for asset in Asset.query.filter(
        Asset.exam_id.is_(None),
        Asset.storage == "server",
        Asset.created_at < cutoff_24h,
    ).all():
        affected_users.add(asset.user_id)
        if asset.rel_path:
            fp = Path(upload_root) / asset.rel_path
            fp.unlink(missing_ok=True)
        db.session.delete(asset)
        removed_unacked += 1

    # Purge soft-deleted exams older than 30 days
    purged_exams = 0
    for ex in Exam.query.filter(Exam.deleted_at.isnot(None), Exam.deleted_at < cutoff_30d).all():
        affected_users.add(ex.user_id)
        Asset.query.filter_by(exam_id=ex.id).delete(synchronize_session=False)
        for q in ex.questions:
            for rel in (q.image_path, q.page_image_path):
                if rel:
                    p = Path(upload_root) / rel
                    if p.exists():
                        shutil.rmtree(p.parent, ignore_errors=True)
        db.session.delete(ex)
        purged_exams += 1

    # Remove unpublished draft upload folders older than 24h
    referenced_dirs: set[Path] = set()
    for q in Question.query.all():
        for rel in (q.image_path, q.page_image_path):
            if rel:
                referenced_dirs.add((Path(upload_root) / rel).parent.resolve())

    removed_drafts = 0
    uroot = Path(upload_root)
    if uroot.exists():
        for user_dir in uroot.iterdir():
            if not user_dir.is_dir():
                continue
            for job_dir in user_dir.iterdir():
                if not job_dir.is_dir():
                    continue
                if job_dir.resolve() in referenced_dirs:
                    continue
                mtime = utcnow().fromtimestamp(job_dir.stat().st_mtime)
                if mtime < cutoff_24h:
                    shutil.rmtree(job_dir, ignore_errors=True)
                    removed_drafts += 1
                    if user_dir.name.isdigit():
                        affected_users.add(int(user_dir.name))

    db.session.commit()
    for uid in affected_users:
        recompute_user_storage(uid, upload_root)

    from services.sessions import cleanup_sessions_and_login_events

    sess_stats = cleanup_sessions_and_login_events(now=now)

    return {
        "removed_jobs": removed_jobs,
        "purged_exams": purged_exams,
        "removed_drafts": removed_drafts,
        "removed_unacked": removed_unacked,
        **sess_stats,
    }
