"""Part 5 Playwright, PyMuPDF & Axe-Core E2E Tests for My Arena Deep Analysis, 10 Charts & Progress Card."""

from __future__ import annotations

import os
import threading

import fitz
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


def test_arena_part5_deep_analysis_charts_progress_card_pdf_privacy_and_axe(app):
    """Verify lazy Chart.js load, Progress Card, 10 Okabe-Ito charts + table fallback, 7d/30d/90d switch, insights, PDF export (PyMuPDF), privacy & axe Light/Dark."""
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
            page.on("request", lambda req: requested_urls.append(req.url))

            _register_and_login(page, base_url, "arena_p5_user")

            # Seed sample Arena study activity via app api wrapper (includes CSRF header)
            page.evaluate(
                """async () => {
                    const sub = (await api.post('/api/arena/subjects', {name: 'Linear Algebra', color: '#0072B2'})).subject;
                    const today = new Date().toISOString().slice(0, 10);
                    const tk = (await api.post('/api/arena/tasks', {title: 'SVD Decomposition Drill', date: today, subject_id: sub.id, est_minutes: 45})).task;
                    await api.patch('/api/arena/tasks/' + tk.id, {status: 'done', actual_minutes: 40});
                    await api.post('/api/arena/timelogs', {subject_id: sub.id, task_id: tk.id, minutes: 40, source: 'timer'});
                    await api.post('/api/arena/notes', {local_date: today, title: 'Eigenvalue Notes', content_md: 'Great session', mood: 5, energy: 4});
                }"""
            )

            page.goto(f"{base_url}/#/arena", wait_until="networkidle")
            page.wait_for_selector("#arenaRoot")

            # Lazy-load check: Chart.js and ArenaAnalysisTab.js should NOT load on Today tab
            assert not any("ArenaAnalysisTab.js" in u for u in requested_urls)
            assert not any("chart.umd.min.js" in u for u in requested_urls)

            # Switch to Progress tab (formerly Analysis)
            page.get_by_role("tab", name="Progress").click()
            page.wait_for_selector("#arenaProgressCard", timeout=12000)
            assert any("ArenaAnalysisTab.js" in u for u in requested_urls)
            assert any("chart.umd.min.js" in u for u in requested_urls)

            # Verify Progress Card KPIs + SVG ring + Insights + Private Achievements
            card_text = page.locator("#arenaProgressCard").inner_text()
            assert "100%" in card_text
            assert "1/1" in card_text
            assert page.locator("#arenaProgressCard svg circle").count() == 2
            assert "Smart Insights" in page.locator("#arenaAnalysisTab").inner_text()
            assert "Personal Achievements" in page.locator("#arenaAnalysisTab").inner_text()

            # Verify all 10 chart cards render canvases cleanly when scrolled into view
            chart_cards = page.locator("[data-chart-id]")
            assert chart_cards.count() == 10
            for idx in range(10):
                card = chart_cards.nth(idx)
                card.scroll_into_view_if_needed()
                page.wait_for_timeout(80)
                box = card.locator("canvas").bounding_box()
                assert box and box["width"] > 100 and box["height"] > 100

            # Axe check on Desktop Light (charts active)
            _assert_zero_axe(axe, page, "Arena Part 5 Desktop Light")

            # Toggle Accessible Tables and verify 10 accessible tables + zero axe violations
            page.get_by_role("button", name="Accessible Tables").click()
            page.wait_for_selector("#arenaAnalysisTab table", timeout=5000)
            assert page.locator("#arenaAnalysisTab table").count() == 10
            _assert_zero_axe(axe, page, "Arena Part 5 Accessible Tables Light")

            # Toggle back to Chart View & switch ranges 7d -> 90d
            page.get_by_role("button", name="Chart View").click()
            page.get_by_role("button", name="7d").click()
            page.wait_for_selector("text=Performance Charts (7 Days)", timeout=8000)
            page.get_by_role("button", name="90d").click()
            page.wait_for_selector("text=Performance Charts (90 Days)", timeout=8000)

            # Desktop Dark + Mobile 390x844 Light & Dark axe checks
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 5 Desktop Dark")

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 5 Mobile Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(200)
            _assert_zero_axe(axe, page, "Arena Part 5 Mobile Light")

            # Download Progress Report PDF -> verify print frame srcdoc & PyMuPDF PDF rendering
            page.set_viewport_size({"width": 1440, "height": 900})
            page.evaluate("window.print = () => {};")
            page.get_by_role("button", name="Download Progress Report PDF").click()
            iframe = page.locator("iframe[title='Arena Progress Report Print Frame']")
            iframe.wait_for(state="attached", timeout=10000)
            srcdoc = iframe.get_attribute("srcdoc") or ""
            assert "My Arena Progress Report" in srcdoc
            assert "Linear Algebra" in srcdoc

            # Render Progress Report HTML into real PDF via Playwright and verify text with PyMuPDF
            pdf_page = ctx.new_page()
            pdf_page.set_content(srcdoc, wait_until="load")
            pdf_bytes = pdf_page.pdf(format="A4", print_background=True)
            pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            extracted = "\n".join(pg.get_text("text") for pg in pdf_doc)
            assert "my arena progress report" in extracted.lower()
            assert "Linear Algebra" in extracted
            assert "Peak Focus Window" in extracted
            pdf_doc.close()
            pdf_page.close()

            # Privacy check from second user
            ctx2 = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            p2 = ctx2.new_page()
            _register_and_login(p2, base_url, "arena_p5_other")
            other_analytics = p2.evaluate(
                """async () => {
                    const r = await fetch('/api/arena/analytics?days=30');
                    return r.json();
                }"""
            )
            assert other_analytics["kpis"]["tasks_total"] == 0
            assert other_analytics["subject_focus"] == []

            ctx.close()
            ctx2.close()
            browser.close()
    finally:
        server.shutdown()
