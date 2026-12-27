"""ExamForge Flask Application — Hardened Multi-User, High-Perf & Production Ready."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from datetime import datetime, timedelta
from functools import wraps
from logging.handlers import RotatingFileHandler
from pathlib import Path

import click
from dotenv import load_dotenv
from flask import Flask, current_app, g, jsonify, render_template, request, send_from_directory, session
from flask_compress import Compress
from flask_cors import CORS
from flask_login import LoginManager, current_user, login_required
from flask_migrate import Migrate
from pydantic import ValidationError
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from models import (
    Attempt,
    AuthRateLimit,
    ErrorEntry,
    Question,
    Setting,
    User,
    db,
    utcnow,
)
from services.analytics import (
    compute_next_review_at,
    get_zone,
    to_local_date,
)
from services.error_entries import purge_unsolved_error_entries
from services.backup import ensure_daily_backup, start_backup_scheduler
from services.hosting import (
    get_admin_timezone_name,
    get_hosting_status,
    validate_hosting_payload,
)
from services.importers.core import (
    MAX_PDF_PAGES,
    backfill_missing_question_groups,
    repair_stored_question_metadata,
    validate_user_upload_path,
)
from services.job_manager import (
    run_ttl_and_trash_cleanup,
)

load_dotenv()

APP_VERSION = "3.1.10"
DURATION_MAP = {"1h": 60, "2h": 120, "3h": 180}
DEV_SECRET_PLACEHOLDER = "dev-examforge-secret-change-in-prod"
GRACE_PERIOD_SEC = 10


def _db_rate_limit_check(bucket_key: str, max_per_min: int = 5) -> tuple[bool, str | None]:
    now = utcnow()
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if not row:
        row = AuthRateLimit(bucket_key=bucket_key, attempts_json="[]", failures=0)
        db.session.add(row)
        db.session.commit()

    if row.locked_until and row.locked_until > now:
        mins = max(1, int((row.locked_until - now).total_seconds() // 60) + 1)
        return False, f"Too many failed attempts. Please wait {mins} minute(s) and try again."

    try:
        stamps = [datetime.fromisoformat(s) for s in json.loads(row.attempts_json or "[]")]
    except Exception:
        stamps = []
    cutoff = now - timedelta(minutes=1)
    recent = [t for t in stamps if t > cutoff]
    if len(recent) >= max_per_min:
        return False, "Too many attempts. Please wait 1 minute and try again."

    recent.append(now)
    row.attempts_json = json.dumps([t.isoformat() for t in recent])
    db.session.commit()
    return True, None


def _db_rate_limit_record_failure(bucket_key: str) -> None:
    now = utcnow()
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if not row:
        row = AuthRateLimit(bucket_key=bucket_key, attempts_json="[]", failures=1)
        db.session.add(row)
    else:
        row.failures = (row.failures or 0) + 1
        if row.failures >= 10:
            row.locked_until = now + timedelta(minutes=10)
    db.session.commit()


def _db_rate_limit_reset(bucket_key: str) -> None:
    row = AuthRateLimit.query.filter_by(bucket_key=bucket_key).first()
    if row:
        row.failures = 0
        row.locked_until = None
        db.session.commit()


def _is_answer_correct(question: Question, chosen: str | None) -> bool | None:
    from routes.helpers import _is_answer_correct as _helper_is_answer_correct

    return _helper_is_answer_correct(question, chosen)


def score_attempt_responses(attempt: Attempt) -> tuple[float, bool]:
    """Delegate attempt scoring to shared helpers."""
    from routes.helpers import score_attempt_responses as _helper_score_attempt_responses

    return _helper_score_attempt_responses(attempt)


def sync_error_entries_for_attempt(attempt: Attempt, is_rescore: bool = False) -> None:
    """Upsert ErrorEntry (one row per user+question) or update retry mastery."""
    if attempt.is_retry and is_rescore:
        return

    for resp in attempt.responses:
        q = resp.question
        if not q or not q.correct_option:
            continue

        if attempt.is_retry:
            entry = ErrorEntry.query.filter_by(user_id=attempt.user_id, question_id=q.id).first()
            if entry:
                entry.times_retried += 1
                entry.last_attempt_id = attempt.id
                if resp.is_correct is True:
                    if entry.status == "Unresolved":
                        entry.status = "Revised"
                    elif entry.status == "Revised" and entry.times_retried >= 2:
                        entry.status = "Mastered"
                    entry.next_review_at = compute_next_review_at(entry.times_retried)
                else:
                    entry.status = "Unresolved"
                    entry.next_review_at = compute_next_review_at(0)
            continue

        existing = ErrorEntry.query.filter_by(user_id=attempt.user_id, question_id=q.id).first()
        if resp.is_correct is True:
            # On answer-key re-score, remove entry if it was created from this attempt and is now correct
            if is_rescore and existing and existing.attempt_id == attempt.id:
                db.session.delete(existing)
            continue

        if resp.is_correct is False or resp.chosen_option is None:
            q_exam = q.exam or attempt.exam
            if existing:
                if not is_rescore and existing.last_attempt_id != attempt.id:
                    existing.miss_count = (existing.miss_count or 1) + 1
                    existing.last_attempt_id = attempt.id
                    existing.status = "Unresolved"
                    existing.next_review_at = compute_next_review_at(0)
            else:
                db.session.add(
                    ErrorEntry(
                        user_id=attempt.user_id,
                        question_id=q.id,
                        attempt_id=attempt.id,
                        last_attempt_id=attempt.id,
                        miss_count=1,
                        first_missed_at=utcnow(),
                        exam_type=q_exam.type,
                        status="Unresolved",
                        next_review_at=compute_next_review_at(0),
                        times_retried=0,
                    )
                )


def _finalize_attempt_obj(attempt: Attempt, submitted_at: datetime | None = None) -> None:
    attempt.status = "submitted"
    attempt.submitted_at = submitted_at or utcnow()
    attempt.remaining_sec = 0
    u_row = db.session.get(User, attempt.user_id) if attempt.user_id else None
    attempt.local_date = to_local_date(attempt.submitted_at, get_zone(u_row.timezone if u_row else None))
    score_attempt_responses(attempt)
    sync_error_entries_for_attempt(attempt, is_rescore=False)


def finalize_expired_attempts(user_id: int | None = None) -> int:
    now = utcnow()
    query = Attempt.query.filter(
        Attempt.status == "in_progress",
        Attempt.ends_at.isnot(None),
        Attempt.ends_at <= now,
    )
    if user_id is not None:
        query = query.filter(Attempt.user_id == user_id)
    expired = query.all()
    for att in expired:
        _finalize_attempt_obj(att, submitted_at=att.ends_at or now)
    if expired:
        db.session.commit()
    return len(expired)


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            return jsonify({"error": "Only the administrator can perform this action."}), 403
        return fn(*args, **kwargs)
    return wrapper


def _get_or_init_invite_code(app: Flask) -> str:
    row = Setting.query.filter_by(user_id=None, key="invite_code").first()
    if row and row.value:
        return row.value
    env_code = (app.config.get("INVITE_CODE") or "").strip()
    if env_code:
        Setting.set_many(None, {"invite_code": env_code})
        return env_code
    generated = f"EF-{secrets.token_urlsafe(6).upper()}"
    Setting.set_many(None, {"invite_code": generated})
    app.logger.warning("INVITE_CODE not set; generated initial invite code: %s", generated)
    return generated


def _get_csrf_token() -> str:
    tok = session.get("csrf_token")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["csrf_token"] = tok
    return tok


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    instance_dir = Path(os.getenv("PERSISTENT_DIR") or app.instance_path)
    instance_dir.mkdir(parents=True, exist_ok=True)
    upload_dir = Path(os.getenv("UPLOAD_DIR") or (instance_dir / "uploads"))
    cache_dir = instance_dir / "cache"
    backup_dir = instance_dir / "backups"
    log_dir = instance_dir / "logs"
    for d in (upload_dir, cache_dir, backup_dir, log_dir):
        d.mkdir(parents=True, exist_ok=True)

    db_url = os.getenv("DATABASE_URL", "").strip()
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    db_path = instance_dir / "examforge.db"
    if not db_url:
        db_url = f"sqlite:///{db_path}"

    is_testing = bool((test_config or {}).get("TESTING"))
    secret_key = (test_config or {}).get("SECRET_KEY") or os.getenv("SECRET_KEY", "").strip()
    if not is_testing and (not secret_key or secret_key == DEV_SECRET_PLACEHOLDER):
        raise RuntimeError("SECRET_KEY environment variable must be set to a strong non-default value.")
    if is_testing and not secret_key:
        secret_key = "test-only-secret-key"

    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "25"))
    storage_quota_mb = int(os.getenv("STORAGE_QUOTA_MB", "200"))
    max_total_storage_mb = int(os.getenv("MAX_TOTAL_STORAGE_MB", "450"))
    backup_retention_days = max(1, int(os.getenv("BACKUP_RETENTION_DAYS", "7")))
    parse_executor = os.getenv("PARSE_EXECUTOR", "process").strip().lower()
    if parse_executor not in {"process", "thread", "inline"}:
        parse_executor = "process"
    max_pdf_pages = max(1, int(os.getenv("MAX_PDF_PAGES", str(MAX_PDF_PAGES))))
    secure_cookies = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

    app.config.from_mapping(
        APP_VERSION=APP_VERSION,
        SECRET_KEY=secret_key,
        INVITE_CODE=os.getenv("INVITE_CODE", "").strip(),
        ADMIN_USERNAME=os.getenv("ADMIN_USERNAME", "admin").strip().lower(),
        SQLALCHEMY_DATABASE_URI=db_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=(max_upload_mb + 1) * 1024 * 1024,
        STORAGE_QUOTA_BYTES=storage_quota_mb * 1024 * 1024,
        MAX_TOTAL_STORAGE_MB=max_total_storage_mb,
        MAX_TOTAL_STORAGE_BYTES=max_total_storage_mb * 1024 * 1024,
        BACKUP_RETENTION_DAYS=backup_retention_days,
        PARSE_EXECUTOR=parse_executor,
        MAX_PDF_PAGES=max_pdf_pages,
        MARKDOWN_IMPORT=(os.getenv("MARKDOWN_IMPORT", "0").strip() == "1"),
        UPLOAD_FOLDER=str(upload_dir),
        CACHE_FOLDER=str(cache_dir),
        BACKUP_FOLDER=str(backup_dir),
        DB_FILE_PATH=str(db_path),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure_cookies,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_SECURE=secure_cookies,
        REMEMBER_COOKIE_DURATION=timedelta(days=30),
        COMPRESS_MIMETYPES=[
            "text/html",
            "text/css",
            "application/json",
            "application/javascript",
            "text/javascript",
            "image/svg+xml",
        ],
        COMPRESS_MIN_SIZE=256,
    )
    if test_config:
        app.config.update(test_config)

    if not app.config.get("TESTING"):
        handler = RotatingFileHandler(str(log_dir / "examforge.log"), maxBytes=2_000_000, backupCount=3)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        app.logger.addHandler(handler)
        app.logger.setLevel(logging.INFO)

    allowed_origins = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5050,http://localhost:5050").split(",")
    CORS(app, supports_credentials=True, resources={r"/api/*": {"origins": allowed_origins}})
    Compress(app)
    db.init_app(app)
    Migrate(app, db)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify({"error": "Please sign in to continue."}), 401

    with app.app_context():
        if app.config.get("TESTING"):
            db.create_all()
        else:
            from sqlalchemy import inspect as sa_inspect
            if sa_inspect(db.engine).has_table("settings"):
                _get_or_init_invite_code(app)
                try:
                    run_ttl_and_trash_cleanup(app.config["UPLOAD_FOLDER"], app.config["CACHE_FOLDER"])
                except Exception:
                    pass
            if db_url.startswith("sqlite") and db_path.exists():
                retention = int(app.config.get("BACKUP_RETENTION_DAYS", 7))
                app.config["LAST_BACKUP_INFO"] = ensure_daily_backup(db_path, backup_dir, retention_days=retention)
                start_backup_scheduler(db_path, backup_dir, retention_days=retention)

    @app.before_request
    def _perf_req_timer():
        g._req_start = time.perf_counter()

    @app.before_request
    def _csrf_protect():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.path.startswith("/api/"):
            expected = session.get("csrf_token")
            sent = request.headers.get("X-CSRF-Token") or ""
            if not expected or not hmac.compare_digest(str(expected), str(sent)):
                return jsonify({"error": "Invalid or missing CSRF token. Refresh the page and try again."}), 403

    @app.before_request
    def _enforce_user_session():
        if request.path.startswith("/static/") or request.path in {
            "/health",
            "/api/config",
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/logout",
        }:
            return None
        from services.sessions import validate_and_touch_request_session

        ok, err_msg = validate_and_touch_request_session()
        if not ok and request.path.startswith("/api/") and request.path not in {"/api/auth/me", "/api/bootstrap"}:
            return jsonify({"error": err_msg or "Session expired or revoked. Please sign in again."}), 401
        return None

    @app.after_request
    def _security_and_cache_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com https://fonts.gstatic.com; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; "
            "img-src 'self' data: blob:; "
            "connect-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com https://fonts.gstatic.com; "
            "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self';",
        )
        if request.path.startswith("/static/"):
            if "v" in request.args:
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                resp.headers["Cache-Control"] = "public, max-age=86400"
            if resp.mimetype in {
                "text/css",
                "text/javascript",
                "application/javascript",
                "application/json",
                "image/svg+xml",
                "text/plain",
            }:
                try:
                    clen = int(resp.headers.get("Content-Length") or 0)
                except (TypeError, ValueError):
                    clen = 0
                if clen < 5_000_000:
                    resp.direct_passthrough = False
                    resp.set_data(resp.get_data())
        if request.path.startswith("/api/") or request.path == "/health":
            start = getattr(g, "_req_start", None)
            if start is not None:
                dur_ms = (time.perf_counter() - start) * 1000.0
                metric = f"app;dur={dur_ms:.2f}"
                existing_st = resp.headers.get("Server-Timing")
                resp.headers["Server-Timing"] = f"{existing_st}, {metric}" if existing_st else metric
            if (
                request.method == "GET"
                and request.path.startswith("/api/")
                and resp.status_code == 200
                and resp.mimetype == "application/json"
            ):
                if "no-store" not in (resp.headers.get("Cache-Control") or ""):
                    resp.headers.setdefault("Cache-Control", "private, no-cache")
                if not resp.headers.get("ETag"):
                    payload = resp.get_data()
                    tag = hashlib.sha256(payload).hexdigest()[:20]
                    resp.set_etag(tag)
                inm = (request.headers.get("If-None-Match") or "").strip()
                if inm:
                    cur_tag = (resp.get_etag()[0] or "").strip('"')
                    candidates = [c.strip() for c in inm.split(",")]
                    matched = any(
                        c == "*"
                        or c.lstrip("W/").strip('"').removesuffix("-gzip").removesuffix(";gzip") == cur_tag
                        for c in candidates
                    )
                    if matched:
                        resp.status_code = 304
                        resp.set_data(b"")
                        resp.headers.pop("Content-Length", None)
        return resp

    @app.errorhandler(ValidationError)
    def handle_pydantic_error(err: ValidationError):
        errs = err.errors(include_input=False, include_url=False, include_context=False)
        friendly = []
        for e in errs:
            loc = ".".join(str(x) for x in e.get("loc", []))
            msg = e.get("msg", "Invalid value")
            if loc == "password" and "8" in msg:
                msg = "Password must be at least 8 characters."
            elif loc == "new_password" and "8" in msg:
                msg = "New password must be at least 8 characters."
            elif msg.startswith("Value error, "):
                msg = msg.replace("Value error, ", "", 1)
            friendly.append({"field": loc, "message": msg})
        first_msg = friendly[0]["message"] if friendly else "Please check your input and try again."
        return jsonify({"error": first_msg, "fields": friendly}), 400

    @app.errorhandler(413)
    def file_too_large(_err):
        return jsonify({"error": "This file is too large. Please upload a file under 25 MB."}), 413

    @app.errorhandler(404)
    def handle_not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "The requested item could not be found."}), 404
        return render_template("index.html", app_version=APP_VERSION)

    @app.errorhandler(500)
    def handle_server_error(err):
        app.logger.exception("Unhandled server error: %s", err)
        return jsonify({"error": "Something went wrong on our side. Please try again in a moment."}), 500

    @app.route("/")
    def index():
        return render_template("index.html", app_version=APP_VERSION)

    @app.route("/manifest.json")
    def pwa_manifest():
        return send_from_directory(os.path.join(app.root_path, "static"), "manifest.json")

    @app.route("/sw.js")
    def pwa_sw():
        sw_path = Path(app.root_path) / "static" / "sw.js"
        body = sw_path.read_text(encoding="utf-8").replace("__APP_VERSION__", APP_VERSION)
        resp = app.response_class(body, mimetype="application/javascript")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.route("/uploads/<path:filename>")
    @login_required
    def serve_upload(filename: str):
        parts = Path(filename).parts
        if not parts or parts[0] != str(current_user.id):
            return jsonify({"error": "Access denied."}), 403
        try:
            resolved = validate_user_upload_path(app.config["UPLOAD_FOLDER"], current_user.id, filename)
        except ValueError:
            return jsonify({"error": "Invalid file path."}), 400
        if not resolved or not resolved.exists():
            return jsonify({"error": "File not found."}), 404
        rel_from_root = resolved.relative_to(Path(app.config["UPLOAD_FOLDER"]).resolve())
        resp = send_from_directory(app.config["UPLOAD_FOLDER"], str(rel_from_root))
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    @app.get("/api/config")
    def public_config():
        from services.importers.pdf_importer import _ocr_available, get_installed_ocr_languages

        ocr_ok = _ocr_available()
        return jsonify({
            "ocr_available": ocr_ok,
            "ocr_languages": get_installed_ocr_languages() if ocr_ok else [],
            "version": APP_VERSION,
            "markdown_import_enabled": bool(app.config.get("MARKDOWN_IMPORT", False) or os.getenv("MARKDOWN_IMPORT", "0").strip() == "1"),
        })

    @app.get("/health")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        return jsonify({"status": "ok" if db_ok else "degraded", "version": APP_VERSION, "db": db_ok})

    # ------------------------------------------------------------------
    # Authentication, Change Password & Onboarding
    # ------------------------------------------------------------------
    from routes import ALL_BLUEPRINTS
    for _bp in ALL_BLUEPRINTS:
        app.register_blueprint(_bp)

    @app.cli.command("make-admin")
    @click.argument("username")
    def cli_make_admin(username: str):
        """Promote an existing user to admin."""
        uname = username.strip().lower()
        u = User.query.filter_by(username=uname).first()
        if not u:
            click.echo(f"Error: User '{username}' was not found.", err=True)
            raise SystemExit(1)
        if u.is_admin:
            click.echo(f"User '{u.username}' is already an admin.")
            return
        u.is_admin = True
        db.session.commit()
        click.echo(f"User '{u.username}' is now an admin.")

    @app.cli.command("remove-admin")
    @click.argument("username")
    def cli_remove_admin(username: str):
        """Remove admin privileges from a user (refuses to remove the last admin)."""
        uname = username.strip().lower()
        u = User.query.filter_by(username=uname).first()
        if not u:
            click.echo(f"Error: User '{username}' was not found.", err=True)
            raise SystemExit(1)
        if not u.is_admin:
            click.echo(f"User '{u.username}' is not currently an admin.")
            return
        if User.query.filter_by(is_admin=True).count() <= 1:
            click.echo("Error: Cannot remove the last remaining admin user.", err=True)
            raise SystemExit(1)
        u.is_admin = False
        db.session.commit()
        click.echo(f"Admin privileges removed from '{u.username}'.")

    @app.cli.command("hosting-status")
    def cli_hosting_status():
        """Print hosting expiry status, backup age, and disk usage."""
        st = get_hosting_status(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
            tz_name=get_admin_timezone_name(),
        )
        days_str = str(st["days_left"]) if st["days_left"] is not None else "N/A"
        age_str = f"{st['backup_age_days']} day(s)" if st["backup_age_days"] is not None else "never"
        d = st["disk"]
        click.echo(f"Provider: {st['provider']}")
        click.echo(f"Expiry date: {st['expiry_date'] or 'unset'}")
        click.echo(f"Days left: {days_str}")
        click.echo(f"State: {st['state']}")
        click.echo(f"Backup age: {age_str} ({st['backup_state']})")
        click.echo(f"Disk usage: {d['used_mb']} / {d['limit_mb']} MB ({d['pct']}%, {d['state']})")

    @app.cli.command("set-hosting")
    @click.option("--provider", default=None, help="Hosting provider: pythonanywhere or none.")
    @click.option("--extend-url", "extend_url", default=None, help="HTTPS URL on pythonanywhere.com.")
    @click.option("--expiry", "expiry_date", default=None, help="Hosting expiry date (YYYY-MM-DD).")
    @click.option("--extend-days", "extend_days", default=None, help="Days added per extension (1-365).")
    @click.option("--lead-days", "lead_days", default=None, help="Reminder lead days before expiry (1-365).")
    def cli_set_hosting(provider, extend_url, expiry_date, extend_days, lead_days):
        """Configure hosting reminder settings (same validation as the Admin API)."""
        payload = {}
        if provider is not None:
            payload["provider"] = provider
        if extend_url is not None:
            payload["extend_url"] = extend_url
        if expiry_date is not None:
            payload["expiry_date"] = expiry_date
        if extend_days is not None:
            payload["extend_days"] = extend_days
        if lead_days is not None:
            payload["lead_days"] = lead_days
        try:
            validated = validate_hosting_payload(payload, tz_name=get_admin_timezone_name())
        except ValueError as exc:
            click.echo(f"Error: {exc}", err=True)
            raise SystemExit(1)
        Setting.set_many(None, validated)
        st = get_hosting_status(
            upload_root=current_app.config["UPLOAD_FOLDER"],
            max_total_storage_mb=int(current_app.config.get("MAX_TOTAL_STORAGE_MB", 450)),
            tz_name=get_admin_timezone_name(),
        )
        click.echo(f"Hosting updated: provider={st['provider']}, expiry={st['expiry_date'] or 'unset'}, state={st['state']}")

    @app.cli.command("set-admin-pin")
    def cli_set_admin_pin():
        """Set or replace the Admin PIN interactively via hidden getpass prompt."""
        import getpass
        from services.admin_pin import (
            compute_ip_hash,
            hash_pin,
            record_admin_audit,
            reset_all_pin_attempts,
            revoke_unlock,
            set_stored_pin_hash,
            validate_pin_rules,
        )

        p1 = getpass.getpass("Enter new Admin PIN (4-12 chars; 6+ digits recommended): ")
        p2 = getpass.getpass("Confirm new Admin PIN: ")
        if p1 != p2:
            click.echo("Error: PINs did not match.", err=True)
            raise SystemExit(1)
        ok, err_msg = validate_pin_rules(p1)
        if not ok:
            click.echo(f"Error: {err_msg}", err=True)
            raise SystemExit(1)

        set_stored_pin_hash(hash_pin(p1))
        revoke_unlock(all_users=True)
        reset_all_pin_attempts()
        record_admin_audit(None, "set", compute_ip_hash("cli"), True)
        click.echo("Admin PIN updated. All active admin unlocks have been cleared.")

    @app.cli.command("clear-admin-pin")
    def cli_clear_admin_pin():
        """Emergency console reset: remove the Admin PIN and revoke active unlocks."""
        from services.admin_pin import (
            clear_stored_pin_hash,
            compute_ip_hash,
            record_admin_audit,
            reset_all_pin_attempts,
            revoke_unlock,
        )

        clear_stored_pin_hash()
        revoke_unlock(all_users=True)
        reset_all_pin_attempts()
        record_admin_audit(None, "clear", compute_ip_hash("cli"), True)
        click.echo("Admin PIN cleared and all active unlocks revoked.")

    @app.cli.command("repair-imported-metadata")
    def cli_repair_imported_metadata():
        """Losslessly extract stored inline {key=val}/PYQ metadata, backfill QuestionGroups & clean unsolved errors."""
        updated = 0
        for q_row in Question.query.order_by(Question.id).all():
            if repair_stored_question_metadata(q_row):
                updated += 1
        grp_stats = backfill_missing_question_groups(upload_folder=app.config.get("UPLOAD_FOLDER"))
        purged = purge_unsolved_error_entries()
        db.session.commit()
        click.echo(
            f"Repaired metadata/formatting on {updated} question(s). Removed {purged} unsolved error entry/entries. "
            f"(Groups created={grp_stats['groups_created']}, synced={grp_stats['passages_synced']}, "
            f"linked={grp_stats['questions_linked']}, pie_charts={grp_stats['pie_charts_added']}, "
            f"answers_recovered={grp_stats['answers_recovered']}, diagrams_attached={grp_stats.get('diagrams_attached', 0)}.)"
        )

    @app.cli.command("purge-unsolved-errors")
    def cli_purge_unsolved_errors():
        """Remove ErrorEntry rows belonging to skipped/unsolved or already-correct responses."""
        purged = purge_unsolved_error_entries()
        db.session.commit()
        click.echo(f"Removed {purged} unsolved/non-wrong error entry/entries.")

    return app


if __name__ == "__main__":
    debug_flag = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    host = "127.0.0.1" if debug_flag else os.getenv("HOST", "127.0.0.1")
    application = create_app()
    application.run(host=host, port=int(os.getenv("PORT", "5050")), debug=debug_flag)
