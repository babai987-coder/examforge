"""Asset management routes for IndexedDB device storage, SHA-256 verification ACK, server migration, and restore."""

from __future__ import annotations

import uuid
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from models import Asset, Exam, ParseJob, Question, compute_asset_key, db, utcnow
from schemas import AckAssetsSchema
from services.importers.pdf_importer import validate_user_upload_path
from services.job_manager import compute_sha256, recompute_user_storage
from flask_login import current_user, login_required

bp = Blueprint("assets", __name__)

_IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _mime_for_rel(rel: str) -> str:
    low = rel.lower()
    if low.endswith(".png"):
        return "image/png"
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    return "image/webp"


@bp.post("/api/import/<job_id>/assets/ack")
@login_required
def ack_import_assets(job_id: str):
    """Mark downloaded & SHA-256-verified job assets as stored on device and delete server copies."""
    job = ParseJob.query.filter_by(id=job_id, user_id=current_user.id).first()
    if not job:
        return jsonify({"error": "Import job not found."}), 404

    body = AckAssetsSchema.model_validate(request.get_json(silent=True) or {})
    wanted = set(body.asset_keys)
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    job_dir = (upload_root / str(current_user.id) / job_id).resolve()

    deleted_keys: list[str] = []
    if wanted and job_dir.exists():
        for fp in list(job_dir.iterdir()):
            if not fp.is_file() or fp.suffix.lower() not in _IMG_EXTS:
                continue
            rel = fp.relative_to(upload_root).as_posix()
            akey = compute_asset_key(current_user.id, rel)
            if akey not in wanted:
                continue
            sha = compute_sha256(fp)
            sz = fp.stat().st_size
            asset = Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first()
            if asset is None:
                asset = Asset(
                    user_id=current_user.id,
                    job_id=job_id,
                    kind="page" if fp.name.startswith("page_") else "diagram",
                    asset_key=akey,
                    sha256=sha,
                    mime_type=_mime_for_rel(rel),
                    byte_size=sz,
                    rel_path=rel,
                )
                db.session.add(asset)
            else:
                asset.sha256 = asset.sha256 or sha
                asset.byte_size = asset.byte_size or sz
            asset.storage = "device"
            asset.acked_at = utcnow()
            fp.unlink(missing_ok=True)
            deleted_keys.append(akey)

        # Clean up source PDF & empty job dir if no server-stored images remain
        remaining_imgs = [p for p in job_dir.iterdir() if p.is_file() and p.suffix.lower() in _IMG_EXTS]
        if not remaining_imgs:
            for pdf_fp in job_dir.glob("*.pdf"):
                pdf_fp.unlink(missing_ok=True)
            try:
                if not any(job_dir.iterdir()):
                    job_dir.rmdir()
            except OSError:
                pass

    # Also update any Asset row matching wanted keys even if file was already unlinked
    for akey in wanted:
        if akey not in deleted_keys:
            asset = Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first()
            if asset and (asset.job_id == job_id or (asset.rel_path and asset.rel_path.startswith(f"{current_user.id}/{job_id}/"))):
                asset.storage = "device"
                asset.acked_at = utcnow()
                deleted_keys.append(akey)

    db.session.commit()
    used = recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"acked": deleted_keys, "storage_bytes": used})


@bp.get("/api/assets/server-list")
@login_required
def list_server_assets():
    """List user's published image assets currently stored on the server for device migration."""
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    exams = {
        e.id: e
        for e in Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).all()
    }
    if exams:
        questions = Question.query.filter(
            Question.exam_id.in_(list(exams.keys())),
            Question.deleted_at.is_(None),
        ).all()
        for q in questions:
            for kind, rel in (("diagram", q.image_path), ("page", q.page_image_path)):
                if not rel:
                    continue
                norm_rel = rel.replace("\\", "/")
                akey = compute_asset_key(current_user.id, norm_rel)
                existing = Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first()
                try:
                    fp = validate_user_upload_path(upload_root, current_user.id, norm_rel)
                except ValueError:
                    fp = None
                if existing is None and fp and fp.is_file():
                    db.session.add(
                        Asset(
                            user_id=current_user.id,
                            exam_id=q.exam_id,
                            question_id=q.id,
                            job_id=norm_rel.split("/")[1] if "/" in norm_rel and len(norm_rel.split("/")) >= 2 else None,
                            kind=kind,
                            asset_key=akey,
                            sha256=compute_sha256(fp),
                            mime_type=_mime_for_rel(norm_rel),
                            byte_size=fp.stat().st_size,
                            rel_path=norm_rel,
                            storage="server",
                        )
                    )
        db.session.commit()

    assets = Asset.query.filter_by(user_id=current_user.id, storage="server").all()
    out = []
    for a in assets:
        if not a.rel_path:
            continue
        try:
            fp = validate_user_upload_path(upload_root, current_user.id, a.rel_path)
        except ValueError:
            fp = None
        if not fp or not fp.is_file():
            continue
        if not a.sha256 or not a.byte_size:
            a.sha256 = compute_sha256(fp)
            a.byte_size = fp.stat().st_size
            db.session.commit()
        d = a.to_dict()
        d["exam_title"] = exams[a.exam_id].title if a.exam_id in exams else ""
        out.append(d)
    return jsonify({"assets": out})


