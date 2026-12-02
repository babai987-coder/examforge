"""Comprehensive pytest coverage for Admin CLI, Config Switches, Hosting API, ICS, and Streaming Full Backup."""

from __future__ import annotations

import io
import json
import sqlite3
import threading
import time
import tracemalloc
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pymupdf
from werkzeug.serving import make_server

from models import Setting, User
from services.backup import ensure_daily_backup
from services.hosting import get_hosting_status
from tests.conftest import CSRFClient


def _register_admin_and_user(app):
    """Register one admin ('admin_user'), set & unlock a random PIN, and register ('alice')."""
    import secrets

    admin_c = CSRFClient(app.test_client())
    r1 = admin_c.post(
        "/api/auth/register",
        json={"username": "admin_user", "password": "AdminPass123!", "invite_code": "TESTINVITE"},
    )
    assert r1.status_code == 201
    assert r1.get_json()["user"]["is_admin"] is True

    rand_pin = f"{secrets.randbelow(900000) + 100000}"
    pin_res = admin_c.post("/api/admin/pin/set", json={"new_pin": rand_pin, "account_password": "AdminPass123!"})
    assert pin_res.status_code == 200

    user_c = CSRFClient(app.test_client())
    r2 = user_c.post(
        "/api/auth/register",
        json={"username": "alice", "password": "AlicePass123!", "invite_code": "TESTINVITE"},
    )
    assert r2.status_code == 201
    assert r2.get_json()["user"]["is_admin"] is False
    return admin_c, user_c


def _make_pdf(path: Path, pages: int = 1, text: str = "1. Sample Q?\nA) 1  B) 2  C) 3  D) 4"):
    doc = pymupdf.open()
    for idx in range(pages):
        p = doc.new_page()
        p.insert_text((45, 50), f"{idx + 1}. Sample Q{idx + 1}?\nA) 1  B) 2  C) 3  D) 4" if pages > 1 else text, fontsize=11)
    doc.save(str(path))
    doc.close()


def test_hosting_state_boundaries_leap_day_month_end_and_kolkata_midnight(app):
    _register_admin_and_user(app)
    with app.app_context():
        # Unset state when no date is configured
        st_unset = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC")
        assert st_unset["state"] == "unset"
        assert st_unset["days_left"] is None
        assert st_unset["backup_state"] == "never"

        # State boundaries: 6 -> ok, 5 -> soon, 3 -> soon, 2 -> urgent, 0 -> urgent, -1 -> overdue
        now_utc = datetime(2026, 5, 10, 12, 0, tzinfo=timezone.utc)
        expected = [
            (6, "ok"),
            (5, "soon"),
            (3, "soon"),
            (2, "urgent"),
            (0, "urgent"),
            (-1, "overdue"),
        ]
        for delta, expected_state in expected:
            exp_date = (now_utc.date() + timedelta(days=delta)).isoformat()
            Setting.set_many(None, {"hosting_expiry_date": exp_date, "hosting_lead_days": "5"})
            st = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=now_utc)
            assert st["days_left"] == delta
            assert st["state"] == expected_state

        # Leap day calculation (2024-02-29)
        leap_utc = datetime(2024, 2, 24, 10, 0, tzinfo=timezone.utc)
        Setting.set_many(None, {"hosting_expiry_date": "2024-02-29", "hosting_lead_days": "5"})
        st_leap = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=leap_utc)
        assert st_leap["days_left"] == 5
        assert st_leap["state"] == "soon"

        # Month-end rollover
        month_end_utc = datetime(2026, 1, 31, 10, 0, tzinfo=timezone.utc)
        Setting.set_many(None, {"hosting_expiry_date": "2026-02-02", "hosting_lead_days": "5"})
        st_me = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=month_end_utc)
        assert st_me["days_left"] == 2
        assert st_me["state"] == "urgent"

        # Timezone near midnight in Asia/Kolkata (+05:30):
        # 2026-03-01 19:00 UTC is 2026-03-02 00:30 in Asia/Kolkata!
        near_midnight_utc = datetime(2026, 3, 1, 19, 0, tzinfo=timezone.utc)
        Setting.set_many(None, {"hosting_expiry_date": "2026-03-02", "hosting_lead_days": "5"})
        st_utc = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=near_midnight_utc)
        st_ist = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="Asia/Kolkata", now_utc=near_midnight_utc)
        assert st_utc["days_left"] == 1
        assert st_ist["days_left"] == 0
        assert st_ist["state"] == "urgent"

        # Backup state thresholds: 7 days or less -> ok, 8 days -> due
        Setting.set_many(None, {"last_backup_at": (now_utc - timedelta(days=7)).replace(tzinfo=None).isoformat()})
        st_bk_ok = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=now_utc)
        assert st_bk_ok["backup_age_days"] == 7
        assert st_bk_ok["backup_state"] == "ok"

        Setting.set_many(None, {"last_backup_at": (now_utc - timedelta(days=8)).replace(tzinfo=None).isoformat()})
        st_bk_due = get_hosting_status(app.config["UPLOAD_FOLDER"], 450, tz_name="UTC", now_utc=now_utc)
        assert st_bk_due["backup_age_days"] == 8
        assert st_bk_due["backup_state"] == "due"


