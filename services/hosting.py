"""Hosting reminder, RFC 5545 calendar export, server disk accounting, and O(1)-RAM streaming ZIP full backup."""

from __future__ import annotations

import collections
import io
import json
import time
import uuid
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlparse

from flask_login import current_user

from models import Setting, User, utcnow
from services.analytics import get_zone, to_local_date
from services.backup import create_safe_snapshot

HOSTING_PROVIDERS = {"pythonanywhere", "none"}
DEFAULT_EXTEND_DAYS = 30
DEFAULT_LEAD_DAYS = 5
BACKUP_DUE_DAYS = 7

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"}
STREAM_CHUNK_BYTES = 65536


def compute_total_upload_bytes(upload_root: str | Path) -> int:
    """Sum sizes of all regular files across all user directories under upload_root."""
    root = Path(upload_root)
    if not root.exists():
        return 0
    total = 0
    for fp in root.rglob("*"):
        if fp.is_file() and not fp.is_symlink():
            try:
                total += fp.stat().st_size
            except OSError:
                pass
    return total


def compute_server_disk_stats(upload_root: str | Path, limit_mb: int) -> dict[str, Any]:
    """Compute server-wide upload storage metrics and state (ok | warn | full)."""
    used_bytes = compute_total_upload_bytes(upload_root)
    safe_limit_mb = max(1, int(limit_mb))
    limit_bytes = safe_limit_mb * 1024 * 1024
    used_mb = round(used_bytes / (1024 * 1024), 2)
    pct = round((used_bytes / limit_bytes) * 100.0, 1) if limit_bytes > 0 else 0.0
    if pct >= 95.0:
        state = "full"
    elif pct >= 80.0:
        state = "warn"
    else:
        state = "ok"
    return {
        "used_mb": used_mb,
        "limit_mb": safe_limit_mb,
        "pct": pct,
        "state": state,
    }


def get_admin_timezone_name() -> str:
    """Resolve the active admin's timezone (or first admin user in DB for CLI calls)."""
    try:
        if current_user and current_user.is_authenticated and getattr(current_user, "is_admin", False):
            return current_user.timezone or "UTC"
    except RuntimeError:
        pass
    admin = User.query.filter_by(is_admin=True).order_by(User.id.asc()).first()
    return (admin.timezone if admin and admin.timezone else "UTC")


def validate_extend_url(raw_url: str | None) -> str:
    """Ensure extend_url is empty or an https:// URL hosted on pythonanywhere.com or *.pythonanywhere.com."""
    if raw_url is None:
        return ""
    val = str(raw_url).strip()
    if not val:
        return ""
    if any(ch.isspace() or ord(ch) < 32 for ch in val):
        raise ValueError("Extend URL must not contain whitespace or control characters.")
    parsed = urlparse(val)
    if parsed.scheme.lower() != "https":
        raise ValueError("Extend URL must use https://.")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("Extend URL must not include userinfo credentials.")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or (host != "pythonanywhere.com" and not host.endswith(".pythonanywhere.com")):
        raise ValueError("Extend URL host must be pythonanywhere.com or end with .pythonanywhere.com.")
    return val


def validate_expiry_date(raw_date: str | None, today_local: date) -> str:
    """Validate YYYY-MM-DD expiry date within [today - 1 year, today + 400 days]."""
    if raw_date is None:
        return ""
    val = str(raw_date).strip()
    if not val:
        return ""
    try:
        parsed = date.fromisoformat(val)
    except ValueError as exc:
        raise ValueError("Expiry date must be a valid YYYY-MM-DD calendar date.") from exc
    if len(val) != 10:
        raise ValueError("Expiry date must use YYYY-MM-DD format.")
    min_date = today_local - timedelta(days=365)
    max_date = today_local + timedelta(days=400)
    if parsed < min_date:
        raise ValueError("Expiry date cannot be older than 1 year.")
    if parsed > max_date:
        raise ValueError("Expiry date cannot be more than 400 days in the future.")
    return parsed.isoformat()


