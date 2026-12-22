"""Playwright & axe-core UI tests for Section A: Submit unlock countdown, transition, clock skew, and Settings/Review controls."""

from __future__ import annotations

import os
import threading
from datetime import timedelta
from pathlib import Path

import pymupdf
import pytest
from werkzeug.serving import make_server

from app import create_app
from models import Attempt, db, utcnow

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


def _signup(page, base_url: str, username: str = "pw_unlock"):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')")
    page.fill("#authUsername", username)
    page.fill("#authPassword", "UnlockPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_submit_unlock_ui_boundaries_transition_skew_and_axe(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_unlock.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-unlock-secret",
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
            ctx = browser.new_context(viewport={"width": 1280, "height": 860})
            page = ctx.new_page()
            _signup(page, base_url)

            # 1. Settings: default_submit_unlock_minutes input works & passes axe
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#setSubmitUnlock", timeout=10000)
            assert page.locator("#setSubmitUnlock").input_value() == "10"
            _assert_zero_axe(axe, page, "SettingsView")

            # 2. Import V1 PDF & check Review/Edit screen has Submit Unlock (min) field
            v1_pdf = tmp_path / "unlock_sample.pdf"
            doc = pymupdf.open()
            p_pdf = doc.new_page()
            for idx, ln in enumerate([
                "EXAM TITLE: UI Unlock Paper",
                "EXAM TYPE: 1 HOUR",
                "TOTAL QUESTIONS: 1",
                "MARKS PER CORRECT: 4.0",
                "NEGATIVE MARKING: 1.0",
                "Q1. Capital of Japan?",
                "A) Kyoto",
                "B) Tokyo",
                "C) Osaka",
                "D) Kobe",
            ]):
                p_pdf.insert_text((50, 50 + idx * 16), ln, fontsize=10)
            doc.save(str(v1_pdf))
            doc.close()

            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(v1_pdf))
            page.wait_for_selector("#reviewSubmitUnlock", timeout=15000)
            assert page.locator("#reviewSubmitUnlock").input_value() == "10"
            _assert_zero_axe(axe, page, "Review/Edit Screen")
            page.get_by_role("button", name="Publish Test (1 Qs)").click()
            page.wait_for_selector("text=UI Unlock Paper", timeout=10000)

            # Start the exam
            page.locator(".ef-card:has-text('UI Unlock Paper') button:has-text('Start')").first.click()
            page.wait_for_selector("#submitTestBtn", timeout=10000)
            att_id = page.evaluate("Number(window.location.hash.split('/').pop())")

            # 3. DB ends_at = now + 601s -> locked initially, then unlocks naturally past 599s
            with app.app_context():
                att = db.session.get(Attempt, att_id)
                att.ends_at = utcnow() + timedelta(seconds=601)
                db.session.commit()

            page.reload(wait_until="networkidle")
            btn = page.locator("#submitTestBtn")
            btn.wait_for(state="visible", timeout=10000)
            assert btn.is_disabled()
            assert btn.get_attribute("aria-disabled") == "true"
            assert "Submit unlocks in 00:" in (btn.text_content() or "")
            _assert_zero_axe(axe, page, "ExamRunner (Submit Locked)")

            # Leaving / keyboard shortcuts while locked never submit
            page.keyboard.press("Enter")
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("text=Test Library", timeout=10000)
            with app.app_context():
                assert db.session.get(Attempt, att_id).status == "in_progress"

            # Wait briefly or reload at now + 602s to watch tick unlock naturally
            with app.app_context():
                att = db.session.get(Attempt, att_id)
                att.ends_at = utcnow() + timedelta(seconds=602)
                db.session.commit()

            page.goto(f"{base_url}/#/exam/{att_id}", wait_until="networkidle")
            page.wait_for_selector("#submitTestBtn", timeout=10000)
            assert page.locator("#submitTestBtn").is_disabled()

            # Wait for client countdown to cross the 600s boundary (~2-3s)
            page.wait_for_function(
                "() => { const b = document.getElementById('submitTestBtn'); return b && !b.disabled && b.getAttribute('aria-disabled') === 'false'; }",
                timeout=8000,
            )
            assert "Submit Test" in (page.locator("#submitTestBtn").text_content() or "")
            assert "Submit button is now unlocked" in (page.locator("#submitUnlockLive[aria-live='polite']").text_content() or "")

            # 4. Reload directly at ends_at = now + 599s -> starts immediately unlocked, no spurious crash
            with app.app_context():
                att = db.session.get(Attempt, att_id)
                att.ends_at = utcnow() + timedelta(seconds=599)
                db.session.commit()

            page.reload(wait_until="networkidle")
            page.wait_for_selector("#submitTestBtn", timeout=10000)
            assert not page.locator("#submitTestBtn").is_disabled()
            assert page.locator("#submitTestBtn").get_attribute("aria-disabled") == "false"

            # 5. Clock skew: client thinks unlocked, server rejects with 403 submit_locked -> resyncs gracefully
            with app.app_context():
                att = db.session.get(Attempt, att_id)
                att.ends_at = utcnow() + timedelta(seconds=720)
                db.session.commit()

            page.locator("#submitTestBtn").click()
            page.wait_for_selector("#confirmSubmitBtn", timeout=5000)
            _assert_zero_axe(axe, page, "Submit Confirm Modal")
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("text=Submit is still locked by server time", timeout=8000)
            page.wait_for_function(
                "() => { const b = document.getElementById('submitTestBtn'); return b && b.disabled && b.getAttribute('aria-disabled') === 'true'; }",
                timeout=5000,
            )

            # 6. Move DB ends_at to now + 300s (< unlock window) and submit cleanly via modal
            with app.app_context():
                att = db.session.get(Attempt, att_id)
                att.ends_at = utcnow() + timedelta(seconds=300)
                db.session.commit()

            page.reload(wait_until="networkidle")
            page.wait_for_selector("#submitTestBtn", timeout=10000)
            page.locator("#submitTestBtn").click()
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("text=Answers & Solutions", timeout=10000)

            # 7. Customize Timer on Publish screen (including clamping submit unlock) & verify live runner countdown
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(v1_pdf))
            page.wait_for_selector("#reviewDurationMin", timeout=15000)
            assert page.locator("#reviewDurationMin").input_value() == "60"
            page.fill("#reviewExamTitle", "Custom Timer Paper")
            page.fill("#reviewDurationMin", "5")
            page.locator("#reviewDurationMin").dispatch_event("change")
            page.wait_for_timeout(100)
            assert page.locator("#reviewSubmitUnlock").input_value() == "5"
            page.fill("#reviewDurationMin", "42")
            page.locator("#reviewDurationMin").dispatch_event("change")
            page.get_by_role("button", name="Publish Test (1 Qs)").click()
            page.wait_for_selector("text=Custom Timer Paper", timeout=10000)
            assert page.locator(".ef-card:has-text('Custom Timer Paper'):has-text('42 min')").count() == 1
            page.locator(".ef-card:has-text('Custom Timer Paper') button:has-text('Start')").first.click()
            page.wait_for_selector("#submitTestBtn", timeout=10000)
            timer_txt = page.locator(".ef-timer-pill").inner_text()
            assert ("41:" in timer_txt) or ("42:" in timer_txt), f"Unexpected timer text: {timer_txt}"

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

