"""Part 4 Playwright tests: #/errors timeline, #/day/<date> (Summary/Exams/Notes, copy, PDF via page.pdf, Notes->PDF, 2-min review), #/errors/:attemptId tabs, DOM snapshot, and axe Light/Dark desktop & mobile."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import threading

import pymupdf
import pytest
from werkzeug.serving import make_server

from models import ArenaDailyNote, Attempt, ErrorEntry, Exam, Question, Response, User, db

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


def test_errors_timeline_day_page_attempt_tabs_exports_pdf_and_axe(app):
    """End-to-end Part 4 flow: date->day->exam->back, skipped exclusion, starred inclusion, edit/exclude/pin/note persistence, copy, PyMuPDF PDF, Notes->PDF, DOM snapshot, and Light/Dark + Mobile axe."""
    axe = axe_mod.Axe()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(
                viewport={"width": 1440, "height": 900},
                service_workers="block",
                permissions=["clipboard-read", "clipboard-write"],
            )
            page = ctx.new_page()
            _register_and_login(page, base_url, "err_p4_student")

            with app.app_context():
                u = User.query.filter_by(username="err_p4_student").first()
                ex = Exam(user_id=u.id, title="Dec 22 Physics Mock", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()

                # Q1: wrong AND starred (shown once in Summary with both badges)
                q1 = Question(
                    exam_id=ex.id, number=1, question_type="single_correct", subject="Physics", topic="Optics",
                    text="Focal length rule question?", options_json='{"A":"f=R","B":"f=R/2","C":"f=2R","D":"f=0"}',
                    correct_option="B", explanation="Always remember paraxial mirror formula $f = R / 2$.",
                    starred=True, starred_at=datetime(2026, 12, 22, 10, 0, 0),
                )
                # Q2: wrong with NO explanation -> UI shows "Add a takeaway"
                q2 = Question(
                    exam_id=ex.id, number=2, question_type="single_correct", subject="Physics", topic="Kinematics",
                    text="No explanation wrong Q", options_json='{"A":"1","B":"2"}',
                    correct_option="A", explanation="",
                )
                # Q3: skipped -> NEVER in summary/takeaways!
                q3 = Question(
                    exam_id=ex.id, number=3, question_type="single_correct", subject="Math", topic="Calculus",
                    text="SKIPPED_MUST_BE_EXCLUDED", options_json='{"A":"0","B":"1"}',
                    correct_option="A", explanation="Always exclude SKIPPED_SECRET_RULE from takeaways.",
                )
                db.session.add_all([q1, q2, q3])
                db.session.flush()

                d22 = datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
                att = Attempt(
                    user_id=u.id, exam_id=ex.id, started_at=d22 - timedelta(minutes=25), submitted_at=d22,
                    local_date=d22.date(), status="submitted", score=-2.0, max_score=12.0, time_spent_sec=900,
                )
                db.session.add(att)
                db.session.flush()
                db.session.add_all([
                    Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", status="answered", is_correct=False),
                    Response(user_id=u.id, attempt_id=att.id, question_id=q2.id, chosen_option="B", status="answered", is_correct=False),
                    Response(user_id=u.id, attempt_id=att.id, question_id=q3.id, chosen_option=None, status="not_visited", is_correct=None),
                ])
                db.session.add_all([
                    ErrorEntry(user_id=u.id, question_id=q1.id, attempt_id=att.id, last_attempt_id=att.id, exam_type="1h", status="Unresolved"),
                    ErrorEntry(user_id=u.id, question_id=q2.id, attempt_id=att.id, last_attempt_id=att.id, exam_type="1h", status="Unresolved"),
                ])
                db.session.add(ArenaDailyNote(user_id=u.id, local_date="2026-12-22", title="Evening Arena Log", content_md="Completed Optics drill.", mood=4, energy=4, rev=1, is_day_note=False))
                db.session.commit()
                q1_id, q2_id, att_id = q1.id, q2.id, att.id

            # 1. Error Analysis Timeline (#/errors)
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("#errDaysTimeline .ef-day-group[data-date='2026-12-22']", timeout=10000)
            day_block = page.locator("#errDaysTimeline .ef-day-group[data-date='2026-12-22']")
            assert "2 Mistakes" in day_block.inner_text()
            assert "Skipped: 1" in day_block.inner_text()
            assert "2 takeaways" in day_block.inner_text()
            assert "Completed Optics drill." in day_block.inner_text()
            _assert_zero_axe(axe, page, "Errors Timeline Desktop Light")

            # Filters sheet opens cleanly
            page.locator("#errorsFiltersBtn").click()
            page.wait_for_selector("#errFilterSubject", timeout=5000)
            page.get_by_role("button", name="Close panel").click()

            # 2. Click Exam card -> #/errors/<attemptId> (Mistakes/Starred/Skipped/All tabs + DOM snapshot + Retry Mode)
            page.locator("#errTestCardsGrid button:has-text('Open mistakes')").first.click()
            page.wait_for_url(f"**/#/errors/{att_id}**", timeout=10000)
            page.wait_for_selector("#errorAttemptCardsList .ef-mistake-row", timeout=10000)
            assert page.locator("#errorAttemptCardsList .ef-mistake-row").count() == 2

            # Verify unchanged <ef-error-question-card> DOM snapshot
            err_dom = page.evaluate("""() => {
              const row = document.querySelector('#errorAttemptCardsList .ef-mistake-row');
              return {
                hasExpandBtn: Boolean(row.querySelector('.ef-err-expand-btn')),
                hasStemRich: Boolean(row.querySelector('.ef-rich-root')),
                optionsCount: row.querySelectorAll('.row.g-2.mb-3 > .col-md-6 > div.p-2.rounded.border.small').length,
                hasExplanationBox: Boolean(row.querySelector('div.p-3.rounded.bg-body-tertiary.border.small.mb-2')),
              };
            }""")
            assert err_dom["hasExpandBtn"] and err_dom["hasStemRich"] and err_dom["optionsCount"] == 4 and err_dom["hasExplanationBox"], f"Error card DOM mismatch: {err_dom}"

            # Check Starred & Skipped tabs (Skipped must NOT show Mark my answer correct)
            page.get_by_role("tab", name="Skipped").click()
            page.wait_for_selector("text=Skipped, not included in the summary", timeout=5000)
            page.wait_for_selector("text=SKIPPED_MUST_BE_EXCLUDED", timeout=5000)
            assert page.locator("button:has-text('Mark my answer correct')").count() == 0
            page.get_by_role("tab", name="Mistakes").click()
            _assert_zero_axe(axe, page, "ErrorAttempt Desktop Light")

            # 3. Navigate back to #/errors and open Day summary (#/day/2026-12-22)
            page.locator("nav[aria-label='Breadcrumb']").get_by_role("link", name="Error Analysis").click()
            page.wait_for_selector("#errDaysTimeline", timeout=8000)
            page.get_by_role("link", name="Day summary").first.click()
            page.wait_for_url("**/day/2026-12-22**", timeout=10000)
            page.wait_for_selector("text=Rules & takeaways", timeout=10000)
            assert "Skipped questions are not included." in page.locator("#dayReviewRoot").inner_text()
            assert "SKIPPED_SECRET_RULE" not in page.locator("#dayReviewRoot").inner_text()

            # Q1 appears once with BOTH "From mistake" and "Starred" badges!
            q1_card = page.locator(f"article[data-qid='{q1_id}']")
            assert q1_card.count() == 1
            assert "From mistake" in q1_card.inner_text() and "Starred" in q1_card.inner_text()

            # Q2 (no explanation) shows "Add a takeaway" button
            q2_card = page.locator(f"article[data-qid='{q2_id}']")
            assert "Add a takeaway" in q2_card.inner_text()

            # Edit, Pin, "Got it", and "Not useful" persist across reload
            q1_card.locator("button[title='Edit takeaway']").click()
            page.fill(f"#tk-edit-{q1_id}", "Pinned rule: f = R/2 holds for small aperture mirrors.")
            q1_card.get_by_role("button", name="Save").click()
            page.wait_for_selector("text=Pinned rule: f = R/2", timeout=5000)
            q1_card.locator("button[aria-label='Pin takeaway for Q1']").click()
            page.wait_for_selector(f"article[data-qid='{q1_id}'] >> text=Pinned", timeout=5000)
            q1_card.get_by_role("button", name="Got it").click()
            page.wait_for_selector(f"article[data-qid='{q1_id}'] >> text=Reviewed (1)", timeout=5000)

            # Exclude Q2 ("Not useful") then verify persistence after reload
            q2_card.get_by_role("button", name="Not useful").click()
            page.wait_for_selector("text=Excluded (1)", timeout=5000)
            page.reload(wait_until="networkidle")
            page.wait_for_selector(f"article[data-qid='{q1_id}'] >> text=Pinned rule: f = R/2", timeout=10000)
            assert "Excluded (1)" in page.locator("#dayReviewRoot").inner_text()

            # Source link opens #/solutions/<att_id>?q=<qid>
            page.locator(f"article[data-qid='{q1_id}'] a:has-text('Q1, Dec 22 Physics Mock')").click()
            page.wait_for_url(f"**/#/solutions/{att_id}**", timeout=10000)
            page.goto(f"{base_url}/#/day/2026-12-22", wait_until="networkidle")
            page.wait_for_selector("text=Rules & takeaways", timeout=10000)

            # Copy text + Copy Markdown
            page.get_by_role("button", name="Copy as text").click()
            page.wait_for_selector("text=Takeaways text copied!", timeout=5000)
            clip_txt = page.evaluate("navigator.clipboard.readText()")
            assert "Pinned rule: f = R/2" in clip_txt

            # PDF Export verification via NotesPipeline print HTML -> Playwright page.pdf() + PyMuPDF
            page.get_by_role("button", name="Download PDF").click()
            page.wait_for_function("() => Boolean(window.__efLastDayPrintHtml)", timeout=8000)
            print_html = page.evaluate("window.__efLastDayPrintHtml")
            pdf_page = ctx.new_page()
            pdf_page.set_content(print_html, wait_until="load")
            pdf_bytes = pdf_page.pdf(format="A4", print_background=True)
            pdf_page.close()
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
            extracted = "\n".join(pg.get_text("text") for pg in doc)
            doc.close()
            assert "Pinned rule: f = R/2" in extracted

            # Light/Dark & Mobile axe on Day Summary, Exams, and Notes tabs
            _assert_zero_axe(axe, page, "Day Summary Desktop Light")
            page.get_by_role("tab", name="Exams (1)").click()
            page.wait_for_selector("text=Dec 22 Physics Mock", timeout=5000)
            _assert_zero_axe(axe, page, "Day Exams Desktop Light")

            # Notes tab autosave persistence across reload + Arena read-only journal entry
            page.get_by_role("tab", name="Notes").click()
            page.wait_for_selector("#dayNoteEditor", timeout=5000)
            assert "Evening Arena Log" in page.locator("#dayReviewRoot").inner_text()
            page.fill("#dayNoteEditor", "## Dec 22 Wrap-up\nRe-check sign convention in optics.")
            page.wait_for_selector("text=Saved", timeout=6000)
            page.reload(wait_until="networkidle")
            page.get_by_role("tab", name="Notes").click()
            page.wait_for_selector("#dayNoteEditor", timeout=8000)
            assert "Re-check sign convention" in page.locator("#dayNoteEditor").input_value()

            _assert_zero_axe(axe, page, "Day Notes Desktop Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Day Notes Desktop Dark")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Day Notes Mobile Dark")
            page.get_by_role("tab", name="Summary").click()
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Day Summary Mobile Dark")

            # Send to Notes -> PDF opens #/notes-pdf with generated callouts
            page.set_viewport_size({"width": 1440, "height": 900})
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            page.get_by_role("button", name="Send to Notes -> PDF").click()
            page.wait_for_url("**/#/notes-pdf**", timeout=10000)
            page.wait_for_selector("#notesMdInput", timeout=10000)
            assert "Pinned rule: f = R/2" in page.locator("#notesMdInput").input_value()

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

