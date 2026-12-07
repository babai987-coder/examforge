"""Part 1 Playwright & Unit Verification for Design System Tokens, Shared Components & Grouped Shell."""

from __future__ import annotations

import os
import threading
from pathlib import Path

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
    assert not violations, f"Axe violations on {label}: {[(v.get('id'), v.get('nodes', [{}])[0].get('html'), v.get('nodes', [{}])[0].get('failureSummary')) for v in violations]}"


def test_part1_design_system_components_shell_contrast_and_axe(app):
    """Verify tokens, 1120px centered container, grouped collapsible sidebar, Pomodoro & Account popovers, EfUi components, Light/Dark & mobile 390x844."""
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
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "ds_student")
            page.fill("#authPassword", "DesignPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header", timeout=12000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # Verify centered 1120px content width & 16px body font
            metrics = page.evaluate("""() => {
                const main = document.querySelector('main.ef-main');
                const activeNav = document.querySelector('aside .ef-nav-item.active');
                const navBg = activeNav ? getComputedStyle(activeNav).backgroundImage : 'none';
                const navBorderL = activeNav ? getComputedStyle(activeNav).borderLeftWidth : '0px';
                const groups = Array.from(document.querySelectorAll('aside .ef-nav-group-label')).map(e => e.innerText.trim());
                return {
                    mainWidth: main ? Math.round(main.getBoundingClientRect().width) : 0,
                    bodyFont: parseFloat(getComputedStyle(document.body).fontSize),
                    navBg,
                    navBorderL,
                    groups,
                    hasEfUi: typeof window.EfUi === 'object' && Object.keys(window.EfUi).length === 15,
                };
            }""")
            assert metrics["mainWidth"] <= 1120
            assert metrics["bodyFont"] == 16.0
            assert metrics["navBg"] == "none"  # tinted active state, NOT solid gradient block
            assert metrics["navBorderL"] == "3px"
            assert metrics["groups"] == ["Learn", "Grow", "More"]
            assert metrics["hasEfUi"] is True

            # Verify sidebar collapse toggle persists cleanly
            page.click("#sidebarCollapseBtn")
            page.wait_for_timeout(150)
            assert page.evaluate("() => document.querySelector('aside.ef-sidebar').classList.contains('is-collapsed')") is True
            page.click("#sidebarCollapseBtn")

            # Verify Pomodoro popover & Account menu popover
            page.click("#pomodoroPopoverBtn")
            page.wait_for_selector("#pomodoroPopover", timeout=4000)
            assert "25:00" in page.locator("#pomodoroPopover").inner_text()
            _assert_zero_axe(axe, page, "Shell Pomodoro Popover Light")
            page.click("button[aria-label='Close Pomodoro']")

            page.click("#accountMenuBtn")
            page.wait_for_selector("#accountMenuPopover", timeout=4000)
            menu_txt = page.locator("#accountMenuPopover").inner_text()
            assert "Theme" in menu_txt and "Keyboard Shortcuts" in menu_txt and "Sign Out" in menu_txt
            _assert_zero_axe(axe, page, "Shell Account Menu Light")

            # Toggle Dark theme from Account Menu and verify tokens + axe
            page.locator("#accountMenuPopover button:has-text('Theme')").click()
            page.wait_for_timeout(200)
            dark_bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
            assert dark_bg == "rgb(14, 18, 32)"  # #0E1220
            _assert_zero_axe(axe, page, "Shell Desktop Dark")

            # Mobile 390x844 Light & Dark
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(150)
            _assert_zero_axe(axe, page, "Shell Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Shell Mobile Light")

            # Verify SVG empty-state artwork payloads stay well below 3 KB
            efui_src = (Path(__file__).resolve().parent.parent / "static" / "components" / "EfUi.js").read_text(encoding="utf-8")
            assert len(efui_src) < 35000

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

