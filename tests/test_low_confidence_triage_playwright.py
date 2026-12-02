"""Playwright E2E & axe-core tests for Segment 3: Low-Confidence-First triage and in-test badges."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pymupdf
import pytest
from werkzeug.serving import make_server

from app import create_app

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")
Axe = axe_mod.Axe
sync_playwright = playwright.sync_playwright


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _build_triage_pdf(path: Path) -> None:
    """Create a PDF with 1 clean question and 3 low-confidence questions."""
    lines = [
        "EXAM TITLE: Triage Flow Mock",
        "TOTAL QUESTIONS: 4",
        "SUBMIT UNLOCK: 0",
        "Q1. What is the capital of France?",
        "A) London",
        "B) Paris",
        "C) Rome",
        "D) Berlin",
        "Q2. [FORMAT ISSUE: Source scan slightly blurred on Q2]",
        "Which planet is known as the Red Planet?",
        "A) Venus",
        "B) Mars",
        "C) Jupiter",
        "D) Saturn",
        "Q3. Choose synonym of Foist.",
        "A) Bestow",
        "[FORMAT ISSUE: Options B, C, and D obscured in source]",
        "Q4. [FORMAT ISSUE: Stray duplicate line from footer]",
        "Delete this noisy item?",
        "A) Yes",
        "B) No",
        "C) Maybe",
        "D) Skip",
        "=== ANSWER KEY ===",
        "1. B",
        "2. B",
        "3. A",
        "4. A",
    ]
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 44
    for line in lines:
        page.insert_text((44, y), line, fontsize=10)
        y += 14
    doc.save(str(path))
    doc.close()


def _assert_zero_axe(axe, page, label: str) -> None:
    results = axe.run(page)
    assert results.violations_count == 0, f"axe violations on {label}:\n{results.generate_report()}"


def test_low_confidence_triage_and_in_test_badge_e2e_and_axe(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("SECRET_KEY", "triage-e2e-secret-999")
    monkeypatch.setenv("PARSE_EXECUTOR", "inline")

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'triage_e2e.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "BACKUP_TEMP_DIR": str(tmp_path / "backups"),
            "RATELIMIT_ENABLED": False,
        }
    )

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    pdf_path = tmp_path / "triage_paper.pdf"
    _build_triage_pdf(pdf_path)

    axe = Axe()
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "triage_user")
            page.fill("#authPassword", "TriagePass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # 1) Upload PDF -> Stage 1 Low-Confidence Triage opens FIRST (Q1 is NOT shown yet!)
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(pdf_path))
            page.wait_for_selector("#lowConfTriageBanner", timeout=15000)

            assert page.locator("#review-q-1").count() == 0, "Clean Q1 must be hidden during Stage 1 Triage"
            assert page.locator("#review-q-2").is_visible()
            assert page.locator("#review-q-3").is_visible()
            assert page.locator("#review-q-4").is_visible()

            _assert_zero_axe(axe, page, "Stage 1 Low-Confidence Triage Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _assert_zero_axe(axe, page, "Stage 1 Low-Confidence Triage Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Action A: Take Q3 (only 1 option) As-Is
            page.locator("#review-q-3 .ef-triage-keep-btn").click()
            assert "Kept As-Is" in page.locator("#review-q-3").inner_text()

            # Action B: Delete noisy Q4
            page.locator("#review-q-4 .ef-triage-del-btn").click()
            assert page.locator("#review-q-4").count() == 0

            # Action C: Mark Q2 Fixed -> last pending item resolves and auto-advances to Stage 2 Full Review
            page.locator("#review-q-2 .ef-triage-fix-btn").click()
            page.wait_for_selector("#review-q-1", timeout=5000)

            assert page.locator("#lowConfTriageBanner").count() == 0
            assert "Fixed" in page.locator("#review-q-2").inner_text()
            assert "Kept As-Is" in page.locator("#review-q-3").inner_text()
            _assert_zero_axe(axe, page, "Stage 2 Full Review after Triage")

            # Also keep Q2 Low-Confidence via "Flag Low-Confidence Again" so Q2 can be answered wrongly & enter Error Notebook
            page.locator("#review-q-2 button:has-text('Flag Low-Confidence Again')").click()
            assert "Kept As-Is" in page.locator("#review-q-2").inner_text()

            # Publish (3 Qs: Q1 clean, Q2 low_conf with A..D, Q3 low_conf 1-option As-Is)
            page.get_by_role("button", name="Publish Test (3 Qs)").click()
            page.wait_for_selector(".ef-card:has-text('Triage Flow Mock')", timeout=10000)

            # 2) Take Exam -> verify Low Confidence badge & palette indicator ONLY on flagged Q2 & Q3
            page.locator(".ef-card:has-text('Triage Flow Mock') button:has-text('Start')").first.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)

            # Q1: clean, no Low Confidence badge
            assert page.locator(".badge:has-text('Low Confidence')").count() == 0
            page.locator(".ef-option-card").nth(1).click()  # Q1 B (correct)
            page.get_by_role("button", name="Save & Next (N)").click()

            # Q2: flagged, verify header badge, inline note, palette warning icon, Light & Dark axe
            page.wait_for_selector(".ef-lowconf-note", timeout=5000)
            assert page.locator(".badge:has-text('Low Confidence')").is_visible()
            assert page.locator(".ef-q-btn .ef-q-lowconf-icon").count() == 2  # Q2 & Q3 palette buttons
            _assert_zero_axe(axe, page, "ExamRunner Low Confidence Badge Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _assert_zero_axe(axe, page, "ExamRunner Low Confidence Badge Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Answer Q2 WRONG (A) so it lands in Error Notebook too, then visit Q3 (missing B..D options -> placeholder cards + auto crop)
            page.locator(".ef-option-card").nth(0).click()
            page.get_by_role("button", name="Save & Next (N)").click()
            page.wait_for_selector(".ef-option-card", timeout=5000)
            assert page.locator(".ef-option-card").count() == 4
            assert "(option text missing in the source PDF)" in page.locator(".ef-option-card").nth(1).inner_text()
            page.wait_for_selector("img[alt*='Question diagram']", timeout=5000)
            assert page.locator("img[alt*='Question diagram']").is_visible()
            assert page.locator(".badge:has-text('Low Confidence')").is_visible()

            page.get_by_role("button", name="Submit Test").click()
            page.wait_for_selector("#confirmSubmitBtn", timeout=5000)
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("h1:has-text('Answers & Solutions'), h2:has-text('Detailed Solutions'), .badge:has-text('Low Confidence')", timeout=10000)
            time.sleep(0.2)

            # 3) Verify SolutionsView shows Low Confidence badge on Q2 & Q3
            assert page.locator(".ef-card .badge:has-text('Low Confidence')").count() == 2
            _assert_zero_axe(axe, page, "SolutionsView Low Confidence Badge")

            # 4) Verify ErrorNotebookView shows Low Confidence badge on Q2 error entry
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector(".badge:has-text('Low Confidence')", timeout=10000)
            _assert_zero_axe(axe, page, "ErrorNotebookView Low Confidence Badge")

            browser.close()
    finally:
        server.shutdown()
