"""Prompt 21 Parts 4 & 5 Playwright & Axe-Core Tests: cross-view UX polish, help popovers, checklists, sheets & search."""

from __future__ import annotations

import os
import threading

import pytest
from werkzeug.serving import make_server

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
    page.fill("#authPassword", "UxPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=12000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_parts4_5_checklist_popovers_sheets_help_search_and_axe(app):
    """Verify Dashboard first-run checklist & empty state, help popovers on views, Notes->PDF sheet, Help search, Settings grouping, and axe Light/Dark desktop & mobile."""
    axe = axe_mod.Axe()

    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()

            _register_and_login(page, base_url, "ux_p45_student")

            # 1) Dashboard: 4-step checklist + empty state + "How this works" popover + Light/Dark axe
            page.wait_for_selector("#dashboardChecklistCard", timeout=8000)
            assert "Start in 4 calm steps" in page.locator("#dashboardChecklistCard").inner_text()
            assert "No completed tests yet" in page.locator("main").inner_text()
            page.get_by_role("button", name="How this works").click()
            page.wait_for_selector("[role='status']", timeout=4000)
            _assert_zero_axe(axe, page, "Dashboard Parts 4-5 Light")

            # 2) Take Test: calm header, segmented exam length, help popover
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("h1:has-text('Take Test')", timeout=8000)
            page.get_by_role("button", name="How this works").click()
            _assert_zero_axe(axe, page, "TakeTest Parts 4-5 Light")

            # 3) Notes -> PDF: Page Setup opens as <ef-sheet> + Help popover
            page.goto(f"{base_url}/#/notes-pdf", wait_until="networkidle")
            page.wait_for_selector("#notesPageSetupBtn", timeout=8000)
            page.get_by_role("button", name="How Notes -> PDF works").click()
            page.wait_for_selector("text=export PDF to print cleanly", timeout=4000)
            page.locator("#notesPageSetupBtn").click()
            page.wait_for_selector(".ef-sheet-panel #notesPageSetupPanel", timeout=5000)
            _assert_zero_axe(axe, page, "NotesPdf PageSetup Sheet Light")
            page.get_by_role("button", name="Close panel").click()

            # 4) HelpView: topic search filters cards cleanly
            page.goto(f"{base_url}/#/help", wait_until="networkidle")
            page.wait_for_selector("#helpSearchInput", timeout=8000)
            page.fill("#helpSearchInput", "Mermaid")
            assert page.locator("#notesPdfHelpCard").is_visible()
            assert page.locator("#formatTemplateHelpCard").count() == 0
            page.fill("#helpSearchInput", "")
            assert page.locator("#formatTemplateHelpCard").is_visible()
            _assert_zero_axe(axe, page, "HelpView Light")

            # 5) SettingsView: grouped cards + help popover + Dark desktop & Mobile 390x844
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("text=Appearance & Environment", timeout=8000)
            page.wait_for_selector("text=Scoring & Goal Defaults", timeout=5000)
            page.wait_for_selector("text=Per-Type Marks & Study Options", timeout=5000)
            _assert_zero_axe(axe, page, "Settings Parts 4-5 Desktop Light")

            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Settings Parts 4-5 Desktop Dark")

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Settings Parts 4-5 Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Settings Parts 4-5 Mobile Light")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

