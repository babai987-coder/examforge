"""Safe SQLite online backup (connection.backup + atomic rename), filename-date retention, and single-leader scheduler."""

from __future__ import annotations

import fcntl
import logging
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

logger = logging.getLogger("examforge.backup")

RETENTION_DAYS = 7
_BACKUP_DATE_RE = re.compile(r"^examforge_(\d{4}-\d{2}-\d{2})\.db$")
_SCHEDULER_LOCK_FD = None


def create_safe_snapshot(db_path: str | Path, dest_path: str | Path, strip_arena: bool = True) -> bool:
    """Create a consistent SQLite snapshot using sqlite3.Connection.backup() and atomic os.replace()."""
    src = Path(db_path)
    dest = Path(dest_path)
    if not src.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest.parent / f".tmp_{dest.name}.{os.getpid()}"
    src_conn = sqlite3.connect(str(src), timeout=10.0)
    dst_conn = sqlite3.connect(str(tmp_dest))
    try:
        src_conn.backup(dst_conn)
        if strip_arena:
            # PRIVACY: never include owner-only My Arena rows, takeaways, day notes, stars, targets, or freed-page slack in admin DB snapshots
            cur = dst_conn.cursor()
            tables = [
                row[0]
                for row in cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND (name LIKE 'arena_%' OR name IN ('takeaways', 'exam_targets'))"
                ).fetchall()
            ]
            cur.execute("PRAGMA foreign_keys=OFF")
            for tbl in tables:
                cur.execute(f'DELETE FROM "{tbl}"')
                cur.execute(f'DROP TABLE IF EXISTS "{tbl}"')
            q_cols = {row[1] for row in cur.execute("PRAGMA table_info(questions)").fetchall()}
            scrub_sets = []
            if "starred" in q_cols:
                scrub_sets.append("starred = 0")
            if "starred_at" in q_cols:
                scrub_sets.append("starred_at = NULL")
            if "takeaway" in q_cols:
                scrub_sets.append("takeaway = NULL")
            if scrub_sets:
                cur.execute(f"UPDATE questions SET {', '.join(scrub_sets)}")
            dst_conn.commit()
            cur.execute("VACUUM")
            dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()
    os.replace(tmp_dest, dest)
    return True


def ensure_daily_backup(
    db_path: str | Path,
    backup_dir: str | Path,
    retention_days: int = RETENTION_DAYS,
) -> dict:
    """Create today's SQLite snapshot if missing, and prune backups older than retention_days by filename date."""
    bdir = Path(backup_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    keep_days = max(1, int(retention_days))

    today_dt = datetime.now(timezone.utc).date()
    today_str = today_dt.strftime("%Y-%m-%d")
    dest = bdir / f"examforge_{today_str}.db"

    created = False
    if Path(db_path).exists() and not dest.exists():
        try:
            created = create_safe_snapshot(db_path, dest)
            if created:
                logger.info("Created daily SQLite backup: %s", dest.name)
        except Exception as exc:
            logger.warning("Daily backup failed: %s", exc)

    # Prune backups older than retention_days using date parsed from filename (not mtime)
    cutoff_date = today_dt - timedelta(days=keep_days)
    for item in bdir.glob("examforge_*.db"):
        m = _BACKUP_DATE_RE.match(item.name)
        if not m:
            continue
        try:
            file_date = datetime.strptime(m.group(1), "%Y-%m-%d").date()
            if file_date < cutoff_date:
                item.unlink(missing_ok=True)
        except Exception:
            pass

    backups = sorted(bdir.glob("examforge_*.db"), reverse=True)
    return {
        "created_today": created,
        "latest_backup": backups[0].name if backups else None,
        "backup_count": len(backups),
        "retention_days": keep_days,
    }


def start_backup_scheduler(
    db_path: str | Path,
    backup_dir: str | Path,
    retention_days: int = RETENTION_DAYS,
) -> bool:
    """Start a single daily-backup background thread across workers using an exclusive flock."""
    global _SCHEDULER_LOCK_FD
    bdir = Path(backup_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    lock_file = bdir / ".backup.lock"
    try:
        fd = open(lock_file, "w")
        fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _SCHEDULER_LOCK_FD = fd  # Keep open for process lifetime
    except OSError:
        return False

    def _loop() -> None:
        while True:
            try:
                ensure_daily_backup(db_path, bdir, retention_days=retention_days)
            except Exception as exc:
                logger.warning("Scheduled backup error: %s", exc)
            time.sleep(3600)

    threading.Thread(target=_loop, daemon=True, name="ef-backup-scheduler").start()
    return True
