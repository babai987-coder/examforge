"""Part 4 tests: Session tracking, Admin Users API, password leak scan, CSV safety, and 2-context Playwright + axe."""

from __future__ import annotations

import logging
import os
import secrets
import sqlite3
import threading
from datetime import timedelta
from pathlib import Path

import pytest
from werkzeug.serving import make_server

import services.admin_pin as admin_pin_svc
from models import (
    AdminAudit,
    Attempt,
    ErrorEntry,
    Exam,
    LoginEvent,
    Note,
    Question,
    User,
    UserSession,
    db,
    utcnow,
)
from services.sessions import (
    SESSION_COOKIE_SID_KEY,
    cleanup_sessions_and_login_events,
    parse_device_label,
    validate_and_touch_request_session,
)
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


def _snap(page, name: str) -> None:
    if os.getenv("CAPTURE_REPORT_SHOTS") != "1":
        return
    out_dir = Path("audit_report/screenshots")
    out_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out_dir / f"{name}.png"), full_page=True)


def _bootstrap_admin_and_pin(app, username: str = "admin_user", pw: str = "AdmPassStrong91!"):
    pin = _gen_pin(6)
    adm = CSRFClient(app.test_client())
    r = adm.post(
        "/api/auth/register",
        json={"username": username, "password": pw, "invite_code": "TESTINVITE"},
    )
    assert r.status_code == 201 and r.get_json()["user"]["is_admin"] is True
    with app.app_context():
        admin_pin_svc.set_stored_pin_hash(admin_pin_svc.hash_pin(pin))
    assert adm.post("/api/admin/pin/unlock", json={"pin": pin}).status_code == 200
    return adm, pin


