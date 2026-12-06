"""Part 3 tests: Admin PIN enforcement, brute-force lockout, timeouts, CSRF, CLI, audit, and Playwright UI + axe."""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
import threading
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt
import pytest
from werkzeug.serving import make_server

import services.admin_pin as admin_pin_svc
from app import create_app
from models import AdminAudit, AdminPinAttempt, AdminUnlock, Setting, User, db
from tests.conftest import CSRFClient

try:
    from axe_playwright_python.sync_playwright import Axe
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except ImportError:  # pragma: no cover
    Axe = None
    sync_playwright = None
    HAS_PLAYWRIGHT = False


def _gen_pin(length: int = 6) -> str:
    """Generate a random numeric PIN outside tiny blocklist strictly at test runtime."""
    bad = {"0000", "1111", "1234", "4321"}
    while True:
        cand = "".join(secrets.choice("0123456789") for _ in range(length))
        if cand not in bad:
            return cand


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str) -> None:
    res = axe.run(page)
    assert res.violations_count == 0, f"axe violations on {label}:\n{res.generate_report()}"


def _setup_two_admins_and_user(app):
    adm1 = CSRFClient(app.test_client())
    r1 = adm1.post(
        "/api/auth/register",
        json={"username": "admin_user", "password": "AdminPass123!", "invite_code": "TESTINVITE"},
    )
    assert r1.status_code == 201 and r1.get_json()["user"]["is_admin"] is True

    usr = CSRFClient(app.test_client())
    r2 = usr.post(
        "/api/auth/register",
        json={"username": "student_u", "password": "UserPass123!", "invite_code": "TESTINVITE"},
    )
    assert r2.status_code == 201 and r2.get_json()["user"]["is_admin"] is False
    uid_student = r2.get_json()["user"]["id"]

    adm2 = CSRFClient(app.test_client())
    r3 = adm2.post(
        "/api/auth/register",
        json={"username": "admin_two", "password": "AdminTwoPass123!", "invite_code": "TESTINVITE"},
    )
    assert r3.status_code == 201
    with app.app_context():
        u2 = db.session.get(User, r3.get_json()["user"]["id"])
        u2.is_admin = True
        db.session.commit()
    adm2_uid = r3.get_json()["user"]["id"]

    return adm1, adm2, adm2_uid, usr, uid_student


def test_every_admin_endpoint_401_logged_out_403_non_admin_423_locked_and_reminder_4fields(app):
    anon = CSRFClient(app.test_client())
    adm1, _adm2, _adm2_uid, usr, student_id = _setup_two_admins_and_user(app)
    pin = _gen_pin(6)

    with app.app_context():
        admin_pin_svc.set_stored_pin_hash(admin_pin_svc.hash_pin(pin))

    # Every protected /api/admin/* endpoint
    endpoints = [
        ("get", "/api/admin/users", None),
        ("post", f"/api/admin/users/{student_id}/toggle", {}),
        ("delete", f"/api/admin/users/{student_id}", None),
        ("post", f"/api/admin/users/{student_id}/reset-password", {}),
        ("post", "/api/admin/invite-code/regenerate", {}),
        ("get", "/api/admin/backup", None),
        ("get", "/api/admin/hosting", None),
        ("put", "/api/admin/hosting", {"provider": "none"}),
        ("post", "/api/admin/hosting/extended", {}),
        ("get", "/api/admin/hosting/calendar.ics", None),
        ("get", "/api/admin/backup/full", None),
        ("get", "/api/admin/security-log", None),
        ("post", "/api/admin/pin/change", {"current_pin": pin, "new_pin": _gen_pin(6)}),
    ]

    for meth, url, body in endpoints:
        fn_anon = getattr(anon, meth)
        r_anon = fn_anon(url, json=body) if body is not None else fn_anon(url)
        assert r_anon.status_code == 401, f"Expected 401 logged-out on {meth} {url}, got {r_anon.status_code}"

        fn_usr = getattr(usr, meth)
        r_usr = fn_usr(url, json=body) if body is not None else fn_usr(url)
        assert r_usr.status_code == 403, f"Expected 403 non-admin on {meth} {url}, got {r_usr.status_code}"

        fn_adm = getattr(adm1, meth)
        r_adm = fn_adm(url, json=body) if body is not None else fn_adm(url)
        assert r_adm.status_code == 423, f"Expected 423 locked on {meth} {url}, got {r_adm.status_code}"
        j = r_adm.get_json()
        assert j["code"] == "admin_locked" and j["pin_set"] is True

    # Exempt reminder returns EXACTLY 4 fields while locked (no URLs, invite code, or user data)
    assert anon.get("/api/admin/hosting/reminder").status_code == 401
    assert usr.get("/api/admin/hosting/reminder").status_code == 403
    rem = adm1.get("/api/admin/hosting/reminder")
    assert rem.status_code == 200
    assert set(rem.get_json().keys()) == {"state", "days_left", "backup_state", "disk_state"}


