"""Playwright + axe-core verification for Part 2 UI gaps: Settings marks-by-type, Review typed & alternatives editor, shuffle UI, offline outbox replay, Retry Mode typed, Markdown toggle."""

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


def _signup(page, base_url: str, username: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')")
    page.fill("#authUsername", username)
    page.fill("#authPassword", "Part2Pass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_part2_markdown_default_off_in_ui(tmp_path: Path, monkeypatch):
    """When MARKDOWN_IMPORT is off (default), Paste Markdown button is hidden on Take Test."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.delenv("MARKDOWN_IMPORT", raising=False)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_md_off.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-md-off",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            page = browser.new_page(viewport={"width": 1280, "height": 850})
            _signup(page, base_url, "mdoff_user")
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("text=Upload 1 Hour Test Question Paper")
            assert page.get_by_role("button", name="Paste Markdown").count() == 0
            _assert_zero_axe(axe_mod.Axe(), page, "TakeTest MARKDOWN_IMPORT=0")
            browser.close()
    finally:
        server.shutdown()


def test_part2_ui_typed_settings_review_shuffle_outbox_solutions_retry_and_axe(tmp_path: Path, monkeypatch):
    """End-to-end UI: Settings marks-by-type & submit unlock, Review typed & alternatives editor, Shuffle UI, Offline Outbox replay, Solutions section totals, Error Notebook Retry."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("MARKDOWN_IMPORT", "1")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_p2.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-p2-ui",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            axe = axe_mod.Axe()
            _signup(page, base_url, "pw_p2_user")

            # 1) Settings: set default_submit_unlock_minutes=0, TITA +6/-0.5, Fill Blank +8/-0
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#setSubmitUnlock")
            page.fill("#setSubmitUnlock", "0")
            page.fill("#setTitaPos", "6")
            page.fill("#setTitaNeg", "0.5")
            page.fill("#setFillPos", "8")
            page.fill("#setFillNeg", "0")
            page.get_by_role("button", name="Save Settings").click()
            page.wait_for_selector("text=Settings saved", timeout=5000)
            _assert_zero_axe(axe, page, "Settings marks-by-type")

            page.reload(wait_until="networkidle")
            page.wait_for_selector("#setTitaPos")
            assert page.input_value("#setTitaPos") == "6"
            assert page.input_value("#setSubmitUnlock") == "0"

            # 2) Take Test -> Paste Markdown -> Review & Fix typed fields & Accepted Alternatives
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.get_by_role("button", name="Paste Markdown").click()
            page.fill(
                "#markdownQuestions",
                (
                    "# Shuffle & Typed UI\n\n"
                    "## Physics\n"
                    "Q1. Choose Beta.\n"
                    "A) Alpha\n"
                    "B) Beta\n"
                    "C) Gamma\n"
                    "D) Delta\n\n"
                    "## Chemistry\n"
                    "Q2. [Type: TITA] Capital of France?\n\n"
                    "Q3. [Type: FILL] Symbols for sodium _____ and chlorine _____.\n\n"
                    "## Answer Key\n"
                    "1. B\n"
                    "2. Paris\n"
                    "3. Na ;; Cl\n"
                ),
            )
            page.get_by_role("button", name="Parse Markdown").click()
            page.wait_for_selector("text=Review & Fix Extracted Questions", timeout=10000)

            # Use accepted alternatives editor on Q2
            page.fill('input[aria-label="Add alternative answer for Q2"]', "City of Light")
            page.locator('#review-q-2 button:has-text("+ Alt")').click()
            assert page.locator('#review-q-2:has-text("City of Light")').count() >= 1
            assert page.input_value('input[aria-label="Question 2 correct answer"]') == "Paris | City of Light"

            # Enable Shuffle Options & inspect typed controls
            page.check("#shufO")
            assert page.locator('select[aria-label="Question 2 type"]').is_visible()
            assert page.locator('select[aria-label="Question 2 answer kind"]').is_visible()
            assert page.locator('input[aria-label="Question 3 blank count"]').is_visible()
            assert page.locator('input[aria-label="Question 2 positive marks override"]').is_visible()
            _assert_zero_axe(axe, page, "Review typed & alternatives editor")

            page.get_by_role("button", name="Publish Test (3 Qs)").click()
            page.wait_for_selector("text=Shuffle & Typed UI", timeout=10000)

            # 3) Start Test -> verify shuffle & offline outbox replay
            page.locator('.ef-card:has-text("Shuffle & Typed UI") button:has-text("Start Test")').click()
            page.wait_for_selector("text=Q 1 of 3", timeout=10000)

            # Click option whose text is "Beta" (canonical key B, regardless of display slot)
            opt_beta = page.locator('.ef-option-card:has-text("Beta")')
            assert opt_beta.get_attribute("data-canonical-key") == "B"
            opt_beta.click()
            page.get_by_role("button", name="Save & Next (N)").click()
            page.wait_for_selector("text=Q 2 of 3", timeout=5000)

            # Go offline, type alternative answer "City of Light", allow autosave/outbox queueing, then reconnect!
            context.set_offline(True)
            tita_input = page.locator("input[id^='typedBlank-']").first
            tita_input.fill("City of Light")
            page.wait_for_timeout(1200)
            context.set_offline(False)
            page.evaluate("window.dispatchEvent(new Event('online'))")
            page.wait_for_timeout(1200)

            # Navigate to Q3 and type WRONG answer so it enters Error Notebook
            page.get_by_role("button", name="Save & Next (N)").click()
            page.wait_for_selector("text=Q 3 of 3", timeout=5000)
            blanks = page.locator("input[id^='typedBlank-']")
            blanks.nth(0).fill("K")
            blanks.nth(1).fill("Br")

            # Submit
            page.locator("#submitTestBtn").click()
            page.wait_for_selector("#confirmSubmitBtn", timeout=5000)
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("text=Answers & Solutions", timeout=10000)

            # Verify Solutions displays section totals & typed answers cleanly
            page.wait_for_selector("text=Physics:", timeout=5000)
            page.wait_for_selector("text=Chemistry:", timeout=5000)
            page.wait_for_selector("text=City of Light", timeout=5000)
            _assert_zero_axe(axe, page, "Solutions with section totals")

            # 4) Open Error Notebook, see Q3, launch Retry Mode, answer Q3 right ("Na" / "Cl")
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=Symbols for sodium", timeout=5000)
            _assert_zero_axe(axe, page, "Error Notebook with Fill Blank")
            page.locator('[data-testid="retry-mode-btn"]').click()
            page.wait_for_selector("text=Q 1 of 1", timeout=10000)
            retry_blanks = page.locator("input[id^='typedBlank-']")
            retry_blanks.nth(0).fill("Na")
            retry_blanks.nth(1).fill("Cl")
            page.locator("#submitTestBtn").click()
            page.wait_for_selector("#confirmSubmitBtn", timeout=5000)
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("text=Answers & Solutions", timeout=10000)

            # Verify status changed to Revising (Revised) in Error Notebook
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector(".ef-err-expand-btn", timeout=5000)
            page.locator(".ef-err-expand-btn").first.click()
            page.wait_for_selector('[aria-label="Mastery status for Q3"]', timeout=5000)
            assert page.locator('[aria-label="Mastery status for Q3"] button[aria-pressed="true"]').inner_text().strip() == "Revising"
            browser.close()
    finally:
        server.shutdown()