@bp.post("/api/assets/ack-move")
@login_required
def ack_server_move_to_device():
    """Verify and delete server files after the browser stores them in IndexedDB."""
    body = AckAssetsSchema.model_validate(request.get_json(silent=True) or {})
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    moved: list[str] = []

    for akey in body.asset_keys:
        asset = Asset.query.filter_by(user_id=current_user.id, asset_key=akey).first()
        if not asset:
            continue
        if asset.rel_path:
            try:
                fp = validate_user_upload_path(upload_root, current_user.id, asset.rel_path)
            except ValueError:
                fp = None
            if fp and fp.is_file():
                fp.unlink(missing_ok=True)
                try:
                    if fp.parent != upload_root:
                        rem_imgs = [p for p in fp.parent.iterdir() if p.is_file() and p.suffix.lower() in _IMG_EXTS]
                        if not rem_imgs:
                            for pdf_fp in fp.parent.glob("*.pdf"):
                                pdf_fp.unlink(missing_ok=True)
                        if not any(fp.parent.iterdir()):
                            fp.parent.rmdir()
                except OSError:
                    pass
        asset.storage = "device"
        asset.acked_at = utcnow()
        moved.append(akey)

    db.session.commit()
    used = recompute_user_storage(current_user.id, current_app.config["UPLOAD_FOLDER"])
    return jsonify({"moved": moved, "storage_bytes": used})


@bp.post("/api/assets/upload")
@login_required
def upload_generic_asset():
    """Upload an image asset (for handwritten answers or rich figures) within storage quota."""
    if "file" not in request.files:
        return jsonify({"error": "No image file provided."}), 400
    file = request.files["file"]
    raw = file.read()
    if not raw or len(raw) > 5 * 1024 * 1024:
        return jsonify({"error": "Image file must be non-empty and at most 5 MB."}), 400

    fname = (file.filename or "upload.png").lower()
    if not any(fname.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp")):
        return jsonify({"error": "Only PNG, JPEG, and WebP images are supported."}), 400

    ext = ".png" if fname.endswith(".png") else (".webp" if fname.endswith(".webp") else ".jpg")
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    used_bytes = recompute_user_storage(current_user.id, str(upload_root))
    if used_bytes + len(raw) > int(current_app.config["STORAGE_QUOTA_BYTES"]):
        return jsonify({"error": "Storage quota exceeded. Please free space before uploading."}), 413

    sub_folder = f"user_figs/{uuid.uuid4().hex[:12]}{ext}"
    rel = f"{current_user.id}/{sub_folder}"
    dest = (upload_root / rel).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)

    akey = compute_asset_key(current_user.id, rel)
    sha = compute_sha256(dest)
    mime = _mime_for_rel(rel)
    asset = Asset(
        user_id=current_user.id,
        kind="handwritten" if request.form.get("kind") == "handwritten" else "diagram",
        asset_key=akey,
        sha256=sha,
        mime_type=mime,
        byte_size=len(raw),
        rel_path=rel,
        storage="server",
    )
    db.session.add(asset)
    db.session.commit()
    used_after = recompute_user_storage(current_user.id, str(upload_root))
    return jsonify({
        "asset": asset.to_dict(),
        "asset_key": asset.asset_key,
        "url": f"/api/assets/{asset.asset_key}/file",
        "storage_bytes": used_after,
    }), 201


@bp.get("/api/assets/<asset_key>/file")
@login_required
def serve_user_asset_file(asset_key: str):
    """Serve an uploaded/server-stored image asset owned by current_user cleanly."""
    asset = Asset.query.filter_by(user_id=current_user.id, asset_key=asset_key).first()
    if not asset or not asset.rel_path:
        return jsonify({"error": "Asset not found."}), 404
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    try:
        fp = validate_user_upload_path(upload_root, current_user.id, asset.rel_path)
    except ValueError:
        return jsonify({"error": "Forbidden asset path."}), 403
    if not fp or not fp.is_file():
        return jsonify({"error": "Asset file missing from server storage."}), 404
    return send_file(fp, mimetype=asset.mime_type or _mime_for_rel(asset.rel_path))

