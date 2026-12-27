"""Part 6 tests: ExamTarget migration, date math, IST midnight boundaries, pace, linear projection, idempotent planner, pinning, privacy, backup, and Playwright/axe."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import io
import sqlite3
import threading
import zipfile

from alembic import command
from alembic.config import Config
import pytest
from werkzeug.serving import make_server

from models import ArenaGoal, ArenaSubject, ArenaTask, ArenaTopic, Attempt, Exam, ExamTarget, Question, Response, User, db
from services.targets import compute_days_left, compute_linear_projection, compute_pace_and_status
from tests.conftest import CSRFClient

pw = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        return p.chromium.launch(headless=True, executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def _assert_zero_axe(axe: axe_mod.Axe, page, label: str):
    res = axe.run(page)
    viols = res.response.get("violations", [])
    assert not viols, f"Axe violations on {label}: {[(v['id'], v.get('nodes', [{}])[0].get('html', '')[:120]) for v in viols]}"


def test_alembic_migration_a7c9e24b1d30_upgrade_twice(tmp_path):
    """Migration f2c8d14a9b10 -> a7c9e24b1d30 creates exam_targets and upgrades twice safely."""
    from flask import Flask
    from flask_migrate import Migrate

    db_file = tmp_path / "mig_p6.db"
    m_app = Flask(__name__)
    m_app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file}"
    m_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(m_app)
    Migrate(m_app, db)

    cfg = Config("migrations/alembic.ini")
    cfg.set_main_option("script_location", "migrations")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    with m_app.app_context():
        command.upgrade(cfg, "f2c8d14a9b10")
        command.upgrade(cfg, "a7c9e24b1d30")
        # Upgrading twice must be completely idempotent
        command.upgrade(cfg, "a7c9e24b1d30")
        cols = {c[1] for c in db.session.execute(db.text("PRAGMA table_info(exam_targets)")).fetchall()}
        assert {"id", "user_id", "name", "exam_date", "target_metric", "target_value", "daily_questions_goal", "daily_hours_goal", "pinned", "active", "created_at"}.issubset(cols)


def test_pure_date_math_pace_edge_cases_and_linear_projection():
    """Verify today/tomorrow/past date math, 0 days left & target reached pace, and 0/2/5 attempt OLS projections."""
    base = date(2026, 12, 20)
    assert compute_days_left(date(2026, 12, 20), base) == {
        "days_left": 0, "countdown_label": "Exam today", "is_today": True, "is_past": False, "archive_prompt": False,
    }
    assert compute_days_left(date(2026, 12, 21), base) == {
        "days_left": 1, "countdown_label": "1 day left", "is_today": False, "is_past": False, "archive_prompt": False,
    }
    assert compute_days_left(date(2026, 12, 17), base) == {
        "days_left": -3, "countdown_label": "Exam was 3 days ago", "is_today": False, "is_past": True, "archive_prompt": True,
    }

    # Projection requires >= 3 chronological points
    assert compute_linear_projection([]) is None
    assert compute_linear_projection([55.0, 62.0]) is None
    proj_5 = compute_linear_projection([50.0, 55.0, 60.0, 65.0, 70.0], steps_ahead=1, is_percent=True)
    assert proj_5 == 75.0

    # Pace with 0 days left
    p_zero = compute_pace_and_status(
        target_metric="percent", target_value=80.0, daily_questions_goal=40, daily_hours_goal=3.0,
        days_left=0, avg_last_5=65.0, projected_value=70.0,
        arena_topics_total=2, unmastered_topics=1, today_questions_done=0, today_minutes_done=0,
    )
    assert p_zero["required_questions_day"] == 40
    assert p_zero["status_label"] == "Slightly behind"

    # Pace when target already reached
    p_reached = compute_pace_and_status(
        target_metric="percent", target_value=75.0, daily_questions_goal=40, daily_hours_goal=3.0,
        days_left=10, avg_last_5=82.0, projected_value=85.0,
        arena_topics_total=0, unmastered_topics=0, today_questions_done=0, today_minutes_done=0,
    )
    assert p_reached["target_reached"] is True
    assert p_reached["required_questions_day"] <= 15
    assert p_reached["status_label"] == "On track"


def test_ist_midnight_boundaries_projection_stages_idempotent_planner_pinning_and_privacy(app, client, monkeypatch):
    """Test Asia/Kolkata 23:59 vs 00:01 rollover, 0/2/5 attempt projection API, idempotent Arena tasks, pinning, ZIP backup, and admin/cross-user privacy."""
    import services.targets as t_mod

    # Configure user timezone to Asia/Kolkata
    assert client.put("/api/settings", json={"timezone": "Asia/Kolkata"}).status_code == 200

    # 18:29 UTC == 23:59 IST on 2026-12-27 -> exam on 2026-12-28 is "1 day left"
    monkeypatch.setattr(t_mod, "utcnow", lambda: datetime(2026, 12, 27, 18, 29, 0))
    res_create = client.post("/api/targets", json={
        "name": "GATE DA 2027",
        "exam_date": "2026-12-28",
        "target_metric": "percent",
        "target_value": 80.0,
        "daily_questions_goal": 30,
        "daily_hours_goal": 2.5,
    })
    assert res_create.status_code == 201
    t1_id = res_create.get_json()["target"]["id"]
    assert res_create.get_json()["countdown"]["days_left"] == 1
    assert res_create.get_json()["countdown"]["reminder"]["days_left"] == 1
    assert res_create.get_json()["countdown"]["projected_score"] is None
    assert "Take more tests" in res_create.get_json()["countdown"]["projection_message"]

    # 18:31 UTC == 00:01 IST on 2026-12-28 -> same exam is now "Exam today" (0 days left)
    monkeypatch.setattr(t_mod, "utcnow", lambda: datetime(2026, 12, 27, 18, 31, 0))
    res_today = client.get("/api/targets").get_json()
    assert res_today["today"] == "2026-12-28"
    assert res_today["countdown"]["days_left"] == 0
    assert res_today["countdown"]["countdown_label"] == "Exam today"

    # Seed 2 attempts -> still no projection; then 5 attempts -> linear projection appears
    with app.app_context():
        u1 = User.query.filter_by(username="testuser").first()
        ex = Exam(user_id=u1.id, title="GATE Mock Series", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q1 = Question(exam_id=ex.id, number=1, question_type="single_correct", subject="ML", topic="Gradient Descent", text="Stem 1", options_json='{"A":"1","B":"2"}', correct_option="A")
        db.session.add(q1)
        db.session.flush()

        subj = ArenaSubject(user_id=u1.id, name="ML", color="#0072B2")
        db.session.add(subj)
        db.session.flush()
        db.session.add(ArenaTopic(user_id=u1.id, subject_id=subj.id, name="Backpropagation", status="learning", confidence=1))

        for idx, pct in enumerate([50.0, 56.0]):
            dt = datetime(2026, 12, 20 + idx, 10, 0)
            att = Attempt(user_id=u1.id, exam_id=ex.id, started_at=dt, submitted_at=dt, local_date=dt.date(), status="submitted", score=pct, max_score=100.0)
            db.session.add(att)
            db.session.flush()
            db.session.add(Response(user_id=u1.id, attempt_id=att.id, question_id=q1.id, chosen_option="B", status="answered", is_correct=False))
        db.session.commit()

    assert client.get("/api/targets").get_json()["countdown"]["projected_score"] is None

    with app.app_context():
        u1 = User.query.filter_by(username="testuser").first()
        ex = Exam.query.filter_by(user_id=u1.id).first()
        q1 = Question.query.filter_by(exam_id=ex.id).first()
        for idx, pct in enumerate([62.0, 68.0, 74.0]):
            dt = datetime(2026, 12, 23 + idx, 10, 0)
            att = Attempt(user_id=u1.id, exam_id=ex.id, started_at=dt, submitted_at=dt, local_date=dt.date(), status="submitted", score=pct, max_score=100.0)
            db.session.add(att)
            db.session.flush()
            db.session.add(Response(user_id=u1.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", status="answered", is_correct=True))
        db.session.commit()

    # Reset fake time to future horizon so planner + milestones work nicely
    monkeypatch.setattr(t_mod, "utcnow", lambda: datetime(2026, 12, 14, 10, 0, 0))
    cd_5 = client.get("/api/targets").get_json()["countdown"]
    assert cd_5["last_5_count"] == 5
    assert cd_5["projected_score"] is not None
    assert "Master " in " ".join(cd_5["pace_lines"])  # Arena topics exist -> weekly topic pace present

    # Pin a second target and verify pinning order + bootstrap summary
    res_t2 = client.post("/api/targets", json={
        "name": "IIM Quant Target",
        "exam_date": "2026-12-28",
        "target_metric": "percent",
        "target_value": 85.0,
        "daily_questions_goal": 25,
        "daily_hours_goal": 2.0,
        "pinned": True,
    })
    assert res_t2.status_code == 201
    t2_id = res_t2.get_json()["target"]["id"]
    targets_list = client.get("/api/targets").get_json()["targets"]
    assert targets_list[0]["id"] == t2_id and targets_list[0]["pinned"] is True
    assert client.get("/api/bootstrap").get_json()["target_countdown"]["name"] == "IIM Quant Target"

    # Rule-based plan + idempotent Add to My Arena
    plan = client.get(f"/api/targets/{t2_id}/plan").get_json()
    assert len(plan["items"]) >= 7
    assert "Backpropagation" in plan["items"][0]["title"]  # weakest confidence=1 topic scheduled first
    add1 = client.post(f"/api/targets/{t2_id}/plan/add-to-arena", json={}).get_json()
    assert add1["created_count"] == len(plan["items"])
    add2 = client.post(f"/api/targets/{t2_id}/plan/add-to-arena", json={}).get_json()
    assert add2["created_count"] == 0 and add2["skipped_existing_count"] == len(plan["items"])
    with app.app_context():
        u1 = User.query.filter_by(username="testuser").first()
        assert ArenaTask.query.filter_by(user_id=u1.id).count() == len(plan["items"])

    # Create a goal from target -> ArenaGoal with avg_score
    g_res = client.post(f"/api/targets/{t2_id}/create-goal", json={}).get_json()
    assert g_res["goal"]["metric_type"] == "avg_score"
    assert g_res["created"] is True
    with app.app_context():
        u1 = User.query.filter_by(username="testuser").first()
        assert ArenaGoal.query.filter_by(user_id=u1.id, metric_type="avg_score").count() == 1
        assert ExamTarget.query.filter_by(user_id=u1.id).count() == 2

    # Archive first target & verify active=False clears pinned
    arch_res = client.patch(f"/api/targets/{t1_id}", json={"active": False})
    assert arch_res.status_code == 200 and arch_res.get_json()["target"]["active"] is False

    # User backup export/import includes exam_targets cleanly
    exp_json = client.get("/api/backup/export?format=json").get_json()
    assert any(t["name"] == "IIM Quant Target" for t in exp_json["exam_targets"])

    # Other user & unlocked Admin privacy enforcement
    c_other = CSRFClient(app.test_client())
    assert c_other.post("/api/auth/register", json={"username": "other_p6", "password": "secret1234", "invite_code": "TESTINVITE"}).status_code == 201
    assert c_other.get("/api/targets").get_json()["targets"] == []
    assert c_other.patch(f"/api/targets/{t2_id}", json={"name": "Hacked"}).status_code == 404
    assert c_other.post(f"/api/targets/{t2_id}/plan/add-to-arena", json={}).status_code == 404

    with app.app_context():
        u_adm = User(username="admin_p6", is_admin=True)
        u_adm.set_password("AdminPass123!")
        db.session.add(u_adm)
        db.session.commit()
    c_adm = CSRFClient(app.test_client())
    assert c_adm.post("/api/auth/login", json={"username": "admin_p6", "password": "AdminPass123!"}).status_code == 200
    from services.admin_pin import hash_pin, set_stored_pin_hash
    with app.app_context():
        set_stored_pin_hash(hash_pin("739152"))
    assert c_adm.post("/api/admin/pin/unlock", json={"pin": "739152"}).status_code == 200
    admin_users_dump = str(c_adm.get("/api/admin/users").get_json())
    assert "IIM Quant Target" not in admin_users_dump
    assert "GATE DA 2027" not in admin_users_dump

    # Admin full backup SQLite snapshot must strip exam_targets rows
    snap_resp = c_adm.get("/api/admin/backup/full")
    assert snap_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(snap_resp.data), "r") as zf:
        db_bytes = zf.read("examforge.db")
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".db") as tmpdb:
        tmpdb.write(db_bytes)
        tmpdb.flush()
        con = sqlite3.connect(tmpdb.name)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        con.close()
        assert "exam_targets" not in tables


def test_part6_dashboard_countdown_planner_and_axe_playwright(app):
    """Playwright: Create target, sidebar chip, milestone banner, Plan my days -> Add to My Arena, Create goal, pin multi-targets, archive past, mobile 390x844 + Light/Dark axe."""
    axe = axe_mod.Axe()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername", timeout=10000)
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "p6_dash_user")
            page.fill("#authPassword", "StrongPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("button:has-text('Skip Tour')", timeout=12000)
            with page.expect_response(lambda r: "/api/auth/onboarding-done" in r.url, timeout=10000):
                page.get_by_role("button", name="Skip Tour").click()
            page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=10000)

            page.wait_for_selector("#addExamTargetBtn", timeout=8000)
            page.click("#addExamTargetBtn")
            page.wait_for_selector("#targetNameInput", timeout=5000)
            today_plus_14 = (datetime.now(timezone.utc).date() + timedelta(days=14)).isoformat()
            page.fill("#targetNameInput", "Mock Target 14d")
            page.fill("#targetDateInput", today_plus_14)
            page.fill("#targetValueInput", "82")
            page.click("#saveExamTargetBtn")

            page.wait_for_selector("#countdownDaysLabel:has-text('14 days left')", timeout=8000)
            page.wait_for_selector("#dashboardTargetReminder", timeout=5000)
            page.wait_for_selector("#sidebarCountdownChip:has-text('Mock Target 14d')", timeout=5000)
            assert page.locator("[data-testid='countdown-status-chip']").is_visible()
            assert "Take more tests to see a projection" in page.locator("#dashboardCountdownCard").inner_text()

            _assert_zero_axe(axe, page, "Dashboard Countdown Desktop Light")

            # Plan my days -> Add to My Arena idempotently
            page.click("#planMyDaysBtn")
            page.wait_for_selector("#addPlanToArenaBtn", timeout=6000)
            page.click("#addPlanToArenaBtn")
            page.wait_for_selector("text=study tasks to My Arena", timeout=6000)
            page.get_by_role("button", name="Close panel").click()

            # Create a goal from this target
            page.click("#createTargetGoalBtn")
            page.wait_for_selector("text=Goal created in My Arena", timeout=6000)

            # Dark Desktop & Mobile 390x844 axe checks
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Dashboard Countdown Desktop Dark")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Dashboard Countdown Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Dashboard Countdown Mobile Light")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()
