"""Part 3 Playwright tests: #/solutions date timeline, calendar dots, #/solutions/:attemptId tabs, deep-link redirect, DOM snapshot, and axe Light/Dark desktop & mobile."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import threading

import pytest
from werkzeug.serving import make_server

from models import ArenaDailyNote, Attempt, Exam, Question, Response, User, db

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


def _register_and_login(page, base_url: str, username: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername", timeout=10000)
    page.get_by_role("button", name="Sign Up").click()
    page.fill("#authUsername", username)
    page.fill("#authPassword", "StrongPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("button:has-text('Skip Tour')", timeout=12000)
    page.get_by_role("button", name="Skip Tour").click()
    page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=8000)


def test_solutions_timeline_calendar_attempt_tabs_deep_link_dom_snapshot_and_axe(app):
    """Verify date grouping, mini calendar dots, card actions, #/solutions?attempt redirect, tabs with counts, DOM snapshot match, and Light/Dark + Mobile axe."""
    axe = axe_mod.Axe()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()
            _register_and_login(page, base_url, "sol_p3_student")

            with app.app_context():
                u = User.query.filter_by(username="sol_p3_student").first()
                ex1 = Exam(user_id=u.id, title="Dec 20 Quant Mock", type="1h", duration_min=60, source="pdf")
                ex2 = Exam(user_id=u.id, title="Dec 18 Reasoning Drill", type="2h", duration_min=120, source="markdown")
                db.session.add_all([ex1, ex2])
                db.session.flush()

                q_ok = Question(
                    exam_id=ex1.id, number=1, question_type="single_correct", subject="Quant", topic="Algebra",
                    text="What is $2 + 3$?", options_json='{"A":"4","B":"5","C":"6","D":"7"}',
                    correct_option="B", explanation="2 + 3 equals 5.", starred=True,
                    starred_at=datetime(2026, 12, 20, 9, 0, 0), answer_source="verified",
                )
                q_wr = Question(
                    exam_id=ex1.id, number=2, question_type="single_correct", subject="Quant", topic="Percent",
                    text="10% of 200?", options_json='{"A":"10","B":"20","C":"30","D":"40"}',
                    correct_option="B", explanation="Always multiply by 0.1.", answer_source="pdf_unverified",
                )
                q_sk = Question(
                    exam_id=ex1.id, number=3, question_type="single_correct", subject="Quant", topic="Ratio",
                    text="Skipped Q stem.", options_json='{"A":"1","B":"2","C":"3","D":"4"}',
                    correct_option="A", explanation="Always ratio.", answer_source="verified",
                )
                q_old = Question(
                    exam_id=ex2.id, number=1, question_type="single_correct", subject="Logic", topic="Seating",
                    text="Old reasoning Q", options_json='{"A":"Yes","B":"No"}',
                    correct_option="A", explanation="Always check constraints.",
                )
                db.session.add_all([q_ok, q_wr, q_sk, q_old])
                db.session.flush()

                d20 = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
                d18 = datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
                att1 = Attempt(
                    user_id=u.id, exam_id=ex1.id, started_at=d20 - timedelta(minutes=20), submitted_at=d20,
                    local_date=d20.date(), status="submitted", score=3.0, max_score=12.0, time_spent_sec=620,
                )
                att2 = Attempt(
                    user_id=u.id, exam_id=ex2.id, started_at=d18 - timedelta(minutes=15), submitted_at=d18,
                    local_date=d18.date(), status="submitted", score=4.0, max_score=4.0, time_spent_sec=300,
                )
                db.session.add_all([att1, att2])
                db.session.flush()
                db.session.add_all([
                    Response(user_id=u.id, attempt_id=att1.id, question_id=q_ok.id, chosen_option="B", status="answered_marked", marked=True, is_correct=True, time_spent_sec=35),
                    Response(user_id=u.id, attempt_id=att1.id, question_id=q_wr.id, chosen_option="A", status="answered", is_correct=False, time_spent_sec=45),
                    Response(user_id=u.id, attempt_id=att1.id, question_id=q_sk.id, chosen_option=None, status="not_visited", is_correct=None, time_spent_sec=0),
                    Response(user_id=u.id, attempt_id=att2.id, question_id=q_old.id, chosen_option="A", status="answered", is_correct=True, time_spent_sec=20),
                ])
                db.session.add(ArenaDailyNote(user_id=u.id, local_date="2026-12-20", title="Dec 20", content_md="Focused on algebra speed.", rev=1, is_day_note=True))
                db.session.commit()
                att1_id = att1.id

            # 1. Timeline & Calendar Dots
            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.wait_for_selector(".ef-day-group[data-date='2026-12-20']", timeout=10000)
            assert page.locator(".ef-day-group[data-date='2026-12-18']").count() == 1
            assert page.locator("[data-testid='solutions-mini-calendar'] .ef-cal-dot--att").count() >= 2
            assert page.locator("[data-testid='solutions-mini-calendar'] .ef-cal-dot--note").count() >= 1
            assert "Note saved" in page.locator(".ef-day-group[data-date='2026-12-20']").inner_text()
            assert "Day summary" in page.locator(".ef-day-group[data-date='2026-12-20']").inner_text()

            _assert_zero_axe(axe, page, "Solutions Timeline Desktop Light")

            # Click empty calendar day -> friendly empty state, then reset
            page.locator("[data-testid='solutions-mini-calendar'] button.ef-cal-day:has-text('10')").first.click()
            page.wait_for_selector("text=No tests on this day yet", timeout=8000)
            page.get_by_role("button", name="Show all dates").click()
            page.wait_for_selector(".ef-day-group[data-date='2026-12-20']", timeout=8000)

            # Deep link redirect #/solutions?attempt=ID -> #/solutions/<ID>
            page.goto(f"{base_url}/#/solutions?attempt={att1_id}", wait_until="networkidle")
            page.wait_for_url(f"**/#/solutions/{att1_id}**", timeout=10000)
            page.wait_for_selector("#solutionsQuestionsList .ef-card", timeout=10000)

            # Breadcrumb & Header checks
            assert "Answers & Solutions" in page.locator("nav[aria-label='Breadcrumb']").inner_text()
            assert "20 Dec 2026" in page.locator("nav[aria-label='Breadcrumb']").inner_text()
            assert "Dec 20 Quant Mock" in page.locator("#solutionsDetailBar").inner_text()

            # Tabs with counts
            assert "All (3)" in page.locator("[role='tablist']").inner_text()
            assert "Wrong (1)" in page.locator("[role='tablist']").inner_text()
            assert "Skipped (1)" in page.locator("[role='tablist']").inner_text()
            assert "Correct (1)" in page.locator("[role='tablist']").inner_text()
            assert "Starred (1)" in page.locator("[role='tablist']").inner_text()
            assert "Marked (1)" in page.locator("[role='tablist']").inner_text()
            page.get_by_role("tab", name="Wrong").click()
            assert page.locator("#solutionsQuestionsList .ef-card").count() == 1
            page.get_by_role("tab", name="All").click()
            assert page.locator("#solutionsQuestionsList .ef-card").count() == 3

            # DOM Snapshot check proving unchanged <ef-solution-question-card> visual markup/classes
            card_dom = page.evaluate("""() => {
              const card = document.querySelector('#solutionsQuestionsList .ef-card');
              return {
                hasHeaderRow: Boolean(card.querySelector(':scope > div.d-flex.justify-content-between.align-items-center.mb-2')),
                hasAccentQBadge: Boolean(card.querySelector('span.badge.ef-badge-accent')),
                hasStarBtn: Boolean(card.querySelector("button[title='Star question'] i.bi")),
                hasStemRich: Boolean(card.querySelector('div.mb-3.fw-medium .ef-rich-root')),
                optionsCount: card.querySelectorAll('.row.g-2.mb-3 > .col-md-6 > div.p-2.rounded.border.small').length,
                hasOverrideRow: Boolean(card.querySelector('.d-flex.flex-wrap.gap-2.mb-3 button.btn-outline-danger, .d-flex.flex-wrap.gap-2.mb-3 button.btn-outline-success')),
                hasExplanationBox: Boolean(card.querySelector('div.p-3.rounded.bg-body-tertiary.border.small.mb-2')),
                hasNoteInput: Boolean(card.querySelector("div.input-group.input-group-sm.mt-2 input[placeholder='Add your personal study note...']")),
              };
            }""")
            assert all([
                card_dom["hasHeaderRow"],
                card_dom["hasAccentQBadge"],
                card_dom["hasStarBtn"],
                card_dom["hasStemRich"],
                card_dom["optionsCount"] == 4,
                card_dom["hasOverrideRow"],
                card_dom["hasExplanationBox"],
                card_dom["hasNoteInput"],
            ]), f"DOM snapshot mismatch: {card_dom}"

            _assert_zero_axe(axe, page, "SolutionAttempt Desktop Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "SolutionAttempt Desktop Dark")

            # Mobile 390x844 Dark + Light on Timeline and Attempt page
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "SolutionAttempt Mobile Dark")
            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.wait_for_selector(".ef-day-group[data-date='2026-12-20']", timeout=10000)
            _assert_zero_axe(axe, page, "Solutions Timeline Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Solutions Timeline Mobile Light")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

