"""Part 3 Playwright & Axe-Core E2E Tests for My Arena UI (Today, Subjects/Topics, Week, Offline Sync, Mobile 390x844)."""

from __future__ import annotations

import os
import threading
from datetime import datetime, timedelta, timezone

import pytest
from werkzeug.serving import make_server

from models import ArenaTask, Attempt, Exam, Question, Response, User, db

pw = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str):
    res = axe.run(page)
    violations = res.response.get("violations", [])
    assert not violations, f"Axe violations on {label}: {[(v.get('id'), v.get('nodes', [{}])[0].get('html'), v.get('nodes', [{}])[0].get('failureSummary')) for v in violations]}"


def _register_and_login(page, base_url: str, username: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.fill("#authUsername", username)
    page.fill("#authPassword", "ArenaPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=12000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_arena_part3_today_subjects_week_offline_mobile_privacy_and_axe(app):
    """Verify sidebar/mobile nav, Today smart tasks/reorder/timer/carry-over/routines, Subjects import, Week heatmap, offline sync, privacy & axe Light/Dark."""
    axe = axe_mod.Axe()

    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()

            requested_urls: list[str] = []
            page.on("request", lambda req: requested_urls.append(req.url))

            _register_and_login(page, base_url, "arena_ui_student")

            # ArenaView.js is lazy-loaded (not loaded on Dashboard)
            assert not any("ArenaView.js" in u for u in requested_urls)

            # Dashboard shows My Arena quick card without loading ArenaView.js yet
            page.wait_for_selector("#dashboardArenaCard", timeout=8000)
            assert "My Arena" in page.locator("#dashboardArenaCard").inner_text()
            _assert_zero_axe(axe, page, "Dashboard with My Arena card Light")

            # Sidebar ordering: My Arena after Error Analysis
            nav_items = [t.strip() for t in page.locator("aside .ef-nav-item").all_inner_texts()]
            assert nav_items.index("My Arena") > nav_items.index("Error Analysis")

            # Navigate to My Arena via Dashboard card button
            page.locator("#dashboardArenaCard a:has-text('Open My Arena')").click()
            page.wait_for_selector("#arenaQuickTask", timeout=10000)
            assert any("ArenaView.js" in u for u in requested_urls)

            # Seed exam + yesterday task for Import-from-tests and Carry-over
            with app.app_context():
                u = User.query.filter_by(username="arena_ui_student").first()
                yesterday = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
                db.session.add(ArenaTask(user_id=u.id, title="Yesterday leftover task", date=yesterday, status="todo"))
                ex = Exam(user_id=u.id, title="Optics Quiz", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()
                q = Question(
                    exam_id=ex.id,
                    number=1,
                    text="Refraction index?",
                    options_json='{"A":"n","B":"k"}',
                    correct_option="A",
                    subject="Physics",
                    topic="Ray Optics",
                )
                db.session.add(q)
                db.session.flush()
                att = Attempt(user_id=u.id, exam_id=ex.id, status="submitted", score=4.0, max_score=4.0)
                db.session.add(att)
                db.session.flush()
                db.session.add(Response(user_id=u.id, attempt_id=att.id, question_id=q.id, chosen_option="A", status="answered", is_correct=True))
                db.session.commit()

            # Switch to Subjects -> Import from My Tests
            page.get_by_role("tab", name="Subjects").click()
            page.wait_for_selector("#arenaImportTestsBtn", timeout=5000)
            page.click("#arenaImportTestsBtn")
            page.wait_for_selector("h3:has-text('Physics')", timeout=8000)
            assert "100% test accuracy" in page.locator("#arenaRoot").inner_text()
            page.mouse.move(0, 0)
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Subjects 1440 Light")

            # Back to Today -> Carry over yesterday + Smart-parse quick task + Timer + Reorder + Routine
            page.get_by_role("tab", name="Today").click()
            page.wait_for_selector("#arenaCarryOverBtn", timeout=8000)
            page.click("#arenaCarryOverBtn")
            page.wait_for_selector("text=Yesterday leftover task", timeout=8000)
            assert "Carried x1" in page.locator("#arenaTaskList").inner_text()

            page.fill("#arenaQuickTask", "Solve lenses #Physics 45m !high")
            page.click("#arenaAddTaskBtn")
            page.wait_for_selector("text=Solve lenses", timeout=8000)
            assert "Est 45m" in page.locator("#arenaTaskList").inner_text()
            assert "High" in page.locator("#arenaTaskList").inner_text()
            assert "left today" in page.locator("#arenaRoot").inner_text()

            # Progressive disclosure for task metadata
            page.get_by_role("button", name="More options (subject, time, priority)").click()
            page.wait_for_selector("#arenaTaskSubj", timeout=3000)

            # Row actions popover (Log +25m focus & Delete)
            page.locator("button[aria-label='More actions for Solve lenses']").click()
            page.wait_for_selector("button:has-text('Log +25m focus')", timeout=3000)
            page.locator("button[aria-label='More actions for Solve lenses']").click()

            # Start timer then stop
            page.locator("button[aria-label='Start focus timer for Solve lenses']").click()
            page.wait_for_selector("text=LIVE", timeout=5000)
            page.locator("button[aria-label='Stop focus timer']").click()
            page.wait_for_selector(".badge:has-text('LIVE')", state="detached", timeout=5000)

            # Reorder up then check Light + Dark axe
            page.locator("button[aria-label='Move Solve lenses up']").click()
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Today 1440 Light")

            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(250)
            _assert_zero_axe(axe, page, "Arena Today 1440 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(250)

            # Offline quick-add -> queued in outbox -> auto-sync on online
            ctx.set_offline(True)
            page.fill("#arenaQuickTask", "Offline mobile flashcard task")
            page.click("#arenaAddTaskBtn")
            page.wait_for_selector("text=1 queued", timeout=5000)
            ctx.set_offline(False)
            page.evaluate("window.dispatchEvent(new Event('online'))")
            page.wait_for_selector("text=1 queued", state="detached", timeout=8000)

            # Week tab & Heatmap
            page.get_by_role("tab", name="Week").click()
            page.wait_for_selector("#arenaWeekStrip", timeout=8000)
            assert page.locator(".ef-arena-hm-cell").count() == 90
            _assert_zero_axe(axe, page, "Arena Week 1440 Light")

            # Mobile 390x844 bottom "More" sheet + axe Light & Dark
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.locator(".ef-bottom-nav button:has-text('More')").click()
            page.wait_for_selector("#mobileMoreSheet", timeout=5000)
            assert "My Arena" in page.locator("#mobileMoreSheet").inner_text()
            page.locator("#mobileMoreSheet a:has-text('My Arena')").click()
            page.wait_for_selector("#arenaQuickTask", timeout=8000)
            _assert_zero_axe(axe, page, "Arena Today 390 Light")

            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(250)
            _assert_zero_axe(axe, page, "Arena Today 390 Dark")
            ctx.close()

            # Privacy: second user sees zero items from first student
            ctx2 = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            p2 = ctx2.new_page()
            _register_and_login(p2, base_url, "arena_other_student")
            p2.locator("aside .ef-nav-item:has-text('My Arena')").click()
            p2.wait_for_selector("#arenaQuickTask", timeout=8000)
            txt2 = p2.locator("#arenaRoot").inner_text()
            assert "Solve lenses" not in txt2
            assert "Yesterday leftover task" not in txt2
            ctx2.close()
            browser.close()
    finally:
        server.shutdown()