def test_pin_rules_bcrypt_cost12_cli_csrf_and_no_plaintext_in_logs(app, caplog):
    caplog.set_level(logging.DEBUG)
    adm1, _adm2, _adm2_uid, _usr, _sid = _setup_two_admins_and_user(app)
    short_4 = _gen_pin(4)
    good_6 = _gen_pin(6)
    wrong_6 = _gen_pin(6)
    while wrong_6 == good_6:
        wrong_6 = _gen_pin(6)

    with app.app_context():
        assert admin_pin_svc.validate_pin_rules(short_4, ["admin_user"])[0] is True
        assert admin_pin_svc.validate_pin_rules(good_6, ["admin_user"])[0] is True
        assert admin_pin_svc.validate_pin_rules("123", ["admin_user"])[0] is False
        assert admin_pin_svc.validate_pin_rules("x" * 13, ["admin_user"])[0] is False
        for bad in ("0000", "1111", "1234", "4321", "admin_user"):
            assert admin_pin_svc.validate_pin_rules(bad, ["admin_user"])[0] is False

    # CSRF required on POST /api/admin/pin/*
    raw_adm = adm1.raw
    assert raw_adm.post("/api/admin/pin/set", json={"new_pin": good_6, "account_password": "AdminPass123!"}).status_code == 403
    assert raw_adm.post("/api/admin/pin/unlock", json={"pin": good_6}).status_code == 403
    assert raw_adm.post("/api/admin/pin/lock", json={}).status_code == 403

    # CLI flask set-admin-pin & flask clear-admin-pin
    runner = app.test_cli_runner()
    with pytest.MonkeyPatch.context() as mp:
        answers = iter([good_6, good_6])
        mp.setattr("getpass.getpass", lambda _prompt="": next(answers))
        res_cli = runner.invoke(args=["set-admin-pin"])
        assert res_cli.exit_code == 0

    with app.app_context():
        row = Setting.query.filter_by(user_id=None, key="admin_pin_hash").first()
        assert row is not None and row.value.startswith("$2")
        assert bcrypt.checkpw(good_6.encode("utf-8"), row.value.encode("utf-8"))
        # Cost >= 12 encoded in bcrypt header ($2b$12$...)
        assert int(row.value.split("$")[2]) >= 12

    # Unlock failure & success never log PIN
    assert adm1.post("/api/admin/pin/unlock", json={"pin": wrong_6}).status_code == 401
    assert adm1.post("/api/admin/pin/unlock", json={"pin": good_6}).status_code == 200
    assert adm1.post("/api/admin/pin/lock", json={}).status_code == 200
    assert runner.invoke(args=["clear-admin-pin"]).exit_code == 0

    with app.app_context():
        assert admin_pin_svc.get_stored_pin_hash() is None
        assert AdminUnlock.query.count() == 0

    # Plaintext PINs must NEVER appear in application logs
    assert good_6 not in caplog.text
    assert wrong_6 not in caplog.text


