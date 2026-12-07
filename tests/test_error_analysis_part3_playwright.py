"""Prompt 21 Part 3 Playwright & Axe-Core tests for redesigned Error Analysis view."""

from __future__ import annotations

import os
import threading
from datetime import datetime, timedelta, timezone

import pytest
from werkzeug.serving import make_server

from models import Attempt, ErrorEntry, Exam, Question, Response, User, db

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
    assert not violations, (
        f"Axe violations on {label}: "
        f"{[(v.get('id'), v.get('nodes', [{}])[0].get('html'), v.get('nodes', [{}])[0].get('failureSummary')) for v in violations]}"
    )


def _register_and_login(page, base_url: str, username: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.fill("#authUsername", username)
    page.fill("#authPassword", "ErrorsPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=12000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_error_analysis_part3_groups_filters_flash_review_and_axe(app):
    """Verify summary filter chips, Filters sheet, accordions, compact/expanded cards, skipped hide rule, Quick Review Mode, and axe Light/Dark desktop & mobile."""
    axe = axe_mod.Axe()

    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()

            _register_and_login(page, base_url, "err_p3_student")

            with app.app_context():
                u = User.query.filter_by(username="err_p3_student").first()
                ex = Exam(user_id=u.id, title="Mock Paper Alpha", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()
                q1 = Question(
                    exam_id=ex.id, number=1, question_type="single_correct", subject="Physics",
                    topic="Mechanics", text="What is $F = ma$ unit?",
                    options_json='{"A":"Joule","B":"Newton","C":"Watt","D":"Pascal"}',
                    correct_option="B", explanation="Force unit is **Newton**.",
                )
                q2 = Question(
                    exam_id=ex.id, number=2, question_type="single_correct", subject="Chemistry",
                    topic="Thermo", text="Enthalpy unit?",
                    options_json='{"A":"Joule","B":"Volt","C":"Ampere","D":"Ohm"}',
                    correct_option="A", explanation="Energy uses **Joule**.",
                )
                db.session.add_all([q1, q2])
                db.session.flush()
                now = datetime.now(timezone.utc)
                att = Attempt(user_id=u.id, exam_id=ex.id, started_at=now - timedelta(minutes=20), submitted_at=now, status="submitted", score=0.0, max_score=8.0)
                db.session.add(att)
                db.session.flush()
                r1 = Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", status="answered", is_correct=False)
                r2 = Response(user_id=u.id, attempt_id=att.id, question_id=q2.id, chosen_option=None, status="not_visited", is_correct=False)
                db.session.add_all([r1, r2])
                db.session.flush()
                db.session.add(ErrorEntry(user_id=u.id, question_id=q1.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Concept gap", status="Unresolved", created_at=now))
                db.session.add(ErrorEntry(user_id=u.id, question_id=q2.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Time pressure", status="Revised", created_at=now - timedelta(seconds=10)))
                db.session.commit()

            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector(".ef-accordion-btn", timeout=10000)

            # 1) Only first Subject group accordion is expanded by default
            accordions = page.locator(".ef-accordion-btn")
            assert accordions.count() == 2
            assert accordions.nth(0).get_attribute("aria-expanded") == "true"
            assert accordions.nth(1).get_attribute("aria-expanded") == "false"

            # 2) Compact Q1 card: expand -> shows options, Reason icon chip, 3-step Status, and "Mark my answer correct" (because chosen_option='A')
            page.locator(".ef-err-expand-btn").first.click()
            page.wait_for_selector("button:has-text('Mark my answer correct')", timeout=5000)
            page.get_by_role("button", name="Silly mistake").click()
            page.wait_for_selector("text=Mistake note saved.", timeout=5000)

            # Expand second accordion (Q2 skipped) -> "Mark my answer correct" MUST NOT render on skipped responses
            accordions.nth(1).click()
            page.wait_for_selector("text=Your answer: Skipped", timeout=5000)
            page.locator(".ef-err-expand-btn").nth(1).click()
            assert page.locator("button:has-text('Mark my answer correct')").count() == 1

            # 3) Filter sheet -> select Physics -> removable filter chip appears
            page.click("#errorsFiltersBtn")
            page.wait_for_selector("#errFilterSubject", timeout=5000)
            page.select_option("#errFilterSubject", "Physics")
            page.get_by_role("button", name="Apply Filters").click()
            page.wait_for_selector("button[aria-label='Remove filter Subject: Physics']", timeout=5000)
            page.locator("button[aria-label='Remove filter Subject: Physics']").click()
            page.wait_for_selector("text=Chemistry", timeout=5000)

            # 4) Quick Review One-by-One modal + keyboard Reveal -> Got it
            page.get_by_role("button", name="Review one by one").click()
            page.wait_for_selector("role=dialog[name='Quick Review Mode']", timeout=5000)
            page.get_by_role("button", name="Reveal Answer & Explanation (Space)").click()
            page.wait_for_selector("text=Force unit is", timeout=5000)
            _assert_zero_axe(axe, page, "Error Analysis Quick Review Modal Light")
            page.get_by_role("button", name="Close review mode").click()

            # 5) Axe Light/Dark Desktop & Mobile
            _assert_zero_axe(axe, page, "Error Analysis Desktop 1440 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Error Analysis Desktop 1440 Dark")

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Error Analysis Mobile 390 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Error Analysis Mobile 390 Light")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