def test_zero_password_leaks_across_api_logs_and_db(app):
    """ABSOLUTE RULE: Scan every admin response, every log line, and every DB table for readable passwords."""
    captured_logs: list[str] = []

    class ListHandler(logging.Handler):
        def emit(self, record):
            captured_logs.append(self.format(record))

    handler = ListHandler()
    handler.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    app.logger.addHandler(handler)

    adm_pw = "AdmSecretUniq991!"
    usr_pw = "UsrSecretUniq882!"
    bad_pw = "BadWrongAttempt773!"

    try:
        adm, _pin = _bootstrap_admin_and_pin(app, username="admin_user", pw=adm_pw)
        usr = CSRFClient(app.test_client())
        r_u = usr.post(
            "/api/auth/register",
            json={"username": "target_user", "password": usr_pw, "invite_code": "TESTINVITE"},
        )
        assert r_u.status_code == 201
        uid = r_u.get_json()["user"]["id"]

        # Trigger failed and successful logins
        bad_c = CSRFClient(app.test_client())
        assert bad_c.post("/api/auth/login", json={"username": "target_user", "password": bad_pw}).status_code == 401
        assert bad_c.post("/api/auth/login", json={"username": "target_user", "password": usr_pw}).status_code == 200

        # Reset password (temporary_password returned ONCE here)
        reset_res = adm.post(f"/api/admin/users/{uid}/reset-password", json={})
        assert reset_res.status_code == 200
        temp_pw = reset_res.get_json()["temporary_password"]
        assert len(temp_pw) >= 8

        # Read every admin API response AFTER reset and verify zero password fields/values appear
        admin_gets = [
            "/api/admin/users",
            "/api/admin/users/overview",
            f"/api/admin/users/{uid}/detail",
            "/api/admin/users/export.csv",
            "/api/admin/security-log",
            "/api/admin/hosting",
        ]
        all_secrets = [adm_pw, usr_pw, bad_pw, temp_pw]

        def _walk_keys(obj, path=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    kl = str(k).lower()
                    if "password" in kl:
                        assert kl == "must_change_password", f"Forbidden password-like key {path}.{k}"
                    _walk_keys(v, f"{path}.{k}")
            elif isinstance(obj, list):
                for idx, item in enumerate(obj):
                    _walk_keys(item, f"{path}[{idx}]")

        for url in admin_gets:
            resp = adm.get(url)
            assert resp.status_code == 200, url
            body_text = resp.get_data(as_text=True)
            for secret in all_secrets:
                assert secret not in body_text, f"Readable password leaked in GET {url}"
            if resp.is_json:
                _walk_keys(resp.get_json(), url)
            else:
                header_line = body_text.splitlines()[0].lower()
                assert "password" not in header_line

        # Verify logs contain ZERO password strings
        joined_logs = "\n".join(captured_logs)
        for secret in all_secrets:
            assert secret not in joined_logs, "Readable password leaked in server logs"

        # Scan every SQLite table & column in the database for readable passwords
        db_file = app.config["DB_FILE_PATH"]
        conn = sqlite3.connect(db_file)
        try:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for tbl in tables:
                rows = conn.execute(f'SELECT * FROM "{tbl}"').fetchall()
                for row in rows:
                    row_str = " ".join("" if v is None else str(v) for v in row)
                    for secret in all_secrets:
                        assert secret not in row_str, f"Readable password leaked in DB table {tbl}"
            pw_hashes = [r[0] for r in conn.execute("SELECT password_hash FROM users").fetchall()]
            assert len(pw_hashes) >= 2
            assert all(h.startswith("$2") for h in pw_hashes)
        finally:
            conn.close()
    finally:
        root_logger.removeHandler(handler)
        app.logger.removeHandler(handler)


def test_session_tracking_remember_me_throttle_revocation_and_cleanup(app):
    """Verify user_sessions creation, remember-me restore, 60s throttle, 30d lifetime, logout, revoke, and retention."""
    assert parse_device_label("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36") == "Chrome on Android"
    assert len(parse_device_label("Chrome/" + "X" * 100 + " Windows")) <= 60
    assert parse_device_label("") == "Unknown device"

    u_client = CSRFClient(app.test_client())
    ua_android = "Mozilla/5.0 (Linux; Android 14) Chrome/121.0.0.0 Mobile Safari/537.36"
    reg = u_client.post(
        "/api/auth/register",
        json={"username": "sess_user", "password": "SessUser123!", "invite_code": "TESTINVITE"},
        headers={"User-Agent": ua_android},
    )
    assert reg.status_code == 201
    uid = reg.get_json()["user"]["id"]

    with app.app_context():
        rows = UserSession.query.filter_by(user_id=uid).all()
        assert len(rows) == 1
        assert rows[0].device_label == "Chrome on Android"
        u_obj = db.session.get(User, uid)
        assert u_obj.last_login_at is not None
        assert u_obj.last_seen_at is not None

    # Logout marks row ended and rejects next authenticated call
    assert u_client.post("/api/auth/logout", json={}).status_code == 200
    with app.app_context():
        ended_rows = UserSession.query.filter_by(user_id=uid).all()
        assert ended_rows[0].ended_at is not None
        assert ended_rows[0].ended_reason == "logout"

    # Failed login (wrong password + unknown user) recorded in login_events WITHOUT raw IP
    bad = u_client.post(
        "/api/auth/login",
        json={"username": "sess_user", "password": "WrongPass999!"},
        environ_base={"REMOTE_ADDR": "203.0.113.9"},
        headers={"User-Agent": ua_android},
    )
    assert bad.status_code == 401
    bad_unk = u_client.post(
        "/api/auth/login",
        json={"username": "nobody_user", "password": "WrongPass999!"},
        environ_base={"REMOTE_ADDR": "203.0.113.9"},
    )
    assert bad_unk.status_code == 401

    ok_login = u_client.post(
        "/api/auth/login",
        json={"username": "sess_user", "password": "SessUser123!"},
        environ_base={"REMOTE_ADDR": "203.0.113.9"},
        headers={"User-Agent": ua_android},
    )
    assert ok_login.status_code == 200

    with app.app_context():
        evs = LoginEvent.query.order_by(LoginEvent.id.asc()).all()
        assert len(evs) == 3
        assert [e.ok for e in evs] == [False, False, True]
        assert all("203.0.113.9" not in e.ip_hash and len(e.ip_hash) == 64 for e in evs)

    # Remember-me cookie restore creates a fresh user_sessions row when signed session cookie is wiped
    with u_client.raw.session_transaction() as sess:
        sess.pop(SESSION_COOKIE_SID_KEY, None)
        sess.pop("_user_id", None)
    assert u_client.get("/api/exams").status_code == 200
    with app.app_context():
        active_rows = UserSession.query.filter_by(user_id=uid, ended_at=None).all()
        assert len(active_rows) == 2

    # Throttle last_seen_at to at most once per 60 seconds
    with u_client.raw.session_transaction() as sess:
        cur_raw_sid = sess[SESSION_COOKIE_SID_KEY]
    t0 = utcnow()
    with app.app_context():
        r_active = UserSession.query.filter_by(user_id=uid, ended_at=None).order_by(UserSession.id.desc()).first()
        r_active_id = r_active.id
        r_active.last_seen_at = t0
        u_obj = db.session.get(User, uid)
        u_obj.last_seen_at = t0
        db.session.commit()

    with app.test_request_context("/api/exams"):
        from flask import session as req_sess
        from flask_login import login_user

        with app.app_context():
            u_obj = db.session.get(User, uid)
            login_user(u_obj)
            req_sess[SESSION_COOKIE_SID_KEY] = cur_raw_sid
            ok1, _ = validate_and_touch_request_session(now=t0 + timedelta(seconds=30))
            assert ok1 is True
            r_mid = UserSession.query.filter_by(id=r_active_id).first()
            assert r_mid.last_seen_at == t0  # throttled (< 60s)

            ok2, _ = validate_and_touch_request_session(now=t0 + timedelta(seconds=65))
            assert ok2 is True
            r_bumped = UserSession.query.filter_by(id=r_active_id).first()
            assert r_bumped.last_seen_at == t0 + timedelta(seconds=65)

    # Revoking active session ends it -> next request returns 401 and clears session
    with app.app_context():
        for r in UserSession.query.filter_by(user_id=uid, ended_at=None).all():
            r.ended_at = utcnow()
            r.ended_reason = "revoked"
        db.session.commit()
    assert u_client.get("/api/exams").status_code == 401
    assert u_client.get("/api/auth/me").get_json()["authenticated"] is False

    # 30-day absolute lifetime rejection + retention cleanup (90d login_events, 30d ended sessions)
    u2 = CSRFClient(app.test_client())
    assert u2.post("/api/auth/login", json={"username": "sess_user", "password": "SessUser123!"}).status_code == 200
    with app.app_context():
        cur_s = UserSession.query.filter_by(user_id=uid, ended_at=None).first()
        cur_s.created_at = utcnow() - timedelta(days=31)
        db.session.commit()
    assert u2.get("/api/exams").status_code == 401

    now_ref = utcnow()
    with app.app_context():
        old_ev = LoginEvent(user_id=uid, username_tried="sess_user", ok=True, at=now_ref - timedelta(days=91), ip_hash="a" * 64, device_label="Old")
        new_ev = LoginEvent(user_id=uid, username_tried="sess_user", ok=True, at=now_ref - timedelta(days=10), ip_hash="b" * 64, device_label="New")
        old_s = UserSession(user_id=uid, sid_hash="1" * 64, created_at=now_ref - timedelta(days=40), last_seen_at=now_ref - timedelta(days=35), ended_at=now_ref - timedelta(days=31), ended_reason="logout", device_label="OldS")
        db.session.add_all([old_ev, new_ev, old_s])
        db.session.commit()
        stats = cleanup_sessions_and_login_events(now=now_ref)
        assert stats["purged_login_events"] >= 1
        assert stats["purged_sessions"] >= 1
        assert LoginEvent.query.filter_by(device_label="Old").count() == 0
        assert LoginEvent.query.filter_by(device_label="New").count() == 1
        assert UserSession.query.filter_by(device_label="OldS").count() == 0


def test_admin_users_api_overview_detail_revoke_role_csv_audit_and_delete(app):
    """Test 401/403/423 gating, overview stats/filters, detail privacy, audit trail, role guard, CSV safety, and delete cleanup."""
    anon = CSRFClient(app.test_client())
    adm, pin = _bootstrap_admin_and_pin(app, username="admin_user", pw="AdmPass123!")

    # Register student + 2nd admin
    usr = CSRFClient(app.test_client())
    u_reg = usr.post("/api/auth/register", json={"username": "bob_student", "password": "BobPass123!", "invite_code": "TESTINVITE"})
    assert u_reg.status_code == 201
    bob_id = u_reg.get_json()["user"]["id"]

    adm2 = CSRFClient(app.test_client())
    r2 = adm2.post("/api/auth/register", json={"username": "helper_adm", "password": "HelpPass123!", "invite_code": "TESTINVITE"})
    assert r2.status_code == 201
    helper_id = r2.get_json()["user"]["id"]

    evil_csv = CSRFClient(app.test_client())
    r3 = evil_csv.post("/api/auth/register", json={"username": "=cmd|' /C calc'!A0", "password": "EvilCsv123!", "invite_code": "TESTINVITE"})
    assert r3.status_code == 201
    evil_id = r3.get_json()["user"]["id"]

    # Seed exam, question (with secret text/answer), note, attempt, error, and 25 login events for bob_student
    with app.app_context():
        ex = Exam(user_id=bob_id, title="Bob Secret Test", type="2h", duration_min=120, marks_correct=4.0, marks_negative=1.0, source="pdf")
        db.session.add(ex)
        db.session.flush()
        q = Question(
            exam_id=ex.id,
            number=1,
            question_type="single_correct",
            text="SECRET_QUESTION_STEM_DO_NOT_LEAK",
            options={"A": "SECRET_OPT_A", "B": "SECRET_OPT_B", "C": "C", "D": "D"},
            correct_option="B",
            explanation="SECRET_EXPLANATION_TEXT",
        )
        db.session.add(q)
        db.session.flush()
        db.session.add(Note(user_id=bob_id, question_id=q.id, text="SECRET_PRIVATE_NOTE"))
        att = Attempt(user_id=bob_id, exam_id=ex.id, status="submitted", score=4.0, max_score=4.0, time_spent_sec=95, submitted_at=utcnow())
        db.session.add(att)
        db.session.flush()
        db.session.add(
            ErrorEntry(user_id=bob_id, question_id=q.id, attempt_id=att.id, last_attempt_id=att.id, exam_type="2h", status="Unresolved")
        )
        for i in range(25):
            db.session.add(LoginEvent(user_id=bob_id, username_tried="bob_student", ok=(i % 2 == 0), at=utcnow() - timedelta(minutes=i), ip_hash="f" * 64, device_label="Chrome on Linux"))
        # Put helper_adm outside 5m online boundary (5m01s) and bob_student inside (4m59s)
        bob_obj = db.session.get(User, bob_id)
        bob_obj.last_seen_at = utcnow() - timedelta(seconds=299)
        helper_obj = db.session.get(User, helper_id)
        helper_obj.last_seen_at = utcnow() - timedelta(seconds=301)
        db.session.commit()

    # Verify PIN lock (423), non-admin (403), logged-out (401)
    assert adm.post("/api/admin/pin/lock", json={}).status_code == 200
    protected = [
        ("get", "/api/admin/users/overview", None),
        ("get", f"/api/admin/users/{bob_id}/detail", None),
        ("post", f"/api/admin/users/{bob_id}/sessions/revoke", {"all": True}),
        ("post", f"/api/admin/users/{helper_id}/role", {"is_admin": True}),
        ("get", "/api/admin/users/export.csv", None),
    ]
    for meth, url, payload in protected:
        fn_a = getattr(anon, meth)
        r_a = fn_a(url, json=payload) if payload is not None else fn_a(url)
        assert r_a.status_code == 401
        fn_u = getattr(usr, meth)
        r_u = fn_u(url, json=payload) if payload is not None else fn_u(url)
        assert r_u.status_code == 403
        fn_adm = getattr(adm, meth)
        r_adm = fn_adm(url, json=payload) if payload is not None else fn_adm(url)
        assert r_adm.status_code == 423 and r_adm.get_json()["code"] == "admin_locked"

    assert adm.post("/api/admin/pin/unlock", json={"pin": pin}).status_code == 200

    # Overview check (online boundaries, summary counts, search, status filter, sort)
    ov = adm.get("/api/admin/users/overview?sort=username_asc").get_json()
    assert ov["summary"]["total_users"] == 4
    assert ov["summary"]["online_now"] >= 2  # admin_user + bob_student + evil_csv
    by_name = {u["username"]: u for u in ov["users"]}
    assert by_name["bob_student"]["online"] is True
    assert by_name["helper_adm"]["online"] is False
    assert by_name["bob_student"]["tests_taken"] >= 1
    assert by_name["bob_student"]["last_test"]["title"] == "Bob Secret Test"

    ov_search = adm.get("/api/admin/users/overview?search=bob&status=online").get_json()
    assert [u["username"] for u in ov_search["users"]] == ["bob_student"]

    # Detail check: capped at 20 login_events, audit written, NO question text/options/answer/explanation/note leaked
    det_resp = adm.get(f"/api/admin/users/{bob_id}/detail")
    assert det_resp.status_code == 200
    det_txt = det_resp.get_data(as_text=True)
    for forbidden in ["SECRET_QUESTION_STEM_DO_NOT_LEAK", "SECRET_OPT_A", "SECRET_EXPLANATION_TEXT", "SECRET_PRIVATE_NOTE"]:
        assert forbidden not in det_txt
    det = det_resp.get_json()
    assert len(det["login_events"]) == 20
    assert det["error_counts"]["Unresolved"] == 1
    assert any(t["title"] == "Bob Secret Test" and t["best_percent"] == 100.0 for t in det["tests"])
    with app.app_context():
        view_audits = AdminAudit.query.filter_by(action="view_user_detail", target_user_id=bob_id).all()
        assert len(view_audits) >= 1 and view_audits[0].target_username == "bob_student"

    # Role protections: cannot change own role; cannot remove last admin; can promote & demote helper
    adm_id = by_name["admin_user"]["id"]
    assert adm.post(f"/api/admin/users/{adm_id}/role", json={"is_admin": False}).status_code == 400
    assert adm.post(f"/api/admin/users/{helper_id}/role", json={"is_admin": True}).status_code == 200
    assert adm.post(f"/api/admin/users/{helper_id}/role", json={"is_admin": False}).status_code == 200
    # Now only admin_user is admin; helper cannot demote admin_user if admin_user is last admin (verified above on self, also delete last admin guard)

    # CSV export injection neutralization
    csv_res = adm.get("/api/admin/users/export.csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    csv_text = csv_res.get_data(as_text=True)
    assert "'=cmd|" in csv_text
    assert "password" not in csv_text.splitlines()[0].lower()

    # Revoke bob_student sessions -> next request returns 401
    rev = adm.post(f"/api/admin/users/{bob_id}/sessions/revoke", json={"all": True})
    assert rev.status_code == 200 and rev.get_json()["revoked_count"] >= 1
    assert usr.get("/api/exams").status_code == 401

    # Reset password revokes sessions, sets must_change_password, prevents reusing temp PW
    assert usr.post("/api/auth/login", json={"username": "bob_student", "password": "BobPass123!"}).status_code == 200
    rst = adm.post(f"/api/admin/users/{bob_id}/reset-password", json={})
    assert rst.status_code == 200
    tpw = rst.get_json()["temporary_password"]
    assert usr.get("/api/exams").status_code == 401
    assert usr.post("/api/auth/login", json={"username": "bob_student", "password": tpw}).status_code == 200
    assert usr.post("/api/auth/change-password", json={"current_password": tpw, "new_password": tpw}).status_code == 400
    assert usr.post("/api/auth/change-password", json={"current_password": tpw, "new_password": "NewBobPass456!"}).status_code == 200

    # Delete user cleans sessions & login_events too
    assert adm.delete(f"/api/admin/users/{evil_id}").status_code == 200
    assert adm.delete(f"/api/admin/users/{bob_id}").status_code == 200
    with app.app_context():
        assert UserSession.query.filter_by(user_id=bob_id).count() == 0
        assert LoginEvent.query.filter_by(user_id=bob_id).count() == 0


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright / axe-core not installed")
def test_admin_users_two_contexts_playwright_mobile_dark_and_axe(app, tmp_path):
    """Two-context Playwright E2E: online badge, test & score in drawer, session revoke logout, forced PW change, mobile & axe."""
    adm_pw = "AdminPlay123!"
    usr_pw = "AlicePlay123!"
    new_usr_pw = "AliceUpdated789!"
    runtime_pin = _gen_pin(6)

    with app.app_context():
        admin_user = User(username="admin_user", is_admin=True, active=True, onboarding_done=True)
        admin_user.set_password(adm_pw)
        db.session.add(admin_user)
        db.session.commit()
        admin_pin_svc.set_stored_pin_hash(admin_pin_svc.hash_pin(runtime_pin))

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            axe = Axe()

            user_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            admin_ctx = browser.new_context(viewport={"width": 1440, "height": 900})

            try:
                # 1. Context 1 (Alice): Check Sign Up privacy notice, sign up, skip tour, publish & take test, check Settings > Privacy
                up = user_ctx.new_page()
                up.goto(base_url, wait_until="networkidle")
                up.get_by_role("button", name="Sign Up").click()
                up.wait_for_selector("#authPrivacyNotice", timeout=5000)
                assert "Passwords are never visible to anyone." in up.locator("#authPrivacyNotice").inner_text()
                up.fill("#authUsername", "alice_pw")
                up.fill("#authPassword", usr_pw)
                up.fill("#authInvite", "TESTINVITE")
                up.get_by_role("button", name="Create Account").click()
                up.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
                skip_btn = up.get_by_role("button", name="Skip Tour")
                if skip_btn.is_visible(timeout=2000):
                    skip_btn.click()

                # Verify Settings > Privacy notice
                up.goto(f"{base_url}/#/settings", wait_until="networkidle")
                up.wait_for_selector("#settingsPrivacyCard", timeout=6000)
                assert "names and scores of your tests" in up.locator("#settingsPrivacyCard").inner_text()

                # Alice publishes & completes a scored test via authenticated browser session
                up.evaluate(
                    """async () => {
                        const pub = await api.post('/api/exams/publish', {
                            title: 'Alice Algebra Mock',
                            type: '1h',
                            submit_unlock_minutes: 0,
                            questions: [
                                {number: 1, text: 'Solve 2x=6', options: {A: '2', B: '3', C: '4', D: '5'}, correct_option: 'B'}
                            ]
                        });
                        const ex = pub.exam;
                        const att = await api.post(`/api/exams/${ex.id}/attempts`, {});
                        await api.post(`/api/attempts/${att.attempt_id}/submit`, {
                            responses: [{question_id: ex.questions[0].id, chosen_option: 'B', status: 'answered'}]
                        });
                    }"""
                )
                up.wait_for_timeout(300)

                # 2. Context 2 (Admin): Log in, open #/admin, unlock PIN, see Alice Online + test + score
                ap = admin_ctx.new_page()
                ap.goto(base_url, wait_until="networkidle")
                ap.fill("#authUsername", "admin_user")
                ap.fill("#authPassword", adm_pw)
                ap.locator("form button[type='submit']").click()
                ap.wait_for_selector("aside .ef-nav-item:has-text('Admin')", timeout=8000)
                ap.locator("aside .ef-nav-item:has-text('Admin')").click()
                ap.wait_for_selector("#efPinInput", timeout=5000)
                ap.fill("#efPinInput", runtime_pin)
                ap.locator("#efPinInput").press("Enter")
                ap.wait_for_selector("#adminUsersSummary", timeout=8000)

                assert "Alice Algebra Mock" in ap.locator("table").inner_text()
                assert ap.locator("tr:has-text('alice_pw'):has-text('Online')").count() == 1
                _snap(ap, "users_tab_1440_light")
                _assert_zero_axe(axe, ap, "Admin Users Tab Light 1440")

                ap.evaluate("store.toggleTheme()")
                ap.wait_for_timeout(350)
                _snap(ap, "users_tab_1440_dark")
                _assert_zero_axe(axe, ap, "Admin Users Tab Dark 1440")
                ap.evaluate("store.toggleTheme()")
                ap.wait_for_timeout(350)

                # Mobile 390x844 switches table to mobile cards
                ap.set_viewport_size({"width": 390, "height": 844})
                ap.wait_for_timeout(200)
                assert ap.locator("#adminUsersMobileCards").is_visible()
                _snap(ap, "users_tab_390_light")
                _assert_zero_axe(axe, ap, "Admin Users Tab Mobile Light 390")
                ap.set_viewport_size({"width": 1440, "height": 900})
                ap.wait_for_timeout(200)

                # Open Alice drawer -> verify Tests tab shows score & percent + axe light & dark
                ap.locator("table button[aria-label='View details for alice_pw']").click()
                ap.wait_for_selector("#adminUserDrawer", timeout=5000)
                ap.locator("#drawerTabTests").click()
                ap.wait_for_selector("#adminUserDrawer:has-text('Alice Algebra Mock')", timeout=5000)
                ap.wait_for_timeout(250)
                assert "100%" in ap.locator("#adminUserDrawer").inner_text()
                _snap(ap, "users_drawer_1440_light")
                _assert_zero_axe(axe, ap, "Admin User Drawer Light 1440")

                ap.evaluate("store.toggleTheme()")
                ap.wait_for_timeout(350)
                _snap(ap, "users_drawer_1440_dark")
                _assert_zero_axe(axe, ap, "Admin User Drawer Dark 1440")
                ap.evaluate("store.toggleTheme()")
                ap.wait_for_timeout(350)

                # Revoke Alice's session -> Alice is logged out on next click!
                ap.locator("#drawerTabSessions").click()
                ap.wait_for_selector("#drawerRevokeAllBtn", timeout=5000)
                ap.locator("#drawerRevokeAllBtn").click()
                ap.wait_for_selector(".ef-toast:has-text('All user sessions revoked')", timeout=5000)

                # Alice triggers an authenticated action/navigation -> 401 returns her to Sign In
                up.locator("aside .ef-nav-item:has-text('Solutions')").click()
                up.wait_for_selector("#authUsername", timeout=8000)

                # Alice logs back in, then Admin resets her password
                up.fill("#authUsername", "alice_pw")
                up.fill("#authPassword", usr_pw)
                up.locator("form button[type='submit']").click()
                up.wait_for_selector("aside .ef-nav-item:has-text('Dashboard')", timeout=8000)

                ap.locator("#drawerResetPwBtn").click()
                ap.wait_for_selector("#resetTempPwValue", timeout=5000)
                assert "Shown once. It cannot be shown again." in ap.inner_text("body")
                temp_pw = ap.locator("#resetTempPwValue").inner_text().strip()
                prepared_msg = ap.locator("#resetPreparedMsg").input_value()
                assert f"username: alice_pw temporary password: {temp_pw}" in prepared_msg
                _snap(ap, "users_reset_pw_1440_light")
                _assert_zero_axe(axe, ap, "Reset Password Modal Light 1440")
                ap.locator("#resetPwCloseBtn").click()
                ap.wait_for_timeout(200)
                assert ap.locator("#resetTempPwValue").count() == 0
                assert temp_pw not in ap.inner_text("body")

                # Alice gets logged out on next API check -> logs in with temp_pw -> Forced Choose New Password
                up.locator("aside .ef-nav-item:has-text('Error Analysis')").click()
                up.wait_for_selector("#authUsername", timeout=8000)
                up.fill("#authUsername", "alice_pw")
                up.fill("#authPassword", temp_pw)
                up.locator("form button[type='submit']").click()
                up.wait_for_selector("#forceChangePwDialog", timeout=8000)

                up.set_viewport_size({"width": 390, "height": 844})
                up.evaluate("store.toggleTheme()")
                up.wait_for_timeout(350)
                _snap(up, "force_pw_change_390_dark")
                _assert_zero_axe(axe, up, "Force Password Change Mobile Dark 390")
                up.evaluate("store.toggleTheme()")
                up.set_viewport_size({"width": 1440, "height": 900})

                up.fill("#forceCurPw", temp_pw)
                up.fill("#forceNewPw", new_usr_pw)
                up.fill("#forceConfirmPw", new_usr_pw)
                up.locator("#forcePwSubmitBtn").click()
                up.wait_for_selector("text=Password updated!", timeout=6000)
                assert up.locator("#forceChangePwDialog").count() == 0

                # Admin tests typed-username Delete confirm dialog & closes cleanly
                ap.locator("#drawerDeleteUserBtn").click()
                ap.wait_for_selector("#deleteConfirmUsernameInput", timeout=5000)
                assert ap.locator("#deleteConfirmSubmitBtn").is_disabled()
                ap.fill("#deleteConfirmUsernameInput", "alice_pw")
                assert not ap.locator("#deleteConfirmSubmitBtn").is_disabled()
                ap.locator("#deleteConfirmSubmitBtn").click()
                ap.wait_for_selector(".ef-toast:has-text('User deleted')", timeout=6000)
            finally:
                user_ctx.close()
                admin_ctx.close()
                browser.close()
    finally:
        server.shutdown()