def validate_days_int(value: Any, label: str) -> int:
    """Validate integer day count in range 1..365."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be an integer between 1 and 365.")
    try:
        iv = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be an integer between 1 and 365.") from exc
    if not (1 <= iv <= 365):
        raise ValueError(f"{label} must be between 1 and 365 days.")
    return iv


def validate_hosting_payload(
    payload: dict[str, Any],
    tz_name: str,
    existing: dict[str, str] | None = None,
    now_utc: datetime | None = None,
) -> dict[str, str]:
    """Validate hosting settings update (shared identically by PUT API and Flask CLI)."""
    cur = existing if existing is not None else Setting.get_all_dict(None)
    tz = get_zone(tz_name)
    base_now = now_utc or datetime.now(timezone.utc)
    if base_now.tzinfo is None:
        base_now = base_now.replace(tzinfo=timezone.utc)
    today_local = base_now.astimezone(tz).date()

    raw_provider = payload.get("provider", cur.get("hosting_provider", "none"))
    provider = str(raw_provider or "none").strip().lower()
    if provider not in HOSTING_PROVIDERS:
        raise ValueError("Provider must be 'pythonanywhere' or 'none'.")

    if "expiry_date" in payload:
        expiry_date = validate_expiry_date(payload.get("expiry_date"), today_local)
    else:
        expiry_date = cur.get("hosting_expiry_date", "")

    if "extend_url" in payload:
        extend_url = validate_extend_url(payload.get("extend_url"))
    else:
        extend_url = cur.get("hosting_extend_url", "")

    raw_ext_days = payload.get("extend_days") if payload.get("extend_days") is not None else cur.get("hosting_extend_days", DEFAULT_EXTEND_DAYS)
    extend_days = validate_days_int(raw_ext_days, "Extend days")

    raw_lead_days = payload.get("lead_days") if payload.get("lead_days") is not None else cur.get("hosting_lead_days", DEFAULT_LEAD_DAYS)
    lead_days = validate_days_int(raw_lead_days, "Lead days")

    return {
        "hosting_provider": provider,
        "hosting_expiry_date": expiry_date,
        "hosting_extend_url": extend_url,
        "hosting_extend_days": str(extend_days),
        "hosting_lead_days": str(lead_days),
    }


def _safe_int(val: Any, default: int) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def get_hosting_status(
    upload_root: str | Path,
    max_total_storage_mb: int,
    tz_name: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Build complete hosting, backup, and server disk status payload."""
    cfg = Setting.get_all_dict(None)
    resolved_tz_name = str(get_zone(tz_name or get_admin_timezone_name()))
    tz = get_zone(resolved_tz_name)

    base_now = now_utc or datetime.now(timezone.utc)
    if base_now.tzinfo is None:
        base_now = base_now.replace(tzinfo=timezone.utc)
    today_local = base_now.astimezone(tz).date()

    provider = cfg.get("hosting_provider", "none")
    if provider not in HOSTING_PROVIDERS:
        provider = "none"
    expiry_str = (cfg.get("hosting_expiry_date") or "").strip()
    extend_url = (cfg.get("hosting_extend_url") or "").strip()
    extend_days = _safe_int(cfg.get("hosting_extend_days"), DEFAULT_EXTEND_DAYS)
    lead_days = _safe_int(cfg.get("hosting_lead_days"), DEFAULT_LEAD_DAYS)

    days_left: int | None = None
    state = "unset"
    if expiry_str:
        try:
            expiry_d = date.fromisoformat(expiry_str)
            days_left = (expiry_d - today_local).days
            if days_left < 0:
                state = "overdue"
            elif days_left <= 2:
                state = "urgent"
            elif days_left <= lead_days:
                state = "soon"
            else:
                state = "ok"
        except ValueError:
            expiry_str = ""
            days_left = None
            state = "unset"

    last_backup_at = (cfg.get("last_backup_at") or "").strip() or None
    last_backup_bytes = _safe_int(cfg.get("last_backup_bytes"), 0) if cfg.get("last_backup_bytes") else None
    backup_age_days: int | None = None
    backup_state = "never"
    if last_backup_at:
        try:
            parsed_bk = datetime.fromisoformat(last_backup_at.replace("Z", "+00:00"))
            if parsed_bk.tzinfo is not None:
                parsed_bk = parsed_bk.astimezone(timezone.utc).replace(tzinfo=None)
            last_local_date = to_local_date(parsed_bk, tz)
            backup_age_days = max(0, (today_local - last_local_date).days)
            backup_state = "due" if backup_age_days > BACKUP_DUE_DAYS else "ok"
        except ValueError:
            last_backup_at = None
            backup_age_days = None
            backup_state = "never"

    return {
        "provider": provider,
        "expiry_date": expiry_str or None,
        "days_left": days_left,
        "state": state,
        "extend_url": extend_url,
        "extend_days": extend_days,
        "lead_days": lead_days,
        "last_backup_at": last_backup_at,
        "last_backup_bytes": last_backup_bytes,
        "backup_age_days": backup_age_days,
        "backup_state": backup_state,
        "disk": compute_server_disk_stats(upload_root, max_total_storage_mb),
        "timezone": resolved_tz_name,
    }


