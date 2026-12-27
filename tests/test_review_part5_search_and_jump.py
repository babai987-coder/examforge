"""Part 5 tests: Header search for takeaways & day notes opening #/day/<date>, Jump to date + G->D shortcut, privacy, SW precache, Help card, and axe."""

from __future__ import annotations

from datetime import datetime, timezone
import threading

import pytest
from werkzeug.serving import make_server

from models import ArenaDailyNote, Attempt, Exam, Question, Response, Takeaway, User, db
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


def test_search_includes_owner_takeaways_and_day_notes_and_sw_precache(app, client):
    """GET /api/search returns owner-only takeaway & day_note items with /day/<date> URLs; other users never see them; sw.js precaches Part 3/4 views only."""
    with app.app_context():
        u1 = User.query.filter_by(username="testuser").first()
        ex = Exam(user_id=u1.id, title="Part 5 Search Exam", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q = Question(
            exam_id=ex.id, number=1, question_type="single_correct", subject="ML", topic="CNN",
            text="Standard stem text", options_json='{"A":"Yes","B":"No"}', correct_option="A",
        )
        db.session.add(q)
        db.session.flush()
        d_sub = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        att = Attempt(user_id=u1.id, exam_id=ex.id, started_at=d_sub, submitted_at=d_sub, local_date=d_sub.date(), status="submitted", score=0, max_score=4)
        db.session.add(att)
        db.session.flush()
        db.session.add(Response(user_id=u1.id, attempt_id=att.id, question_id=q.id, chosen_option="B", status="answered", is_correct=False))
        db.session.add(Takeaway(user_id=u1.id, question_id=q.id, text="UniqueRuleBatchNorm stabilizes gradients", source="user", excluded=False))
        db.session.add(ArenaDailyNote(user_id=u1.id, local_date="2026-12-20", title="Night Review", content_md="UniqueNoteEigenvalue reminder", is_day_note=True, rev=1))
        db.session.commit()

    r1 = client.get("/api/search?q=UniqueRuleBatchNorm").get_json()["results"]
    tk_hits = [x for x in r1 if x.get("result_type") == "takeaway"]
    assert len(tk_hits) == 1
    assert tk_hits[0]["date"] == "2026-12-19"
    assert tk_hits[0]["url"] == "#/day/2026-12-19" or tk_hits[0]["url"] == "/day/2026-12-19"

    r2 = client.get("/api/search?q=UniqueNoteEigenvalue").get_json()["results"]
    dn_hits = [x for x in r2 if x.get("result_type") == "day_note"]
    assert len(dn_hits) == 1
    assert dn_hits[0]["date"] == "2026-12-20"
    assert dn_hits[0]["url"] == "/day/2026-12-20"

    # Second user must NOT see User 1's takeaway or day note in search
    c2 = CSRFClient(app.test_client())
    assert c2.post("/api/auth/register", json={"username": "other_p5", "password": "secret1234", "invite_code": "TESTINVITE"}).status_code == 201
    assert c2.get("/api/search?q=UniqueRuleBatchNorm").get_json()["results"] == []
    assert c2.get("/api/search?q=UniqueNoteEigenvalue").get_json()["results"] == []

    sw_text = client.get("/sw.js").get_data(as_text=True)
    for asset in ("EfSolutionQuestionCard.js", "SolutionAttemptView.js", "EfErrorQuestionCard.js", "ErrorAttemptView.js", "DayReviewView.js"):
        assert asset in sw_text
    assert "mermaid.min.js" not in sw_text
    assert "chart.umd.min.js" not in sw_text


def test_part5_header_search_jump_to_date_and_gd_shortcut_playwright(app):
    """Playwright: search takeaway -> #/day/<date>, Jump to date popover + G then D shortcut -> #/day/<date>, Help card, and zero axe Light/Dark desktop & mobile."""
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
            page.fill("#authUsername", "p5_student")
            page.fill("#authPassword", "StrongPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("button:has-text('Skip Tour')", timeout=12000)
            page.get_by_role("button", name="Skip Tour").click()
            page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=8000)

            with app.app_context():
                u = User.query.filter_by(username="p5_student").first()
                ex = Exam(user_id=u.id, title="Dec 18 ML Check", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()
                q = Question(exam_id=ex.id, number=1, question_type="single_correct", subject="DL", topic="Optimization", text="Adam epsilon stem", options_json='{"A":"1","B":"2"}', correct_option="A")
                db.session.add(q)
                db.session.flush()
                d18 = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None)
                att = Attempt(user_id=u.id, exam_id=ex.id, started_at=d18, submitted_at=d18, local_date=d18.date(), status="submitted", score=0, max_score=4)
                db.session.add(att)
                db.session.flush()
                db.session.add(Response(user_id=u.id, attempt_id=att.id, question_id=q.id, chosen_option="B", status="answered", is_correct=False))
                db.session.add(Takeaway(user_id=u.id, question_id=q.id, text="AdamW decouples weight decay cleanly", source="user", excluded=False))
                db.session.add(ArenaDailyNote(user_id=u.id, local_date="2026-12-21", title="Study Log", content_md="Softmax numerical stability shift", is_day_note=True, rev=1))
                db.session.commit()

            # 1) Header Search finds takeaway & opens #/day/2026-12-18
            search_box = page.get_by_role("searchbox", name="Global search")
            search_box.fill("decouples weight decay")
            page.wait_for_selector(".ef-search-item:has-text('Takeaway')", timeout=6000)
            _assert_zero_axe(axe, page, "Search Results Dropdown Desktop Light")
            page.locator(".ef-search-item:has-text('Takeaway')").first.click()
            page.wait_for_url("**/day/2026-12-18**", timeout=8000)
            page.wait_for_selector("text=AdamW decouples weight decay cleanly", timeout=8000)

            # 2) Header Search finds day_note & opens #/day/2026-12-21
            search_box.fill("Softmax numerical stability")
            page.wait_for_selector(".ef-search-item:has-text('Day note')", timeout=6000)
            page.locator(".ef-search-item:has-text('Day note')").first.click()
            page.wait_for_url("**/day/2026-12-21**", timeout=8000)

            # 3) Keyboard shortcut G then D opens Jump to date -> navigates to chosen date
            page.locator("h1").first.click()
            page.keyboard.press("g")
            page.keyboard.press("d")
            page.wait_for_selector("#jumpDatePopover #jumpDateInput", timeout=5000)
            _assert_zero_axe(axe, page, "Jump to Date Popover Desktop Light")
            page.fill("#jumpDateInput", "2026-12-18")
            page.click("#jumpDateGoBtn")
            page.wait_for_url("**/day/2026-12-18**", timeout=8000)

            # 4) Help card shows Date-Wise Review & Privacy statement
            page.goto(f"{base_url}/#/help", wait_until="networkidle")
            page.wait_for_selector("#dayReviewHelpCard", timeout=8000)
            assert "Owner-Only Privacy" in page.locator("#dayReviewHelpCard").inner_text()
            _assert_zero_axe(axe, page, "Help Page Desktop Light")

            # Dark & Mobile checks with Jump to Date
            page.evaluate("store.toggleTheme()")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            page.click("#jumpDateBtn")
            page.wait_for_selector("#jumpDatePopover", timeout=5000)
            _assert_zero_axe(axe, page, "Jump to Date Mobile Dark")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