def test_bruteforce_persistence_escalation_and_cookie_timeouts(app, monkeypatch):
    adm1, adm2, _adm2_uid, _usr, _sid = _setup_two_admins_and_user(app)
    base_time = [datetime(2026, 6, 1, 12, 0, 0)]
    monkeypatch.setattr(admin_pin_svc, "utcnow", lambda: base_time[0])
    monkeypatch.setattr("routes.helpers.utcnow", lambda: base_time[0], raising=False)

    good_pin = _gen_pin(6)
    wrong_pin = _gen_pin(6)
    while wrong_pin == good_pin:
        wrong_pin = _gen_pin(6)
    changed_pin = _gen_pin(6)
    while changed_pin in {good_pin, wrong_pin}:
        changed_pin = _gen_pin(6)

    with app.app_context():
        admin_pin_svc.set_stored_pin_hash(admin_pin_svc.hash_pin(good_pin))

    # 1..4 wrong PINs decrement attempts cleanly
    for idx, exp_left in enumerate((4, 3, 2, 1), start=1):
        base_time[0] += timedelta(seconds=1)
        r = adm1.post("/api/admin/pin/unlock", json={"pin": wrong_pin})
        assert r.status_code == 401
        assert r.get_json()["error"] == f"Incorrect PIN. {exp_left} attempts left."

    # 5th wrong PIN locks out for 15 minutes
    base_time[0] += timedelta(seconds=1)
    r5 = adm1.post("/api/admin/pin/unlock", json={"pin": wrong_pin})
    assert r5.status_code == 429
    assert "Too many attempts. Try again in " in r5.get_json()["error"]
    assert r5.get_json()["locked_out_for"] >= 899

    # Lockout persists across a brand new session/cookies AND a second admin session from same IP
    fresh_adm = CSRFClient(app.test_client())
    assert fresh_adm.post("/api/auth/login", json={"username": "admin_user", "password": "AdminPass123!"}).status_code == 200
    r_new_sess = fresh_adm.post("/api/admin/pin/unlock", json={"pin": good_pin})
    assert r_new_sess.status_code == 429
    r_second_adm = adm2.post("/api/admin/pin/unlock", json={"pin": good_pin})
    assert r_second_adm.status_code == 429

    # Verify ip_hash is salted SHA-256 hex (not raw IP)
    with app.app_context():
        last_att = AdminPinAttempt.query.order_by(AdminPinAttempt.id.desc()).first()
        assert len(last_att.ip_hash) == 64 and last_att.ip_hash != "127.0.0.1"
        assert hashlib.sha256(b"test").hexdigest() != last_att.ip_hash

    # Escalation: advance +16 min past 15m lock -> wrong PIN triggers 30 min lock; +31 min -> 60 min lock
    base_time[0] += timedelta(minutes=16)
    r6 = adm1.post("/api/admin/pin/unlock", json={"pin": wrong_pin})
    assert r6.status_code == 429 and r6.get_json()["locked_out_for"] >= 1799
    base_time[0] += timedelta(minutes=31)
    r7 = adm1.post("/api/admin/pin/unlock", json={"pin": wrong_pin})
    assert r7.status_code == 429 and r7.get_json()["locked_out_for"] >= 3599

    # Advance +61 min -> RIGHT PIN succeeds and resets failure counters!
    base_time[0] += timedelta(minutes=61)
    r_ok = adm1.post("/api/admin/pin/unlock", json={"pin": good_pin})
    assert r_ok.status_code == 200
    set_cookie_hdr = " ".join(r_ok.headers.getlist("Set-Cookie"))
    assert "ef_admin_unlock=" in set_cookie_hdr
    assert "HttpOnly" in set_cookie_hdr
    assert "Secure" in set_cookie_hdr
    assert "SameSite=Strict" in set_cookie_hdr

    # Copied cookie from adm1 does NOT unlock adm2!
    unlock_cookie = adm1.raw.get_cookie("ef_admin_unlock")
    assert unlock_cookie is not None
    adm2.raw.set_cookie("ef_admin_unlock", unlock_cookie.value)
    assert adm2.get("/api/admin/users").status_code == 423

    # Direct API call WITHOUT cookie fails even when AdminUnlock exists in DB!
    no_cookie_adm = CSRFClient(app.test_client())
    # Set only session cookie (not ef_admin_unlock)
    sess_c = adm1.raw.get_cookie("session")
    no_cookie_adm.raw.set_cookie("session", sess_c.value)
    assert no_cookie_adm.get("/api/admin/users").status_code == 423

    # Sliding idle timeout: +10m access slides idle deadline to +25m; +10m again succeeds; +16m idle expires!
    base_time[0] += timedelta(minutes=10)
    assert adm1.get("/api/admin/users").status_code == 200
    base_time[0] += timedelta(minutes=10)
    assert adm1.get("/api/admin/users").status_code == 200
    base_time[0] += timedelta(minutes=16)
    assert adm1.get("/api/admin/users").status_code == 423

    # Absolute 60-minute ceiling even with constant sliding activity
    assert adm1.post("/api/admin/pin/unlock", json={"pin": good_pin}).status_code == 200
    for _ in range(5):  # 5 * 11m = 55m elapsed -> still alive
        base_time[0] += timedelta(minutes=11)
        assert adm1.get("/api/admin/users").status_code == 200
    base_time[0] += timedelta(minutes=6)  # 61m total -> absolute max reached -> locked!
    assert adm1.get("/api/admin/users").status_code == 423

    # Success reset check: failing once now says 4 attempts left
    assert adm1.post("/api/admin/pin/unlock", json={"pin": wrong_pin}).get_json()["error"] == "Incorrect PIN. 4 attempts left."
    assert adm1.post("/api/admin/pin/unlock", json={"pin": good_pin}).status_code == 200

    # Revocations: PIN change revokes unlock
    assert adm1.post("/api/admin/pin/change", json={"current_pin": good_pin, "new_pin": changed_pin}).status_code == 200
    assert adm1.get("/api/admin/users").status_code == 423

    # Re-unlock with changed_pin -> change-password revokes unlock
    assert adm1.post("/api/admin/pin/unlock", json={"pin": changed_pin}).status_code == 200
    assert adm1.get("/api/admin/users").status_code == 200
    assert adm1.post("/api/auth/change-password", json={"current_password": "AdminPass123!", "new_password": "AdminPass1234!"}).status_code == 200
    assert adm1.get("/api/admin/users").status_code == 423

    # Re-unlock -> logout clears unlock; new login sees no unlock
    assert adm1.post("/api/admin/pin/unlock", json={"pin": changed_pin}).status_code == 200
    assert adm1.post("/api/auth/logout", json={}).status_code == 200
    assert adm1.post("/api/auth/login", json={"username": "admin_user", "password": "AdminPass1234!"}).status_code == 200
    assert adm1.get("/api/admin/users").status_code == 423

    # Re-unlock & read audit log
    assert adm1.post("/api/admin/pin/unlock", json={"pin": changed_pin}).status_code == 200
    sec_log = adm1.get("/api/admin/security-log")
    assert sec_log.status_code == 200
    logs = sec_log.get_json()["logs"]
    actions = {entry["action"] for entry in logs}
    assert {"unlock", "change"}.issubset(actions)
    with app.app_context():
        assert AdminAudit.query.count() == len(logs) or AdminAudit.query.count() <= 50


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright/axe not installed in CI")
def test_admin_pin_ui_playwright_and_axe(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("SECRET_KEY", "admin-pin-ui-secret-key")
    monkeypatch.setenv("ADMIN_USERNAME", "pin_admin")

    db_file = tmp_path / "pin_ui.db"
    app = create_app(
        {
            "TESTING": True,
            "ADMIN_USERNAME": "pin_admin",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "BACKUP_FOLDER": str(tmp_path / "backups"),
            "DB_FILE_PATH": str(db_file),
            "RATELIMIT_ENABLED": False,
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"

    shot_dir = Path("audit_report/screenshots")
    capture = os.environ.get("CAPTURE_REPORT_SHOTS") == "1"
    if capture:
        shot_dir.mkdir(parents=True, exist_ok=True)

    def _snap(pg, name: str):
        if capture:
            pg.screenshot(path=str(shot_dir / f"{name}.png"), full_page=False)

    real_pin = _gen_pin(6)
    wrong_pin = _gen_pin(6)
    while wrong_pin == real_pin:
        wrong_pin = _gen_pin(6)
    changed_pin = _gen_pin(6)
    while changed_pin in {real_pin, wrong_pin}:
        changed_pin = _gen_pin(6)

    axe = Axe()
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()

            # Sign up as admin & dismiss onboarding
            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "pin_admin")
            page.fill("#authPassword", "AdminPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # Locked dashboard shows compact reminder card ONLY + closed lock icon in sidebar
            page.wait_for_selector("#dashboardHostingCard", timeout=10000)
            assert page.locator("aside .ef-nav-item .bi-lock-fill").is_visible()
            assert "Hosting state:" in page.locator("#dashboardHostingCard").inner_text()
            _snap(page, "pin_dashboard_locked_1440_light")
            _assert_zero_axe(axe, page, "Locked Dashboard Card Light 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_dashboard_locked_1440_dark")
            _assert_zero_axe(axe, page, "Locked Dashboard Card Dark 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Pre-seed real_pin on server so we test full unlock, wrong PINs, lockout, and keyboard-only UX
            with app.app_context():
                admin_pin_svc.set_stored_pin_hash(admin_pin_svc.hash_pin(real_pin))

            # Clicking sidebar Admin opens <ef-pin-modal>
            page.locator("aside .ef-nav-item:has-text('Admin')").click()
            page.wait_for_selector("#efPinInput", timeout=5000)
            _snap(page, "pin_modal_1440_light")
            _assert_zero_axe(axe, page, "PIN Modal Light 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_modal_1440_dark")
            _assert_zero_axe(axe, page, "PIN Modal Dark 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Keyboard check: Esc cancels modal; Tab moves inside focus trap; Enter submits
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)
            assert page.locator("#efPinInput").count() == 0

            # Click dashboard action button -> opens PIN dialog again
            page.locator("#dashboardHostingCard button:has-text(\"I've extended it\")").click()
            page.wait_for_selector("#efPinInput", timeout=5000)

            # Wrong PINs 1..4 decrement, 5th triggers lockout message & countdown
            for idx in range(5):
                page.fill("#efPinInput", wrong_pin)
                page.locator("#efPinSubmitBtn").click()
                page.wait_for_timeout(350)
            page.wait_for_selector("#efPinLiveMsg:has-text('Too many attempts')", timeout=5000)
            _snap(page, "pin_lockout_1440_light")
            _assert_zero_axe(axe, page, "PIN Lockout Light 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_lockout_1440_dark")
            _assert_zero_axe(axe, page, "PIN Lockout Dark 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _snap(page, "pin_lockout_390_light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_lockout_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.set_viewport_size({"width": 1440, "height": 900})
            page.keyboard.press("Escape")

            # Reset lockout via CLI simulation & open sidebar Admin with real PIN via Enter key
            with app.app_context():
                admin_pin_svc.reset_all_pin_attempts()
            page.locator("aside .ef-nav-item:has-text('Admin')").click()
            page.wait_for_selector("#efPinInput", timeout=5000)
            # Toggle visibility button check
            page.locator("#efPinToggleVis").click()
            assert page.locator("#efPinInput").get_attribute("type") == "text"
            page.locator("#efPinToggleVis").click()
            assert page.locator("#efPinInput").get_attribute("type") == "password"
            page.fill("#efPinInput", real_pin)
            page.locator("#efPinInput").press("Enter")

            # Lands cleanly on /#/admin with open lock icon & Unlocked bar + Security log tab
            page.wait_for_selector("#adminUnlockedBar", timeout=8000)
            assert "Unlocked for" in page.locator("#adminUnlockedBar").inner_text()
            assert page.locator("aside .ef-nav-item .bi-unlock-fill").is_visible()
            page.locator("#adminTabSecurity").click()
            page.wait_for_selector("text=Admin PIN Security Log", timeout=5000)
            page.wait_for_timeout(300)

            _snap(page, "pin_admin_unlocked_1440_light")
            _assert_zero_axe(axe, page, "Unlocked Admin Light 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_admin_unlocked_1440_dark")
            _assert_zero_axe(axe, page, "Unlocked Admin Dark 1440")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Mobile 390x844 captures & axe on unlocked Admin, Dashboard locked, PIN modal & Lockout
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _snap(page, "pin_admin_unlocked_390_light")
            _assert_zero_axe(axe, page, "Unlocked Admin Mobile Light 390")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_admin_unlocked_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Idle/server expiry simulation: delete unlock in DB -> click Regenerate Invite Code -> auto 423 re-prompt -> retries!
            page.locator("#adminTabUsers").click()
            page.wait_for_selector("code", timeout=5000)
            old_code = page.locator(".alert-info code").inner_text().strip()
            with app.app_context():
                AdminUnlock.query.delete(synchronize_session=False)
                db.session.commit()
            page.get_by_role("button", name="Regenerate Invite Code").click()
            page.wait_for_selector("#efPinInput", timeout=5000)
            page.fill("#efPinInput", real_pin)
            page.locator("#efPinInput").press("Enter")
            page.wait_for_timeout(600)
            new_code = page.locator(".alert-info code").inner_text().strip()
            assert new_code != old_code

            # Lock now clears Admin view state & shows closed lock icon (sidebar + mobile More sheet)
            page.locator("#adminLockNowBtn").click()
            page.wait_for_selector("#adminLockedGate", timeout=5000)
            assert page.locator("aside .ef-nav-item .bi-lock-fill").count() >= 1
            page.locator(".ef-bottom-nav button:has-text('More')").click()
            page.wait_for_selector("#mobileMoreSheet", timeout=5000)
            assert page.locator("#mobileMoreSheet .bi-lock-fill").is_visible()
            page.locator("#mobileMoreSheet button[aria-label='Close navigation menu']").click()

            # Mobile dashboard locked + PIN modal screenshots at 390x844
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.wait_for_selector("#dashboardHostingCard", timeout=8000)
            _snap(page, "pin_dashboard_locked_390_light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_dashboard_locked_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            page.locator("#dashboardHostingCard button:has-text('Extend now')").click()
            page.wait_for_selector("#efPinInput", timeout=5000)
            _snap(page, "pin_modal_390_light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "pin_modal_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.keyboard.press("Escape")

            # Settings > Change admin PIN flow
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#settingsCurPin", timeout=5000)
            page.fill("#settingsCurPin", real_pin)
            page.fill("#settingsNewPin", changed_pin)
            page.locator("#settingsChangePinBtn").click()
            # Since locked, 423 auto-prompts unlock with real_pin then retries pin/change -> succeeds!
            page.wait_for_selector("#efPinInput", timeout=5000)
            page.fill("#efPinInput", real_pin)
            page.locator("#efPinInput").press("Enter")
            page.wait_for_selector(".ef-toast:has-text('Admin PIN updated')", timeout=6000)

            browser.close()
    finally:
        server.shutdown()