def mark_hosting_extended(
    expiry_date: str | None = None,
    tz_name: str | None = None,
    now_utc: datetime | None = None,
) -> str:
    """Record a hosting extension, defaulting new expiry to today_local + extend_days."""
    cfg = Setting.get_all_dict(None)
    resolved_tz = get_zone(tz_name or get_admin_timezone_name())
    base_now = now_utc or datetime.now(timezone.utc)
    if base_now.tzinfo is None:
        base_now = base_now.replace(tzinfo=timezone.utc)
    today_local = base_now.astimezone(resolved_tz).date()

    extend_days = _safe_int(cfg.get("hosting_extend_days"), DEFAULT_EXTEND_DAYS)
    if expiry_date is not None and str(expiry_date).strip():
        new_expiry = validate_expiry_date(str(expiry_date).strip(), today_local)
    else:
        new_expiry = (today_local + timedelta(days=extend_days)).isoformat()

    Setting.set_many(None, {"hosting_expiry_date": new_expiry})
    return new_expiry


def escape_ics_text(value: str) -> str:
    """Escape text property values per RFC 5545 section 3.3.11."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def fold_ics_line(line: str) -> str:
    """Fold a single ICS content line at <= 75 UTF-8 octets with CRLF + SPACE."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    chunks: list[str] = []
    cur = bytearray()
    limit = 75
    for ch in line:
        enc = ch.encode("utf-8")
        if len(cur) + len(enc) > limit:
            chunks.append(cur.decode("utf-8"))
            cur = bytearray(b" " + enc)
            limit = 75
        else:
            cur.extend(enc)
    if cur:
        chunks.append(cur.decode("utf-8"))
    return "\r\n".join(chunks)