def test_hosting_validation_non_admin_403_default_extended_and_ics(app):
    admin_c, user_c = _register_admin_and_user(app)

    # Non-admin gets 403 on every admin hosting & backup endpoint
    assert user_c.get("/api/admin/hosting").status_code == 403
    assert user_c.put("/api/admin/hosting", json={"provider": "pythonanywhere"}).status_code == 403
    assert user_c.post("/api/admin/hosting/extended", json={}).status_code == 403
    assert user_c.get("/api/admin/hosting/calendar.ics").status_code == 403
    assert user_c.get("/api/admin/backup/full").status_code == 403

    # URL validation rejects http, javascript:, userinfo spoofing, other hosts
    bad_urls = [
        "http://www.pythonanywhere.com/user/alice/webapps/",
        "javascript:alert(1)",
        "https://evil.com/webapps/",
        "https://fake-pythonanywhere.com/",
        "https://evil.com@pythonanywhere.com/",
        "ftp://pythonanywhere.com/",
    ]
    for bad in bad_urls:
        r = admin_c.put("/api/admin/hosting", json={"provider": "pythonanywhere", "extend_url": bad})
        assert r.status_code == 400, f"Should reject URL: {bad}"

    # Rejects invalid provider, out-of-range dates, and invalid days
    assert admin_c.put("/api/admin/hosting", json={"provider": "heroku"}).status_code == 400
    assert admin_c.put("/api/admin/hosting", json={"extend_days": 0}).status_code == 400
    assert admin_c.put("/api/admin/hosting", json={"lead_days": 366}).status_code == 400
    assert admin_c.put("/api/admin/hosting", json={"expiry_date": "2025-02-29"}).status_code == 400
    assert admin_c.put("/api/admin/hosting", json={"expiry_date": (datetime.now(timezone.utc).date() + timedelta(days=401)).isoformat()}).status_code == 400
    assert admin_c.put("/api/admin/hosting", json={"expiry_date": (datetime.now(timezone.utc).date() - timedelta(days=366)).isoformat()}).status_code == 400

    # Valid save
    target_exp = (datetime.now(timezone.utc).date() + timedelta(days=20)).isoformat()
    ok = admin_c.put(
        "/api/admin/hosting",
        json={
            "provider": "pythonanywhere",
            "extend_url": "https://www.pythonanywhere.com/user/testadmin/webapps/",
            "expiry_date": target_exp,
            "extend_days": 30,
            "lead_days": 5,
        },
    )
    assert ok.status_code == 200
    assert ok.get_json()["state"] == "ok"

    # Default "extended" date = today + extend_days (30)
    ext_res = admin_c.post("/api/admin/hosting/extended", json={})
    assert ext_res.status_code == 200
    expected_ext = (datetime.now(timezone.utc).date() + timedelta(days=30)).isoformat()
    assert ext_res.get_json()["expiry_date"] == expected_ext

    # ICS validity: BEGIN:VCALENDAR, three VEVENTs, RRULEs, VALARM, stable UIDs, CRLF
    ics_r1 = admin_c.get("/api/admin/hosting/calendar.ics")
    ics_r2 = admin_c.get("/api/admin/hosting/calendar.ics")
    assert ics_r1.status_code == 200
    assert "text/calendar" in ics_r1.content_type
    raw = ics_r1.data
    assert b"\r\n" in raw
    # Ensure NO bare LF without CR
    assert b"\n" not in raw.replace(b"\r\n", b"")

    txt = raw.decode("utf-8")
    assert txt.startswith("BEGIN:VCALENDAR\r\n")
    assert txt.strip().endswith("END:VCALENDAR")
    assert txt.count("BEGIN:VEVENT") == 3
    assert txt.count("END:VEVENT") == 3
    assert "SUMMARY:Extend ExamForge hosting" in txt
    assert "RRULE:FREQ=DAILY;INTERVAL=25;COUNT=6" in txt
    assert "BEGIN:VALARM" in txt and "TRIGGER:-P1D" in txt
    assert "SUMMARY:Download ExamForge full backup" in txt
    assert "RRULE:FREQ=WEEKLY;COUNT=26" in txt
    assert "SUMMARY:Check ExamForge disk usage" in txt
    assert "RRULE:FREQ=MONTHLY;COUNT=6" in txt

    uids_1 = [ln for ln in txt.split("\r\n") if ln.startswith("UID:")]
    uids_2 = [ln for ln in ics_r2.data.decode("utf-8").split("\r\n") if ln.startswith("UID:")]
    assert len(uids_1) == 3 and uids_1 == uids_2


