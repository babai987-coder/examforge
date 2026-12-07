"""Part 4 Playwright & Axe-Core E2E Tests for My Arena Manifestation & Daily Quick Note Box."""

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
    assert not violations, f"Axe violations on {label}: {[(v.get('id'), v.get('nodes', [{}])[0].get('html'), v.get('nodes', [{}])[0].get('failureSummary')) for v in violations]}"


def _register_and_login(page, base_url: str, username: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.get_by_role("button", name="Sign Up").click()
    page.fill("#authUsername", username)
    page.fill("#authPassword", "ArenaPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=12000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_arena_part4_manifestation_notes_xss_pdf_privacy_and_axe(app):
    """Verify lazy Manifest tab, Goals/Milestones, Affirmations, Vision slideshow, Quick Note autosave, XSS neutralization, Notes->PDF handoff, privacy & axe Light/Dark."""
    axe = axe_mod.Axe()

    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()

            requested_urls: list[str] = []
            page_errors: list[str] = []
            page.on("request", lambda req: requested_urls.append(req.url))
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("console", lambda msg: page_errors.append(f"[{msg.type}] {msg.text}") if msg.type in ("error", "warning") else None)

            _register_and_login(page, base_url, "arena_p4_user")
            page.goto(f"{base_url}/#/arena", wait_until="networkidle")
            page.wait_for_selector("#arenaRoot")

            # Lazy-load check: ArenaManifestTab.js should NOT have loaded on Today tab
            assert not any("ArenaManifestTab.js" in u for u in requested_urls)

            # Switch to Manifest tab (separate from Notes in Prompt 21 Part 2)
            page.get_by_role("tab", name="Manifest").click()
            page.wait_for_selector("#arenaManifestTab", timeout=10000)
            assert any("ArenaManifestTab.js" in u for u in requested_urls)

            # 1. Goals + Milestones (Add Goal sheet + Detail sheet)
            page.click("#arenaOpenAddGoalBtn")
            page.wait_for_selector("#arenaGoalTitle", timeout=5000)
            page.fill("#arenaGoalTitle", "Master Dynamic Programming")
            page.get_by_role("button", name="More options (metric, target, why)").click()
            page.fill("#arenaGoalWhy", "Core topic for high score")
            page.fill("#arenaGoalTarget", "5")
            page.locator("form button[type='submit']:has-text('Add Goal')").click()
            page.wait_for_selector("text=Master Dynamic Programming")
            page.get_by_role("button", name="+1 increment Master Dynamic Programming").click()
            page.wait_for_selector("text=1/5")

            page.get_by_role("button", name="Open details for Master Dynamic Programming").click()
            page.wait_for_selector("#arenaMilestoneInput", timeout=5000)
            page.fill("#arenaMilestoneInput", "Solve 10 knapsack variants")
            page.get_by_role("button", name="Add Step").click()
            page.wait_for_selector("text=Solve 10 knapsack variants")
            page.get_by_role("button", name="Close panel").click()

            # 2. Affirmation Hero + Manage Sheet + Repeat
            page.click("#arenaManageAffBtn")
            page.wait_for_selector("#arenaAffInput", timeout=5000)
            page.fill("#arenaAffInput", "I verify recurrence transitions calmly.")
            page.get_by_role("button", name="Save", exact=True).click()
            page.wait_for_selector("text=I verify recurrence transitions calmly.")
            page.get_by_role("button", name="Close panel").click()
            page.locator("button:has-text('Said it 0/10')").click()
            page.wait_for_selector("text=Said it 1/10")

            # 3. Vision card Sheet + Slideshow + Axe on Modal
            page.click("#arenaOpenAddVisionBtn")
            page.wait_for_selector("#arenaVisionTitle", timeout=5000)
            page.fill("#arenaVisionTitle", "Top 100 All India Rank")
            page.fill("#arenaVisionCaption", "Consistent daily execution")
            page.get_by_role("button", name="Add Card").click()
            page.wait_for_selector("text=Top 100 All India Rank")

            page.get_by_role("button", name="Visualize (5 min)").click()
            page.wait_for_selector("role=dialog[name='Visualization Slideshow']")
            _assert_zero_axe(axe, page, "Arena Part 4 Slideshow Modal Light")
            page.get_by_role("button", name="Done").click()

            _assert_zero_axe(axe, page, "Arena Manifest Desktop Light")

            # 4. Notes tab: Compact Composer -> focus expands -> Mood faces & 3-step Energy -> XSS -> 1s Autosave -> <ef-rich>
            page.get_by_role("tab", name="Notes").click()
            page.wait_for_selector("#arenaQuickNoteTitle", timeout=8000)
            page.focus("#arenaQuickNoteTitle")
            page.wait_for_selector("#arenaNoteBody", timeout=5000)
            page.fill("#arenaQuickNoteTitle", "DP Reflection Session")
            page.locator("button[aria-label^='Mood 5 out of 5']").click()
            page.get_by_role("button", name="Energy Full").click()
            page.get_by_role("button", name="Tags, linked mistakes & photos").click()
            page.fill("#arenaNoteTagsInput", "dp, reflection")
            page.fill(
                "#arenaNoteBody",
                "Reviewed **$O(n)$** space optimization & $E = mc^2$.\n\n<script>window.__arenaNoteXss = 999;</script>",
            )
            # Wait >1.1s for 1s debounced autosave
            page.wait_for_selector("text=Saved", timeout=6000)
            page.wait_for_selector("text=DP Reflection Session")

            # Ensure XSS script tag never executed
            assert page.evaluate("() => window.__arenaNoteXss") is None

            # Verify axe on Desktop Light
            _assert_zero_axe(axe, page, "Arena Part 4 Desktop Light")

            # Toggle Dark theme & verify axe on Desktop Dark
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 4 Desktop Dark")

            # Mobile 390x844 Light & Dark check
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 4 Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 4 Mobile Light")

            # Send Note to Notes -> PDF
            page.set_viewport_size({"width": 1440, "height": 900})
            page.get_by_role("button", name="Send to Notes -> PDF").click()
            page.wait_for_selector("#notesMdInput", timeout=12000)
            page.wait_for_timeout(300)
            editor_val = page.locator("#notesMdInput").input_value()
            assert "DP Reflection Session" in editor_val
            assert "space optimization" in editor_val

            # 5. Owner-only privacy check from second user context
            ctx2 = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page2 = ctx2.new_page()
            _register_and_login(page2, base_url, "arena_p4_intruder")
            other_notes = page2.evaluate(
                """async () => {
                    const r = await fetch('/api/arena/notes');
                    return r.json();
                }"""
            )
            assert other_notes.get("notes") == []
            other_goals = page2.evaluate(
                """async () => {
                    const r = await fetch('/api/arena/goals');
                    return r.json();
                }"""
            )
            assert other_goals.get("goals") == []

            ctx.close()
            ctx2.close()
            browser.close()
    finally:
        server.shutdown()