def build_hosting_calendar_ics(status: dict[str, Any], now_utc: datetime | None = None) -> bytes:
    """Generate RFC 5545 VCALENDAR with hosting extend (with VALARM), weekly backup, and monthly disk check."""
    base_now = now_utc or datetime.now(timezone.utc)
    if base_now.tzinfo is None:
        base_now = base_now.replace(tzinfo=timezone.utc)
    tz = get_zone(status.get("timezone") or "UTC")
    today_local = base_now.astimezone(tz).date()
    dtstamp = base_now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    extend_days = _safe_int(status.get("extend_days"), DEFAULT_EXTEND_DAYS)
    lead_days = _safe_int(status.get("lead_days"), DEFAULT_LEAD_DAYS)
    interval_days = max(1, extend_days - lead_days)

    expiry_str = status.get("expiry_date")
    if expiry_str:
        try:
            expiry_d = date.fromisoformat(expiry_str)
        except ValueError:
            expiry_d = today_local + timedelta(days=extend_days)
    else:
        expiry_d = today_local + timedelta(days=extend_days)

    extend_start = expiry_d - timedelta(days=lead_days)
    extend_url = status.get("extend_url") or "https://www.pythonanywhere.com/"

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ExamForge//Hosting & Backups//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        # Event 1: Extend ExamForge hosting
        "BEGIN:VEVENT",
        "UID:examforge-hosting-extend@examforge.local",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART;VALUE=DATE:{extend_start.strftime('%Y%m%d')}",
        f"RRULE:FREQ=DAILY;INTERVAL={interval_days};COUNT=6",
        f"SUMMARY:{escape_ics_text('Extend ExamForge hosting')}",
        f"DESCRIPTION:{escape_ics_text(f'Log in to your host and click Extend before {expiry_d.isoformat()}. URL: {extend_url}')}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{escape_ics_text('Reminder: Extend ExamForge hosting tomorrow')}",
        "TRIGGER:-P1D",
        "END:VALARM",
        "END:VEVENT",
        # Event 2: Weekly backup
        "BEGIN:VEVENT",
        "UID:examforge-backup-weekly@examforge.local",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART;VALUE=DATE:{today_local.strftime('%Y%m%d')}",
        "RRULE:FREQ=WEEKLY;COUNT=26",
        f"SUMMARY:{escape_ics_text('Download ExamForge full backup')}",
        f"DESCRIPTION:{escape_ics_text('Open ExamForge Dashboard or Admin -> Hosting & Backups and download a full ZIP backup.')}",
        "END:VEVENT",
        # Event 3: Monthly disk usage check
        "BEGIN:VEVENT",
        "UID:examforge-disk-monthly@examforge.local",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART;VALUE=DATE:{today_local.strftime('%Y%m%d')}",
        "RRULE:FREQ=MONTHLY;COUNT=6",
        f"SUMMARY:{escape_ics_text('Check ExamForge disk usage')}",
        f"DESCRIPTION:{escape_ics_text('Check Admin -> Storage in ExamForge and purge old trash or unneeded test PDFs.')}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    folded = [fold_ics_line(ln) for ln in lines]
    return ("\r\n".join(folded) + "\r\n").encode("utf-8")


class _StreamingZipSink(io.RawIOBase):
    """Non-seekable writable sink feeding zipfile.ZipFile directly into an incremental chunk deque."""

    def __init__(self) -> None:
        self._buf: collections.deque[bytes] = collections.deque()
        self._pos = 0

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return False

    def tell(self) -> int:
        return self._pos

    def write(self, b: bytes | bytearray | memoryview) -> int:
        data = bytes(b)
        if data:
            self._buf.append(data)
            self._pos += len(data)
        return len(b)

    def drain(self) -> Iterator[bytes]:
        while self._buf:
            yield self._buf.popleft()


