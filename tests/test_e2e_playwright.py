"""End-to-end Playwright browser test covering full user journey & two-user isolation."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pymupdf
import pytest
from werkzeug.serving import make_server

from app import create_app
from models import db

playwright = pytest.importorskip("playwright.sync_api")


def _make_v1_pdf(path: Path) -> Path:
    lines = [
        "EXAM TITLE: E2E V1 Mock",
        "EXAM TYPE: 1 HOUR",
        "TOTAL QUESTIONS: 2",
        "MARKS PER CORRECT: 4.0",
        "NEGATIVE MARKING: 1.0",
        "SUBMIT UNLOCK: 0",
        "SECTION: Physics",
        "Q1. [Topic: Mechanics] [Difficulty: Easy] What is 2 + 2?",
        "A) 3",
        "B) 4",
        "C) 5",
        "D) 6",
        "Q2. [Topic: Optics] [Difficulty: Medium] Speed of light?",
        "A) 3e8 m/s",
        "B) 3e6 m/s",
        "C) 3e4 m/s",
        "D) 3e2 m/s",
        "=== ANSWER KEY ===",
        "1. B",
        "2. A",
        "=== SOLUTIONS ===",
        "S1. Answer: B. Two plus two equals four.",
        "S2. Answer: A. Speed of light in vacuum is 3e8 m/s.",
    ]
    doc = pymupdf.open()
    page = doc.new_page()
    for i, ln in enumerate(lines):
        page.insert_text((50, 50 + i * 16), ln, fontsize=10)
    doc.save(str(path))
    doc.close()
    return path


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def test_e2e_full_journey_and_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'e2e.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "e2e-test-secret",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    v1_pdf = _make_v1_pdf(tmp_path / "e2e_v1.pdf")

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx_a = browser.new_context(viewport={"width": 1280, "height": 860})
            page = ctx_a.new_page()

            # 1. Sign up User A
            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.wait_for_selector("button:has-text('Create Account')")
            page.fill("#authUsername", "e2e_alice")
            page.fill("#authPassword", "AliceStrong123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)

            # Dismiss onboarding if shown
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # 2. Dark/Light toggle
            page.evaluate("store.toggleTheme()")
            assert page.evaluate("document.documentElement.getAttribute('data-bs-theme')") == "dark"
            page.evaluate("store.toggleTheme()")
            assert page.evaluate("document.documentElement.getAttribute('data-bs-theme')") == "light"

            # 3. Upload V1 PDF -> Review -> Publish
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(v1_pdf))
            page.wait_for_selector("text=Format V1 verified", timeout=15000)
            page.get_by_role("button", name="Publish Test (2 Qs)").click()
            page.wait_for_selector("text=E2E V1 Mock", timeout=10000)

            # 4. Start Test, answer Q1, go offline -> answer Q2 -> go online -> submit
            page.locator(".ef-card:has-text('E2E V1 Mock') button:has-text('Start')").first.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)
            # Q1: choose B (correct)
            page.locator(".ef-option-card").nth(1).click()

            # Offline -> choose Q2 wrong option -> Online -> trigger online autosave
            ctx_a.set_offline(True)
            page.get_by_role("button", name="Save & Next (N)").click()
            page.locator(".ef-option-card").nth(1).click()  # wrong on Q2 while offline
            time.sleep(0.3)
            ctx_a.set_offline(False)
            page.locator(".ef-option-card").nth(2).click()  # wrong on Q2 once back online
            with page.expect_response(lambda r: "/autosave" in r.url and r.status == 200):
                page.get_by_role("button", name="Previous (P)").click()

            # Submit attempt & verify Solutions / Result page (key auto-applied)
            att_id = page.evaluate("Number(window.location.hash.split('/').pop())")
            sub_ok = page.evaluate(
                f"""(async () => {{
                    const det = await api.get('/api/attempts/{att_id}');
                    const qs = det.questions || [];
                    await api.post('/api/attempts/{att_id}/submit', {{
                        responses: [
                            {{ question_id: qs[0].id, chosen_option: 'B', rev: 50 }},
                            {{ question_id: qs[1].id, chosen_option: 'C', rev: 51 }}
                        ]
                    }});
                    return true;
                }})()"""
            )
            assert sub_ok is True
            page.evaluate("window.location.hash = '#/solutions'")
            page.wait_for_selector("text=Answers & Solutions", timeout=10000)
            page.wait_for_selector("text=Score:", timeout=10000)

            # 5. Error analysis tabs (1h/2h/3h) & Retry mode
            page.evaluate("window.location.hash = '#/errors'")
            page.wait_for_selector("text=Error Analysis Notebook", timeout=10000)
            page.wait_for_selector("text=Speed of light?", timeout=10000)
            for tab_lbl in ("1 Hour Errors", "2 Hour Errors", "3 Hour Errors", "All Errors"):
                page.get_by_role("button", name=tab_lbl).click()
            retry_btn = page.locator("button:has-text('Retry Mode')")
            retry_btn.wait_for(state="visible", timeout=5000)
            retry_btn.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)

            # 6. Mobile viewport check (390x844)
            page.set_viewport_size({"width": 390, "height": 844})
            page.evaluate("window.location.hash = '#/'")
            page.wait_for_selector("text=Tests Taken", timeout=10000)

            # 7. Two-user isolation: User B cannot see Alice's exam
            ctx_b = browser.new_context(viewport={"width": 1280, "height": 860})
            page_b = ctx_b.new_page()
            page_b.goto(base_url, wait_until="networkidle")
            page_b.wait_for_selector("#authUsername")
            page_b.get_by_role("button", name="Sign Up").click()
            page_b.wait_for_selector("button:has-text('Create Account')")
            page_b.fill("#authUsername", "e2e_bob")
            page_b.fill("#authPassword", "BobStrong123!")
            if page_b.locator("#authInvite").is_visible():
                page_b.fill("#authInvite", "TESTINVITE")
            page_b.get_by_role("button", name="Create Account").click()
            page_b.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_b = page_b.get_by_role("button", name="Skip Tour")
            if skip_b.is_visible(timeout=4000):
                skip_b.click()
            page_b.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page_b.wait_for_selector("text=Test Library", timeout=10000)
            assert page_b.locator("text=E2E V1 Mock").count() == 0

            ctx_a.close()
            ctx_b.close()
            browser.close()
    finally:
        server.shutdown()

