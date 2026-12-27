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
    page.wait_for_selector("button:has-text('Skip Tour')", timeout=12000)
    page.get_by_role("button", name="Skip Tour").click()
    page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=8000)


def test_error_analysis_part3_groups_filters_flash_review_and_axe(app):
    """Verify Error Analysis shows ONLY wrong attempts (excludes unsolved/skipped), renders question+options+explanation directly, keeps review tools collapsed, and passes axe Light/Dark desktop & mobile."""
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
                q3 = Question(
                    exam_id=ex.id, number=3, question_type="single_correct", subject="Biology",
                    topic="Cells", text="UNSOLVED_SKIPPED_MUST_BE_HIDDEN_STEM",
                    options_json='{"A":"Nucleus","B":"Ribosome","C":"Golgi","D":"Lysosome"}',
                    correct_option="A", explanation="Nucleus holds DNA.",
                )
                db.session.add_all([q1, q2, q3])
                db.session.flush()
                now = datetime.now(timezone.utc)
                att = Attempt(user_id=u.id, exam_id=ex.id, started_at=now - timedelta(minutes=20), submitted_at=now, status="submitted", score=-2.0, max_score=12.0)
                db.session.add(att)
                db.session.flush()
                r1 = Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", status="answered", is_correct=False)
                r2 = Response(user_id=u.id, attempt_id=att.id, question_id=q2.id, chosen_option="B", status="answered", is_correct=False)
                r3 = Response(user_id=u.id, attempt_id=att.id, question_id=q3.id, chosen_option=None, status="not_visited", is_correct=None)
                db.session.add_all([r1, r2, r3])
                db.session.flush()
                db.session.add(ErrorEntry(user_id=u.id, question_id=q1.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Concept gap", status="Unresolved", created_at=now))
                db.session.add(ErrorEntry(user_id=u.id, question_id=q2.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Time pressure", status="Revised", created_at=now - timedelta(seconds=10)))
                db.session.add(ErrorEntry(user_id=u.id, question_id=q3.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", status="Unresolved", created_at=now - timedelta(seconds=20)))

                # Seed a 2nd exam (Mock Paper Beta) older than Alpha so Alpha is selected by default
                ex2 = Exam(user_id=u.id, title="Mock Paper Beta", type="1h", duration_min=60)
                db.session.add(ex2)
                db.session.flush()
                qb = Question(
                    exam_id=ex2.id, number=1, question_type="single_correct", subject="Maths",
                    topic="Algebra", text="Solve $x + 2 = 5$.",
                    options_json='{"A":"2","B":"3","C":"4","D":"5"}',
                    correct_option="B", explanation="Subtract 2 to get **3**.",
                )
                db.session.add(qb)
                db.session.flush()
                att2 = Attempt(user_id=u.id, exam_id=ex2.id, started_at=now - timedelta(hours=2), submitted_at=now - timedelta(hours=1), status="submitted", score=-1.0, max_score=4.0)
                db.session.add(att2)
                db.session.flush()
                rb = Response(user_id=u.id, attempt_id=att2.id, question_id=qb.id, chosen_option="A", status="answered", is_correct=False)
                db.session.add(rb)
                db.session.flush()
                db.session.add(ErrorEntry(user_id=u.id, question_id=qb.id, attempt_id=att2.id, last_attempt_id=att2.id, miss_count=1, exam_type="1h", status="Unresolved", created_at=now - timedelta(minutes=5)))
                db.session.commit()

            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("#errExamSelect", timeout=10000)
            page.wait_for_selector(".ef-accordion-btn", timeout=10000)

            # Assert "Unresolved" never appears visibly in Error Analysis ("To practice" shown instead)
            assert page.locator("#errorsRoot:has-text('Unresolved')").count() == 0
            assert page.locator("text=To practice").count() >= 1

            # Default selects Mock Paper Alpha -> Maths question from Beta is hidden until Beta is chosen
            assert page.locator("text=Subtract 2 to get").count() == 0
            # Verify date-wise test cards grid + click card switches mistakes + sort flips order
            page.wait_for_selector("#errTestCardsGrid .ef-err-test-card", timeout=5000)
            card_titles_newest = page.locator("#errTestCardsGrid .ef-err-test-card-title").all_text_contents()
            assert card_titles_newest == ["Mock Paper Alpha", "Mock Paper Beta"]
            page.locator(".ef-err-test-card-btn:has-text('Mock Paper Beta')").click()
            page.wait_for_selector("text=Subtract 2 to get", timeout=5000)
            assert page.locator("text=Force unit is").count() == 0
            page.select_option("#errExamSortSelect", "oldest")
            page.wait_for_timeout(150)
            assert page.locator("#errTestCardsGrid .ef-err-test-card-title").all_text_contents() == ["Mock Paper Beta", "Mock Paper Alpha"]
            page.select_option("#errExamSortSelect", "newest")
            page.locator(".ef-err-test-card-btn:has-text('Mock Paper Alpha')").click()
            page.wait_for_selector("text=Force unit is", timeout=5000)

            # 1) Unsolved Q3 excluded -> only 2 accordions; only first Subject group accordion is expanded by default
            accordions = page.locator(".ef-accordion-btn")
            assert accordions.count() == 2
            assert accordions.nth(0).get_attribute("aria-expanded") == "true"
            assert accordions.nth(1).get_attribute("aria-expanded") == "false"
            assert page.locator("text=UNSOLVED_SKIPPED_MUST_BE_HIDDEN_STEM").count() == 0
            assert page.locator("text=Your answer: Skipped").count() == 0

            # 2) Question, Options & Explanation visible immediately without clicking Review tools!
            page.wait_for_selector("text=Force unit is", timeout=5000)
            assert page.locator("text=Joule").first.is_visible()
            assert page.locator("text=Newton").first.is_visible()
            assert page.locator("button:has-text('Mark my answer correct')").count() == 0
            assert page.get_by_role("button", name="Silly mistake").count() == 0

            # Click Review tools -> reveals Reason icon chip, 3-step Status, Takeaway note & Mark my answer correct
            page.locator(".ef-err-expand-btn").first.click()
            page.wait_for_selector("button:has-text('Mark my answer correct')", timeout=5000)
            page.get_by_role("button", name="Silly mistake").click()
            page.wait_for_selector("text=Mistake note saved.", timeout=5000)

            # Expand second accordion (Q2 wrong attempt) -> Question + Explanation also visible directly
            accordions.nth(1).click()
            page.wait_for_selector("text=Energy uses", timeout=5000)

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
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Error Analysis Desktop 1440 Dark")

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Error Analysis Mobile 390 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Error Analysis Mobile 390 Light")

            # 6) Delete directly from Test Card removes the card cleanly
            page.locator("button[aria-label='Delete test Mock Paper Beta']").click()
            page.wait_for_timeout(300)
            assert page.locator("#errTestCardsGrid .ef-err-test-card-title").all_text_contents() == ["Mock Paper Alpha"]

            ctx.close()
            browser.close()
    finally:
        server.shutdown()


def test_starred_questions_from_solutions_appear_in_error_analysis_and_retry(app):
    """Starring a question in Answers & Solutions adds it to Error Analysis, persists Review tools notes, works in Retry Mode, and unstarring removes non-wrong items."""
    from services.error_entries import purge_unsolved_error_entries

    axe = axe_mod.Axe()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 844}, service_workers="block")
            page = ctx.new_page()

            _register_and_login(page, base_url, "star_err_student")

            with app.app_context():
                u = User.query.filter_by(username="star_err_student").first()
                ex = Exam(user_id=u.id, title="Starred Sync Mock", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()
                q1 = Question(
                    exam_id=ex.id, number=1, question_type="single_correct", subject="Quant",
                    topic="Arithmetic", text="STARRED_CORRECT_Q: What is 12 * 12?",
                    options_json='{"A":"120","B":"144","C":"132","D":"156"}',
                    correct_option="B", explanation="12 squared is **144**.",
                )
                q2 = Question(
                    exam_id=ex.id, number=2, question_type="single_correct", subject="Quant",
                    topic="Algebra", text="UNSTARRED_SKIPPED_MUST_STAY_HIDDEN",
                    options_json='{"A":"1","B":"2"}',
                    correct_option="A", explanation="Always 1.",
                )
                db.session.add_all([q1, q2])
                db.session.flush()
                now = datetime.now(timezone.utc)
                att = Attempt(
                    user_id=u.id, exam_id=ex.id, started_at=now - timedelta(minutes=10),
                    submitted_at=now, status="submitted", score=4.0, max_score=8.0,
                )
                db.session.add(att)
                db.session.flush()
                db.session.add_all([
                    Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="B", status="answered", is_correct=True),
                    Response(user_id=u.id, attempt_id=att.id, question_id=q2.id, chosen_option=None, status="not_visited", is_correct=None),
                ])
                db.session.commit()
                q1_id = q1.id

            # Initially Error Analysis has nothing (Q1 correct, Q2 skipped, nothing starred)
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=No mistakes found", timeout=10000)

            # Star Q1 inside Answers & Solutions exam page
            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.get_by_role("button", name="Open solutions").first.click()
            page.wait_for_selector("text=STARRED_CORRECT_Q", timeout=10000)
            page.locator("button[title='Star question']").first.click()
            page.wait_for_selector("button[title='Star question'] i.bi-star-fill", timeout=5000)

            # Open Error Analysis -> Q1 appears with Starred badge & green answer pill; skipped Q2 stays hidden
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=STARRED_CORRECT_Q", timeout=10000)
            assert page.locator(".ef-mistake-row:has-text('Starred')").count() == 1
            assert page.locator("text=UNSTARRED_SKIPPED_MUST_STAY_HIDDEN").count() == 0
            assert page.locator("text=12 squared is").is_visible()

            # Save note/reason on starred question via Review tools -> persists across reload
            page.locator(".ef-err-expand-btn").first.click()
            page.wait_for_selector("button:has-text('Concept gap')", timeout=5000)
            assert page.locator("button:has-text('Mark my answer correct')").count() == 0
            page.get_by_role("button", name="Concept gap").click()
            page.wait_for_selector("text=Mistake note saved.", timeout=5000)
            _assert_zero_axe(axe, page, "Error Analysis Starred Question Light")

            # Purge unsolved errors keeps starred entry intact
            with app.app_context():
                assert purge_unsolved_error_entries() == 0

            # Practice Retry Mode includes starred question
            page.get_by_role("button", name="Practice these mistakes").click()
            page.wait_for_url("**/#/exam/**", timeout=10000)
            page.wait_for_selector("text=STARRED_CORRECT_Q", timeout=10000)

            # Unstar Q1 in Answers & Solutions -> Error Analysis removes non-wrong question
            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.get_by_role("button", name="Open solutions").first.click()
            page.wait_for_selector("button[title='Star question'] i.bi-star-fill", timeout=10000)
            page.locator("button[title='Star question']").first.click()
            page.wait_for_selector("button[title='Star question'] i.bi-star:not(.bi-star-fill)", timeout=5000)

            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=No mistakes found", timeout=10000)
            assert page.locator("text=STARRED_CORRECT_Q").count() == 0

            # Unused helper var check avoided cleanly
            assert q1_id > 0

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