def stream_full_backup_zip(
    app_version: str,
    db_file_path: str | Path,
    upload_dir: str | Path,
    backup_dir: str | Path,
) -> Iterator[bytes]:
    """Stream full backup ZIP (SQLite snapshot + uploads + manifest.json + RESTORE.txt) in O(1) RAM.

    Updates Setting(user_id=None) last_backup_at & last_backup_bytes ONLY when the entire stream finishes.
    """
    db_path = Path(db_file_path)
    u_root = Path(upload_dir)
    b_dir = Path(backup_dir)
    tmp_snap = b_dir / f".full_snap_{uuid.uuid4().hex[:10]}.db"

    sink = _StreamingZipSink()
    now_dt = utcnow()
    date_tuple = time.gmtime(time.time())[:6]
    uploads_files = 0
    uploads_bytes = 0
    db_included = False
    completed = False
    aborted = False

    def _safe_zip_time(mtime: float | None = None) -> tuple[int, int, int, int, int, int]:
        t = time.localtime(mtime) if mtime is not None else time.localtime()
        if t.tm_year < 1980:
            return (1980, 1, 1, 0, 0, 0)
        return (t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec)

    try:
        if db_path.exists():
            create_safe_snapshot(db_path, tmp_snap)
            db_included = tmp_snap.exists()

        upload_entries: list[tuple[Path, str]] = []
        if u_root.exists():
            for fp in sorted(u_root.rglob("*")):
                if fp.is_file() and not fp.is_symlink():
                    rel = fp.relative_to(u_root).as_posix()
                    upload_entries.append((fp, rel))
                    uploads_files += 1
                    try:
                        uploads_bytes += fp.stat().st_size
                    except OSError:
                        pass

        manifest = {
            "manifest_version": 2,
            "schema_revision": "46f48c5f8dca",
            "app_version": app_version,
            "date": now_dt.isoformat() + "Z",
            "created_at": now_dt.isoformat() + "Z",
            "file_counts": {
                "uploads_files": uploads_files,
                "database_included": db_included,
                "total_files": uploads_files + (1 if db_included else 0) + 2,
            },
            "uploads_bytes": uploads_bytes,
        }

        restore_txt = (
            "ExamForge Full Backup Restore Guide\n"
            "=====================================\n\n"
            "1. Stop the ExamForge app (reload/disable on PythonAnywhere, or stop Gunicorn/Waitress).\n"
            "2. Copy examforge.db into your PERSISTENT_DIR (default: instance/examforge.db).\n"
            "3. Copy the uploads/ folder into your PERSISTENT_DIR/uploads/ directory.\n"
            "4. Run database migrations to verify schema compatibility:\n"
            "     flask db upgrade\n"
            "5. Start or reload the web application.\n"
        )

        with zipfile.ZipFile(sink, "w", allowZip64=True) as zf:
            # manifest.json
            m_info = zipfile.ZipInfo("manifest.json", date_time=date_tuple)
            m_info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(m_info, json.dumps(manifest, indent=2).encode("utf-8"))
            yield from sink.drain()

            # RESTORE.txt
            r_info = zipfile.ZipInfo("RESTORE.txt", date_time=date_tuple)
            r_info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(r_info, restore_txt.encode("utf-8"))
            yield from sink.drain()

            # Consistent SQLite DB snapshot (DEFLATED)
            if db_included and tmp_snap.exists():
                db_info = zipfile.ZipInfo("examforge.db", date_time=_safe_zip_time(tmp_snap.stat().st_mtime))
                db_info.compress_type = zipfile.ZIP_DEFLATED
                with zf.open(db_info, "w") as zdest, open(tmp_snap, "rb") as src:
                    while True:
                        chunk = src.read(STREAM_CHUNK_BYTES)
                        if not chunk:
                            break
                        zdest.write(chunk)
                        yield from sink.drain()
                yield from sink.drain()
                tmp_snap.unlink(missing_ok=True)

            # Uploads directory (ZIP_STORED for images, DEFLATED for others)
            for fp, rel in upload_entries:
                try:
                    st = fp.stat()
                except OSError:
                    continue
                zinfo = zipfile.ZipInfo(f"uploads/{rel}", date_time=_safe_zip_time(st.st_mtime))
                ext = fp.suffix.lower()
                zinfo.compress_type = zipfile.ZIP_STORED if ext in IMAGE_EXTENSIONS else zipfile.ZIP_DEFLATED
                with zf.open(zinfo, "w") as zdest, open(fp, "rb") as src:
                    while True:
                        chunk = src.read(STREAM_CHUNK_BYTES)
                        if not chunk:
                            break
                        zdest.write(chunk)
                        yield from sink.drain()
                yield from sink.drain()

        # Central directory + EOCD flushed when ZipFile.__exit__ runs
        yield from sink.drain()
        completed = True
    except GeneratorExit:
        aborted = True
        raise
    finally:
        tmp_snap.unlink(missing_ok=True)

    if completed and not aborted:
        Setting.set_many(
            None,
            {
                "last_backup_at": utcnow().isoformat(),
                "last_backup_bytes": str(sink.tell()),
            },
        )

