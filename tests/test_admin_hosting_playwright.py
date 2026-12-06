"""Playwright E2E tests for Admin Console, Hosting & Backups card, downloads, mobile/dark, non-admin isolation, and axe-core."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from werkzeug.serving import make_server

from app import create_app
from models import db

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str, context: str | None = None):
    res = axe.run(page, context=context)
    assert res.violations_count == 0, f"Axe violations on {label} ({context or 'full'}):\n{res.generate_report()}"


def _signup_user(page, base_url: str, username: str, password: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')")
    page.fill("#authUsername", username)
    page.fill("#authPassword", password)
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_admin_hosting_card_downloads_mobile_axe_and_non_admin_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    upload_root = tmp_path / "uploads"
    upload_root.mkdir(parents=True, exist_ok=True)
    sample_asset = upload_root / "1" / "sample_job" / "diagram.png"
    sample_asset.parent.mkdir(parents=True, exist_ok=True)
    sample_asset.write_bytes(b"\x89PNG\r\n\x1a\n" + b"TESTIMG" * 20)

    db_file = tmp_path / "pw_admin.db"
    app = create_app(
        {
            "TESTING": True,
            "ADMIN_USERNAME": "admin_user",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_root),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "BACKUP_FOLDER": str(tmp_path / "backups"),
            "DB_FILE_PATH": str(db_file),
            "SECRET_KEY": "pw-admin-test-secret",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    axe = axe_mod.Axe()

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)

            # ------------------------------------------------------------
            # 1. Admin flow (desktop light -> card states -> modal -> downloads -> AdminView -> dark -> mobile 390px)
            # ------------------------------------------------------------
            ctx_adm = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
            page = ctx_adm.new_page()
            _signup_user(page, base_url, "admin_user", "AdminStrong123!")

            # Admin nav item is visible; Dashboard card starts locked in compact reminder state
            page.wait_for_selector("aside .ef-nav-item:has-text('Admin')", timeout=10000)
            region = page.locator("[role='region'][aria-label='Hosting and Backups']")
            region.wait_for(state="visible", timeout=10000)
            assert region.locator("text=Hosting state: unset").is_visible()

            # Unlock via PIN setup modal so full Hosting card & /admin actions become active
            import secrets as _sec
            rand_pin = f"{_sec.randbelow(900000) + 100000}"
            region.locator("button:has-text(\"I've extended it\")").click()
            page.wait_for_selector("#efPinCreate1", timeout=5000)
            page.fill("#efPinCreate1", rand_pin)
            page.fill("#efPinCreate2", rand_pin)
            page.fill("#efPinAcctPw", "AdminStrong123!")
            page.locator("#efPinSubmitBtn").click()
            page.wait_for_selector("text=Set your hosting expiry date", timeout=8000)
            _assert_zero_axe(axe, page, "dashboard_hosting_unset_light", "[aria-label='Hosting and Backups']")

            # Cycle through +20 (ok), +4 (soon), +1 (urgent), -2 (overdue) via API
            def _set_expiry_days(delta: int):
                tz_name = page.evaluate("store.user?.timezone || 'UTC'")
                try:
                    today = datetime.now(ZoneInfo(tz_name)).date()
                except Exception:
                    today = datetime.now(timezone.utc).date()
                d_str = (today + timedelta(days=delta)).isoformat()
                ok = page.evaluate(
                    f"""(async () => {{
                        await api.put('/api/admin/hosting', {{
                            provider: 'pythonanywhere',
                            extend_url: 'https://www.pythonanywhere.com/user/admin_user/webapps/',
                            expiry_date: '{d_str}',
                            extend_days: 30,
                            lead_days: 5
                        }});
                        return true;
                    }})()"""
                )
                assert ok is True
                page.reload(wait_until="networkidle")
                region.wait_for(state="visible", timeout=10000)

            # +20 days -> ok (no red dot)
            _set_expiry_days(20)
            assert region.locator("text=Hosting extend due in 20 days").is_visible()
            assert page.locator("aside .ef-nav-dot").count() == 0

            # +4 days -> soon (amber banner + red dot)
            _set_expiry_days(4)
            assert region.locator("text=Extend your PythonAnywhere app within 4 days").is_visible()
            assert page.locator("aside .ef-nav-dot").count() == 1
            _assert_zero_axe(axe, page, "dashboard_hosting_soon_light", "[aria-label='Hosting and Backups']")

            # +1 day -> urgent (red banner + red dot)
            _set_expiry_days(1)
            assert region.locator("text=Extend today").is_visible()
            assert page.locator("aside .ef-nav-dot").count() == 1

            # -2 days -> overdue (red banner + red dot + login toast when freshly loaded)
            _set_expiry_days(-2)
            assert region.locator("text=Your app may already be offline, extend now").is_visible()
            assert page.locator("aside .ef-nav-dot").count() == 1
            assert page.locator(".ef-toast:has-text('Hosting reminder')").is_visible()
            _assert_zero_axe(axe, page, "dashboard_hosting_overdue_light", "[aria-label='Hosting and Backups']")

            # Dark theme axe check on overdue state
            page.evaluate("store.toggleTheme()")
            assert page.evaluate("document.documentElement.getAttribute('data-bs-theme')") == "dark"
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")
            _assert_zero_axe(axe, page, "dashboard_hosting_overdue_dark", "[aria-label='Hosting and Backups']")

            # Verify Extend now link attributes
            ext_link = region.locator("a:has-text('Extend now')")
            assert ext_link.get_attribute("target") == "_blank"
            assert "noopener" in (ext_link.get_attribute("rel") or "")

            # "I've extended it" modal flow -> moves expiry date and clears banner & red dot
            region.get_by_role("button", name="I've extended it").click()
            page.wait_for_selector("text=Use the exact date shown on the PythonAnywhere Web tab", timeout=5000)
            page.get_by_role("button", name="Save New Expiry").click()
            page.wait_for_selector("text=Hosting extend due in", timeout=8000)
            assert page.locator("aside .ef-nav-dot").count() == 0

            # .ics download
            with page.expect_download() as ics_dl_info:
                region.locator("button:has-text('Add to calendar')").click()
            ics_dl = ics_dl_info.value
            ics_path = Path(ics_dl.path())
            ics_txt = ics_path.read_text(encoding="utf-8")
            assert "BEGIN:VCALENDAR" in ics_txt
            assert ics_txt.count("BEGIN:VEVENT") == 3

            # Full backup ZIP download, unzip, and verify
            with page.expect_download() as zip_dl_info:
                region.locator("button:has-text('Download full backup')").click()
            zip_dl = zip_dl_info.value
            zip_path = Path(zip_dl.path())
            with zipfile.ZipFile(zip_path, "r") as zf:
                assert zf.testzip() is None
                names = set(zf.namelist())
                assert {"manifest.json", "RESTORE.txt", "examforge.db", "uploads/1/sample_job/diagram.png"}.issubset(names)
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                assert manifest["file_counts"]["uploads_files"] >= 1
                extracted_db = tmp_path / "dl_check.db"
                extracted_db.write_bytes(zf.read("examforge.db"))
                conn = sqlite3.connect(str(extracted_db))
                assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
                conn.close()

            # Check Settings "Go to Admin" link -> navigates to /#/admin
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("a:has-text('Go to Admin')", timeout=8000)
            page.locator("a:has-text('Go to Admin')").click()
            page.wait_for_selector("h1:has-text('Admin Console')", timeout=8000)

            # AdminView tabs + axe in Dark & Light
            _assert_zero_axe(axe, page, "admin_users_dark")
            page.get_by_role("tab", name="Hosting & Backups").click()
            page.wait_for_selector("#admHostProvider", timeout=5000)
            _assert_zero_axe(axe, page, "admin_hosting_dark")
            page.get_by_role("tab", name="Storage").click()
            page.wait_for_selector("text=Server Disk Usage", timeout=5000)
            _assert_zero_axe(axe, page, "admin_storage_dark")

            page.evaluate("store.toggleTheme()")
            assert page.evaluate("document.documentElement.getAttribute('data-bs-theme')") == "light"
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")
            _assert_zero_axe(axe, page, "admin_storage_light")

            # Mobile viewport 390x844 check (Dashboard Hosting card + Mobile More sheet Admin link)
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            region.wait_for(state="visible", timeout=10000)
            page.locator(".ef-bottom-nav button:has-text('More')").click()
            page.wait_for_selector("#mobileMoreSheet", timeout=5000)
            assert page.locator("#mobileMoreSheet .ef-more-sheet-item:has-text('Admin')").is_visible()
            page.locator("#mobileMoreSheet button[aria-label='Close navigation menu']").click()
            _assert_zero_axe(axe, page, "dashboard_hosting_mobile_390", "[aria-label='Hosting and Backups']")

            # ------------------------------------------------------------
            # 2. Non-admin isolation flow
            # ------------------------------------------------------------
            ctx_user = browser.new_context(viewport={"width": 1280, "height": 900})
            page_u = ctx_user.new_page()
            _signup_user(page_u, base_url, "normal_student", "StudentStrong123!")

            # No Admin link in sidebar or mobile More sheet, no Hosting card on dashboard
            assert page_u.locator("aside .ef-nav-item:has-text('Admin')").count() == 0
            page_u.set_viewport_size({"width": 390, "height": 844})
            page_u.locator(".ef-bottom-nav button:has-text('More')").click()
            page_u.wait_for_selector("#mobileMoreSheet", timeout=5000)
            assert page_u.locator("#mobileMoreSheet .ef-more-sheet-item:has-text('Admin')").count() == 0
            page_u.locator("#mobileMoreSheet button[aria-label='Close navigation menu']").click()
            page_u.set_viewport_size({"width": 1280, "height": 900})
            assert page_u.locator("[role='region'][aria-label='Hosting and Backups']").count() == 0

            # No "Go to Admin" in Settings
            page_u.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page_u.wait_for_selector("text=Settings & Data", timeout=8000)
            assert page_u.locator("a:has-text('Go to Admin')").count() == 0

            # Navigating directly to /#/admin renders NotFound page
            page_u.goto(f"{base_url}/#/admin", wait_until="networkidle")
            page_u.wait_for_selector("h1:has-text('Page Not Found')", timeout=8000)
            assert page_u.locator("text=Invite Code & Accounts").count() == 0

            ctx_adm.close()
            ctx_user.close()
            browser.close()
    finally:
        server.shutdown()