def test_full_backup_zip_streaming_200mb_low_ram_and_completion_only_timestamp(app, tmp_path):
    admin_c, _user_c = _register_admin_and_user(app)
    upload_dir = Path(app.config["UPLOAD_FOLDER"]) / "1" / "big_job"
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Create a 200 MB fake uploads folder (4 x 50 MB dummy .png files written in 1 MB blocks)
    block = b"\x89PNG\r\n\x1a\n" + (b"X" * (1024 * 1024 - 8))
    for i in range(4):
        fp = upload_dir / f"page_{i}.png"
        with open(fp, "wb") as fh:
            for _ in range(50):
                fh.write(block)

    # 1. Aborted stream must NOT set last_backup_at (via real WSGI HTTP server + partial read)
    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        # Obtain authenticated session & admin unlock cookies from test client and copy into urllib request
        sess_c = admin_c.raw.get_cookie("session")
        pin_c = admin_c.raw.get_cookie("ef_admin_unlock")
        cookie_parts = []
        if sess_c:
            cookie_parts.append(f"session={sess_c.value}")
        if pin_c:
            cookie_parts.append(f"ef_admin_unlock={pin_c.value}")
        headers = {"Cookie": "; ".join(cookie_parts)} if cookie_parts else {}
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/admin/backup/full", headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            _first_chunk = resp.read(16384)
            # Close before stream completes!
        time.sleep(0.15)
        st_after_abort = admin_c.get("/api/admin/hosting").get_json()
        assert st_after_abort["last_backup_at"] is None
        assert st_after_abort["backup_state"] == "never"
    finally:
        server.shutdown()

    # 2. Stream full 200+ MB ZIP while measuring peak Python RAM (tracemalloc)
    tracemalloc.start()
    res = admin_c.raw.get("/api/admin/backup/full", buffered=False)
    assert res.status_code == 200
    total_streamed = 0
    for chunk in res.response:
        total_streamed += len(chunk)
    res.close()
    _cur, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert total_streamed >= 200 * 1024 * 1024
    # Streaming peak Python RAM must remain tiny (< 16 MB for a >200 MB archive)
    assert peak_bytes < 16 * 1024 * 1024, f"Peak traced RAM too high: {peak_bytes / (1024 * 1024):.2f} MB"

    # Completion sets last_backup_at
    st_done = admin_c.get("/api/admin/hosting").get_json()
    assert st_done["last_backup_at"] is not None
    assert st_done["backup_state"] == "ok"

    # 3. Verify ZIP structure, compression types, SQLite snapshot integrity, manifest & RESTORE.txt
    for fp in upload_dir.glob("*.png"):
        fp.unlink()
    (upload_dir / "diagram.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"IMG" * 50)
    (upload_dir / "notes.txt").write_bytes(b"hello examforge")

    full_res = admin_c.get("/api/admin/backup/full")
    assert full_res.status_code == 200
    raw_zip = full_res.data
    with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert {"manifest.json", "RESTORE.txt", "examforge.db", "uploads/1/big_job/diagram.png"}.issubset(names)

        # ZIP_STORED for images, DEFLATED for DB
        assert zf.getinfo("uploads/1/big_job/diagram.png").compress_type == zipfile.ZIP_STORED
        assert zf.getinfo("examforge.db").compress_type == zipfile.ZIP_DEFLATED

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["app_version"]
        assert "date" in manifest
        assert manifest["file_counts"]["uploads_files"] == 2
        assert manifest["file_counts"]["database_included"] is True

        restore_txt = zf.read("RESTORE.txt").decode("utf-8")
        assert "PERSISTENT_DIR" in restore_txt
        assert "flask db upgrade" in restore_txt

        # Verify SQLite snapshot inside ZIP is readable & valid
        snap_check = tmp_path / "extracted.db"
        snap_check.write_bytes(zf.read("examforge.db"))
        conn = sqlite3.connect(str(snap_check))
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        conn.close()
        assert integrity == "ok"


def test_config_switches_executor_storage_cap_and_retention(app, tmp_path):
    admin_c, _user_c = _register_admin_and_user(app)
    pdf_1p = tmp_path / "one.pdf"
    _make_pdf(pdf_1p, pages=1)
    pdf_3p = tmp_path / "three.pdf"
    _make_pdf(pdf_3p, pages=3)

    # 1. PARSE_EXECUTOR = thread
    app.config["PARSE_EXECUTOR"] = "thread"
    with open(pdf_1p, "rb") as fh:
        r_thr = admin_c.post("/api/import", data={"source": "pdf", "file": (fh, "one.pdf")}, content_type="multipart/form-data")
    assert r_thr.status_code == 202
    jid = r_thr.get_json()["job_id"]
    completed = None
    for _ in range(60):
        st = admin_c.get(f"/api/import/status/{jid}").get_json()
        if st["status"] == "completed":
            completed = st
            break
        time.sleep(0.05)
    assert completed is not None and len(completed["result"]["questions"]) == 1

    # 2. PARSE_EXECUTOR = inline, capped by MAX_PDF_PAGES
    app.config["PARSE_EXECUTOR"] = "inline"
    app.config["MAX_PDF_PAGES"] = 2
    with open(pdf_3p, "rb") as fh:
        r_cap = admin_c.post("/api/import", data={"source": "pdf", "file": (fh, "three.pdf")}, content_type="multipart/form-data")
    assert r_cap.status_code == 400
    assert "page" in r_cap.get_json()["error"].lower()

    pdf_2p = tmp_path / "two.pdf"
    _make_pdf(pdf_2p, pages=2)
    with open(pdf_2p, "rb") as fh:
        r_inl = admin_c.post("/api/import", data={"source": "pdf", "file": (fh, "two.pdf")}, content_type="multipart/form-data")
    assert r_inl.status_code == 200
    body_inl = r_inl.get_json()
    assert body_inl["status"] == "completed"
    assert body_inl["result"] is not None

    # 3. MAX_TOTAL_STORAGE_MB warning at >= 80% and refusal when exceeded
    # Create ~850 KB in uploads and set limit to 1 MB (warn), then 500 KB (refuse)
    pad_file = Path(app.config["UPLOAD_FOLDER"]) / "1" / "pad" / "fill.bin"
    pad_file.parent.mkdir(parents=True, exist_ok=True)
    pad_file.write_bytes(b"Z" * (850 * 1024))

    app.config["MAX_TOTAL_STORAGE_MB"] = 1
    app.config["MAX_TOTAL_STORAGE_BYTES"] = 1 * 1024 * 1024
    st_warn = admin_c.get("/api/admin/hosting").get_json()
    assert st_warn["disk"]["state"] == "warn"

    pdf_fresh = tmp_path / "fresh_warn.pdf"
    _make_pdf(pdf_fresh, pages=1, text="1. Fresh Q?\nA) 1  B) 2  C) 3  D) 4")
    with open(pdf_fresh, "rb") as fh:
        r_warn = admin_c.post("/api/import", data={"source": "pdf", "file": (fh, "fresh_warn.pdf")}, content_type="multipart/form-data")
    assert r_warn.status_code == 200
    assert "storage_warning" in r_warn.get_json()

    app.config["MAX_TOTAL_STORAGE_BYTES"] = 500 * 1024
    with open(pdf_fresh, "rb") as fh:
        r_full = admin_c.post("/api/import", data={"source": "pdf", "file": (fh, "fresh_warn.pdf")}, content_type="multipart/form-data")
    assert r_full.status_code == 413
    assert "The server's storage is almost full. Delete old tests or ask the admin for a backup." in r_full.get_json()["error"]

    # 4. BACKUP_RETENTION_DAYS honored by ensure_daily_backup
    bdir = tmp_path / "retention_backups"
    bdir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    old_name = f"examforge_{(today - timedelta(days=5)).isoformat()}.db"
    keep_name = f"examforge_{(today - timedelta(days=2)).isoformat()}.db"
    (bdir / old_name).write_bytes(b"old")
    (bdir / keep_name).write_bytes(b"keep")
    info = ensure_daily_backup(app.config["DB_FILE_PATH"], bdir, retention_days=3)
    assert not (bdir / old_name).exists()
    assert (bdir / keep_name).exists()
    assert info["retention_days"] == 3


def test_four_flask_cli_commands_and_last_admin_guard(app):
    _register_admin_and_user(app)
    runner = app.test_cli_runner()

    # Unknown user -> friendly error & exit 1
    r_miss = runner.invoke(args=["make-admin", "ghost_user"])
    assert r_miss.exit_code == 1
    assert "not found" in r_miss.output.lower()

    # Refuses to remove the last remaining admin
    r_last = runner.invoke(args=["remove-admin", "admin_user"])
    assert r_last.exit_code == 1
    assert "last" in r_last.output.lower()

    # Promote alice -> now 2 admins
    r_make = runner.invoke(args=["make-admin", "alice"])
    assert r_make.exit_code == 0
    assert "now an admin" in r_make.output.lower()
    with app.app_context():
        assert User.query.filter_by(username="alice").first().is_admin is True

    # Now remove-admin succeeds on alice
    r_rem = runner.invoke(args=["remove-admin", "alice"])
    assert r_rem.exit_code == 0
    with app.app_context():
        assert User.query.filter_by(username="alice").first().is_admin is False

    # set-hosting validates identically to PUT /api/admin/hosting
    r_bad_url = runner.invoke(args=["set-hosting", "--extend-url", "http://pythonanywhere.com/"])
    assert r_bad_url.exit_code == 1
    assert "https" in r_bad_url.output.lower()

    target_date = (datetime.now(timezone.utc).date() + timedelta(days=12)).isoformat()
    r_set = runner.invoke(
        args=[
            "set-hosting",
            "--provider", "pythonanywhere",
            "--extend-url", "https://www.pythonanywhere.com/user/demo/webapps/",
            "--expiry", target_date,
            "--extend-days", "30",
            "--lead-days", "5",
        ]
    )
    assert r_set.exit_code == 0
    assert "pythonanywhere" in r_set.output.lower()

    # hosting-status prints provider, expiry date, days left, state, backup age, disk usage
    r_status = runner.invoke(args=["hosting-status"])
    assert r_status.exit_code == 0
    out = r_status.output.lower()
    assert "provider:" in out and "pythonanywhere" in out
    assert f"expiry date: {target_date}" in out
    assert "days left: 12" in out
    assert "state: ok" in out
    assert "backup age:" in out
    assert "disk usage:" in out

