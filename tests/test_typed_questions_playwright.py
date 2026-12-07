"""Playwright + axe-core tests for Section C UI: Settings, Review, Runner typed/multi-blank inputs, Solutions & Error overrides."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from app import create_app
from models import db

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str):
    res = axe.run(page)
    assert res.violations_count == 0, f"Axe violations on {label}:\n{res.generate_report()}"


def _signup(page, base_url: str, username: str = "pw_typed"):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')")
    page.fill("#authUsername", username)
    page.fill("#authPassword", "TypedPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_typed_questions_end_to_end_and_axe(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("MARKDOWN_IMPORT", "1")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_typed.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-typed-secret",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    axe = axe_mod.Axe()

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            _signup(page, base_url)

            # 1. Settings: toggle partial_blanks switch + axe
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#partialBlanksSet")
            page.check("#partialBlanksSet")
            page.get_by_role("button", name="Save Settings").click()
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "SettingsView")

            # 2. TakeTest: Paste Markdown with TITA numeric, Fill Blank (2 blanks), TITA text
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.get_by_role("button", name="Paste Markdown").click()
            md_text = "\n".join(
                [
                    "# Typed E2E Exam",
                    "SUBMIT UNLOCK: 0",
                    "",
                    "1. Find the exact integer answer for $21 \\times 2$.",
                    "2. Plants use ____ inside the ____.",
                    "3. [Type: tita] Name the organelle.",
                    "",
                    "## Answer Key",
                    "1. 42",
                    "2. photosynthesis ;; chloroplast | chloroplasts",
                    "3. mitochondria",
                ]
            )
            page.fill("#markdownQuestions", md_text)
            page.get_by_role("button", name="Parse Markdown").click()
            page.wait_for_selector("#review-q-1")

            # Verify type selector shows TITA (Typed Answer), no legacy 'numerical' option, plus marks override
            q1_type = page.get_by_label("Question 1 type")
            assert q1_type.input_value() == "tita"
            assert q1_type.locator("option[value='numerical']").count() == 0
            page.fill("#typeTitaPos", "3")
            page.fill("#typeTitaNeg", "0.5")
            page.fill("input[aria-label='Question 1 absolute tolerance']", "0.1")
            _assert_zero_axe(axe, page, "TakeTestView Review")

            page.get_by_role("button", name="Publish Test").click()
            page.wait_for_selector("h3:has-text('Typed E2E Exam')", timeout=10000)

            # 3. Start attempt & verify Runner typed UI
            card = page.locator(".ef-card", has_text="Typed E2E Exam").first
            card.get_by_role("button", name="Start Test").click()
            page.wait_for_selector("label:has-text('Blank 1')")

            # No option cards rendered for typed question
            assert page.locator(".ef-option-card").count() == 0
            b1 = page.get_by_label("Blank 1")
            assert b1.get_attribute("inputmode") == "decimal"
            assert b1.get_attribute("autocomplete") == "off"
            assert b1.get_attribute("autocapitalize") == "off"
            assert b1.get_attribute("spellcheck") == "false"
            assert b1.get_attribute("maxlength") == "500"

            # Typing shortcut letter 'n' inside input must NOT navigate away from Question 1
            b1.click()
            b1.type("n")
            assert "Question 1" in page.locator("body").inner_text()
            page.wait_for_timeout(350)
            page.get_by_role("button", name="Clear (C)").click()
            assert b1.input_value() == ""
            b1.fill("42")
            page.wait_for_timeout(350)
            _assert_zero_axe(axe, page, "ExamRunnerView Typed Q1")

            # Navigate to Q2 (2 blanks)
            page.get_by_role("button", name="Save & Next (N)").click()
            page.wait_for_selector("label:has-text('Blank 2')")
            page.get_by_label("Blank 1").fill("photosynthesis")
            page.get_by_label("Blank 2").fill("chloroplasts")
            page.wait_for_timeout(350)
            _assert_zero_axe(axe, page, "ExamRunnerView Multi-Blank Q2")

            # Navigate to Q3 (text TITA) and enter alternative "powerhouse"
            page.get_by_role("button", name="Save & Next (N)").click()
            page.wait_for_selector("label:has-text('Blank 1')")
            q3_b1 = page.get_by_label("Blank 1")
            assert q3_b1.get_attribute("inputmode") == "text"
            q3_b1.fill("powerhouse")
            page.wait_for_timeout(350)

            page.locator("#submitTestBtn").click()
            page.wait_for_selector("#confirmSubmitBtn")
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_url("**/#/solutions**", timeout=10000)
            page.wait_for_selector("text=Your answer:")

            # 4. SolutionsView: verify Your answer vs Correct answer(s), Add alternative + Override + axe
            assert page.get_by_text("Your answer:").count() >= 3
            assert page.get_by_text("Correct answer(s):").count() >= 3
            _assert_zero_axe(axe, page, "SolutionsView")

            page.get_by_role("button", name="Add my answer as an accepted alternative").click()
            page.wait_for_selector("text=10 / 10", timeout=10000)

            # Override Q3 to incorrect so it appears in Error Notebook for ErrorNotebook UI verification
            page.locator(".ef-card", has_text="Name the organelle").get_by_role("button", name="Mark my answer incorrect").click()
            page.wait_for_timeout(400)

            # 5. ErrorNotebookView: expand compact card, verify buttons + mark my answer correct + axe
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=Your answer:")
            page.locator(".ef-err-expand-btn").first.click()
            assert page.get_by_role("button", name="Mark my answer correct").is_visible()
            assert page.get_by_role("button", name="Add my answer as an accepted alternative").is_visible()
            _assert_zero_axe(axe, page, "ErrorNotebookView")

            page.get_by_role("button", name="Mark my answer correct").click()
            page.wait_for_selector("text=No mistakes found", timeout=10000)

            browser.close()
    finally:
        server.shutdown()
