"""Playwright + axe-core tests for Section B: Review option editor, Runner A..J & 1..9 & 2-col layout, Solutions & Error Notebook."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from app import create_app
from models import Attempt, Exam, db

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


def _signup(page, base_url: str, username: str = "pw_varopt"):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')")
    page.fill("#authUsername", username)
    page.fill("#authPassword", "VarOptPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_variable_options_review_runner_solutions_errors_and_axe(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("MARKDOWN_IMPORT", "1")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_varopt.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-varopt-secret",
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

            # 1. Open Paste Markdown -> verify Review & Fix editor features (add/remove/reorder/1-click count/True-False)
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.get_by_role("button", name="Paste Markdown").click()
            md_sample = "\n".join(
                [
                    "# Review Option Editor Exam",
                    "SUBMIT UNLOCK: 0",
                    "",
                    "1. Earth is round.",
                    "A) Yes",
                    "B) No",
                    "C) Maybe",
                    "",
                    "2. Six options question:",
                    *[f"{c}) Opt {c}" for c in "ABCDEF"],
                    "",
                    "3. Ten options question:",
                    *[f"{c}) Ten {c}" for c in "ABCDEFGHIJ"],
                    "",
                    "## Answer Key",
                    "2. F",
                    "3. J",
                ]
            )
            page.locator("#markdownQuestions").fill(md_sample)
            page.get_by_role("button", name="Parse Markdown").click()
            page.wait_for_selector("text=Review & Fix Extracted Questions", timeout=10000)

            # Convert Q1 to True/False in one click
            q1_card = page.locator("#review-q-1")
            q1_card.get_by_role("button", name="Convert to True/False").click()
            assert q1_card.locator("input[aria-label^='Question 1 option ']").count() == 2
            assert q1_card.locator("input[aria-label='Question 1 option A']").input_value() == "True"
            assert q1_card.locator("input[aria-label='Question 1 option B']").input_value() == "False"
            # Select A as True/False answer, test reorder & add/remove on Q2
            q1_card.get_by_role("button", name="A", exact=True).click()

            q2_card = page.locator("#review-q-2")
            assert q2_card.locator("input[aria-label^='Question 2 option ']").count() == 6
            # One-click change option count to 7, fill G, move G up, then back to 6 cleanly
            q2_card.get_by_role("group", name="Set option count for question 2").get_by_role("button", name="7", exact=True).click()
            assert q2_card.locator("input[aria-label^='Question 2 option ']").count() == 7
            q2_card.locator("input[aria-label='Question 2 option G']").fill("Extra G")
            q2_card.locator("button[aria-label='Move option G up for question 2']").click()
            assert q2_card.locator("input[aria-label='Question 2 option F']").input_value() == "Extra G"
            q2_card.locator("button[aria-label='Remove option F from question 2']").click()
            assert q2_card.locator("input[aria-label^='Question 2 option ']").count() == 6
            _assert_zero_axe(axe, page, "Review/Edit Variable Options")

            page.get_by_role("button", name="Publish Test (3 Qs)").click()
            page.wait_for_selector("text=Review Option Editor Exam", timeout=10000)

            # 2. Launch exam -> verify runner renders exact counts, 2-col layout >=6, A..J & 1..9 keyboard shortcuts
            page.locator(".ef-card:has-text('Review Option Editor Exam') button:has-text('Start')").first.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)

            # Q1 (True/False -> 2 options, single-col)
            assert page.locator(".ef-option-card").count() == 2
            assert page.locator(".ef-options-grid-2col").count() == 0
            page.keyboard.press("a")  # selects True
            assert page.locator(".ef-option-card.selected").count() == 1

            # Q2 (6 options -> 2 columns on 1280px wide screen!)
            page.keyboard.press("n")
            page.wait_for_function("() => document.querySelectorAll('.ef-option-card').length === 6")
            assert page.locator(".ef-options-grid-2col").count() == 1
            boxes = page.locator(".ef-option-card").all()
            top0 = boxes[0].bounding_box()["y"]
            top1 = boxes[1].bounding_box()["y"]
            assert abs(top0 - top1) < 5  # side by side in 2 columns!

            # Press 5 -> selects 5th option (E)
            page.keyboard.press("5")
            assert boxes[4].get_attribute("aria-pressed") == "true"
            # Ctrl+A modifier ignored
            page.keyboard.press("Control+a")
            assert boxes[4].get_attribute("aria-pressed") == "true"

            # Q3 (10 options -> A..J, 2 columns)
            page.keyboard.press("n")
            page.wait_for_function("() => document.querySelectorAll('.ef-option-card').length === 10")
            _assert_zero_axe(axe, page, "ExamRunner 10 Options")
            page.keyboard.press("j")  # selects 10th option (J)
            assert page.locator(".ef-option-card").nth(9).get_attribute("aria-pressed") == "true"

            # Submit exam
            page.locator("#submitTestBtn").click()
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("text=Answers & Solutions", timeout=10000)
            page.wait_for_selector("text=Ten J", timeout=10000)
            _assert_zero_axe(axe, page, "SolutionsView 10 Options")

            # Verify Manual Key Grid displays all 10 buttons for Q3
            page.get_by_role("button", name="Manual Key Grid").click()
            page.wait_for_selector("[aria-label='Manual Answer Key Grid']", timeout=5000)
            assert page.locator("[aria-label='Manual Answer Key Grid'] button:has-text('J')").count() >= 1
            _assert_zero_axe(axe, page, "Manual Key Grid 10 Options")
            page.locator("[aria-label='Manual Answer Key Grid'] button[aria-label='Close modal']").click()

            # Error notebook shows Q2 (wrong: chose E, correct F) with all 6 options when expanded
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=Six options question:", timeout=10000)
            page.locator(".ef-err-expand-btn").first.click()
            assert page.locator("text=Opt F").is_visible()
            _assert_zero_axe(axe, page, "ErrorNotebookView Variable Options")

            # Verify shuffled attempt also renders cleanly
            with app.app_context():
                ex = Exam.query.filter_by(title="Review Option Editor Exam").first()
                ex.shuffle_options = True
                db.session.commit()
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("text=Review Option Editor Exam", timeout=10000)
            page.locator(".ef-card:has-text('Review Option Editor Exam') button:has-text('Start')").first.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)
            with app.app_context():
                att_cnt = Attempt.query.count()
                assert att_cnt == 2

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

