"""Tests for Prompt 17 Part 2: <ef-rich> renderer, v-html lint guard, 42+ XSS payloads, axe a11y, and 60Q perf budget."""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from models import User, db

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _login_ui(page, base_url: str, username: str, password: str):
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#authUsername")
    page.fill("#authUsername", username)
    page.fill("#authPassword", password)
    page.locator("form button[type='submit']").click()
    page.wait_for_selector("header.ef-header, #navbarNav, nav", timeout=10000)


def test_lint_no_v_html_or_raw_innerhtml_outside_ef_rich():
    """Fail if any template or JS component uses v-html or raw innerHTML outside EfRich.js."""
    root = Path(__file__).resolve().parent.parent
    violations: list[str] = []
    targets = (
        list((root / "templates").glob("*.html"))
        + list((root / "static" / "components").glob("*.js"))
        + list((root / "static" / "js").glob("*.js"))
    )
    for fp in targets:
        txt = fp.read_text(encoding="utf-8", errors="replace")
        if "v-html" in txt:
            violations.append(f"{fp.name}: forbidden v-html directive found")
        if fp.name != "EfRich.js":
            for m in re.finditer(r"\.innerHTML\s*=", txt):
                line_no = txt[: m.start()].count("\n") + 1
                violations.append(f"{fp.name}:{line_no}: forbidden direct innerHTML assignment outside EfRich.js")
    assert not violations, "\n".join(violations)


XSS_PAYLOADS = [
    '<script>window.__xss=1</script>',
    '<SCRIPT SRC="https://evil.test/x.js"></SCRIPT>',
    '<img src=x onerror="window.__xss=2">',
    '<img src="invalid" onerror=window.__xss=3>',
    '<svg onload="window.__xss=4"></svg>',
    '<svg><script>window.__xss=5</script></svg>',
    '<svg><foreignObject><body onload="window.__xss=6"></body></foreignObject></svg>',
    '<svg><animate onbegin="window.__xss=7" attributeName="x"/></svg>',
    '<body onload="window.__xss=8">',
    '<iframe src="javascript:parent.window.__xss=9"></iframe>',
    '<iframe srcdoc="<script>parent.window.__xss=10</script>"></iframe>',
    '<object data="javascript:window.__xss=11"></object>',
    '<embed src="javascript:window.__xss=12">',
    '<details open ontoggle="window.__xss=13"><summary>x</summary></details>',
    '<video><source onerror="window.__xss=14"></video>',
    '<audio src=x onerror="window.__xss=15">',
    '<input onfocus="window.__xss=16" autofocus>',
    '<a href="javascript:window.__xss=17">click</a>',
    '<a href="JaVaScRiPt:window.__xss=18">click</a>',
    '<a href="data:text/html,<script>window.__xss=19</script>">click</a>',
    '[md link](javascript:window.__xss=20)',
    '[data link](data:text/html;base64,PHNjcmlwdD53aW5kb3cuX194c3M9MjE8L3NjcmlwdD4=)',
    '[vb link](vbscript:msgbox(1))',
    '![remote](https://evil.example/tracker.png)',
    '![svg data](data:image/svg+xml,<svg onload="window.__xss=22"/>)',
    '<div style="background:url(javascript:window.__xss=23)">x</div>',
    '<style>@import "https://evil.example/a.css";</style>',
    '<math><mtext><table><mglyph><style><!--</style><img title="--><img src=x onerror=window.__xss=24>">',
    '<form><math><mtext></form><form><mglyph><svg onload=window.__xss=25>',
    '<noscript><p title="</noscript><img src=x onerror=window.__xss=26>">',
    '<textarea><img src=x onerror=window.__xss=27></textarea>',
    '<title><img src=x onerror=window.__xss=28></title>',
    '```svg\n<svg onload="window.__xss=29"><script>window.__xss=30</script><foreignObject><div>hi</div></foreignObject></svg>\n```',
    '```mermaid\ngraph TD\nA-->B\nclick A "javascript:window.__xss=31"\n```',
    '```chart\n{"type":"line","labels":["a","b"],"datasets":[{"label":"L","data":[1,2]}],"onClick":"javascript:window.__xss=32"}\n```',
    '$\\href{javascript:window.__xss=33}{click}$',
    '$\\url{javascript:window.__xss=34}$',
    '$\\htmlClass{bad}{x} \\htmlData{x=1}{y}$',
    '{{constructor.constructor("window.__xss=35")()}}',
    '[[<a href="javascript:window.__xss=36">nested</a>]]',
    '<<script>script>window.__xss=37<</script>/script>',
    '<img/src="x"/onerror="window.__xss=38">',
    '<a href="  &#x6a;&#x61;&#x76;&#x61;&#x73;&#x63;&#x72;&#x69;&#x70;&#x74;:window.__xss=39">ent</a>',
    '<marquee onstart="window.__xss=40">hi</marquee>',
]


def test_part2_efrich_xss_suite_widgets_axe_and_60q_perf_playwright(app):
    """Test 44 XSS payloads, all STEM widgets, Light/Dark axe 0 violations, lazy loading, and 60Q < 1.5s budget."""
    assert len(XSS_PAYLOADS) >= 40
    srv = make_server("127.0.0.1", 0, app)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{srv.server_port}"

    try:
        with app.app_context():
            u = User(username="efrich_tester", is_admin=False, active=True, onboarding_done=True)
            u.set_password("StrongPass123!")
            db.session.add(u)
            db.session.commit()

        axe = axe_mod.Axe()
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 390, "height": 844})
            page = context.new_page()
            page_errors: list[str] = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            _login_ui(page, base_url, "efrich_tester", "StrongPass123!")

            mermaid_requests: list[str] = []
            page.on("request", lambda req: mermaid_requests.append(req.url) if "mermaid" in req.url else None)

            # Mount EfRich test bed cleanly
            mounted = page.evaluate(
                """() => {
                    const host = document.createElement('div');
                    host.id = 'ef-test-host';
                    host.className = 'p-3 bg-body';
                    document.body.appendChild(host);
                    const appTest = Vue.createApp({
                        components: { 'ef-rich': EfRich },
                        data() { return { payloads: [], mode: 'md' }; },
                        template: `
                          <div id="ef-xss-container">
                            <div v-for="(p, i) in payloads" :key="i" class="xss-case">
                              <ef-rich :content="p" :content-format="mode" :question-id="'xss-' + i" />
                            </div>
                          </div>
                        `
                    }).mount(host);
                    window.__testRich = appTest;
                    return true;
                }"""
            )
            assert mounted is True

            # 1. Plain mode preserves "5 * 5" and "snake_case_var" without formatting or XSS
            page.evaluate(
                """async () => {
                    window.__testRich.mode = 'plain';
                    window.__testRich.payloads = ['Compute 5 * 5 and snake_case_var and <script>window.__xss=99</script>'];
                    await Vue.nextTick();
                    await new Promise(r => setTimeout(r, 80));
                }"""
            )
            plain_html = page.locator("#ef-xss-container").inner_html()
            assert "5 * 5" in plain_html and "snake_case_var" in plain_html
            assert "<em>" not in plain_html and "<script" not in plain_html
            assert page.evaluate("window.__xss || 0") == 0

            # 2. All 44 XSS payloads rendered in Markdown mode remain completely inert
            page.evaluate(
                """async (payloads) => {
                    window.__xss = 0;
                    window.__testRich.mode = 'md';
                    window.__testRich.payloads = payloads;
                    await Vue.nextTick();
                    await new Promise(r => setTimeout(r, 350));
                }""",
                XSS_PAYLOADS,
            )
            assert page.evaluate("window.__xss || 0") == 0
            bad_dom = page.evaluate(
                """() => {
                    const root = document.getElementById('ef-xss-container');
                    const badTags = root.querySelectorAll('script, iframe, object, embed, foreignObject').length;
                    let badAttrs = 0;
                    root.querySelectorAll('*').forEach(el => {
                        for (const attr of el.attributes) {
                            const n = attr.name.toLowerCase();
                            const v = (attr.value || '').toLowerCase().trim();
                            if (n.startsWith('on')) badAttrs++;
                            if ((n === 'href' || n === 'src') && (v.startsWith('javascript:') || v.startsWith('vbscript:') || v.startsWith('data:text/html'))) badAttrs++;
                        }
                    });
                    return { badTags, badAttrs };
                }"""
            )
            assert bad_dom == {"badTags": 0, "badAttrs": 0}
            page.evaluate("() => { document.getElementById('ef-test-host')?.remove(); }")

            # 3. 60-question STEM perf budget (< 1500ms) + no mermaid fetch + Pandoc ₹5 and $10 guard
            mermaid_requests.clear()
            sample_60 = [
                f"Q{idx + 1}. Loss $L(\\theta) = \\frac{{1}}{{2}}\\|y - \\hat{{y}}\\|^2$ costs ₹5 and $10.\n\n```python\nx = {idx}\n```\n\n| A | B |\n|---|---|\n| 1 | {idx} |"
                for idx in range(60)
            ]
            paint_ms = page.evaluate(
                """async (texts) => {
                    const t0 = performance.now();
                    const host = document.createElement('div');
                    host.id = 'ef-perf-host';
                    document.body.appendChild(host);
                    const items = texts.map((text, idx) => ({ id: idx + 1, text }));
                    Vue.createApp({
                        components: { 'ef-rich': EfRich },
                        data() { return { items }; },
                        template: `<div><ef-rich v-for="it in items" :key="it.id" :content="it.text" content-format="md" :question-id="it.id" /></div>`
                    }).mount(host);
                    await Vue.nextTick();
                    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                    return performance.now() - t0;
                }""",
                sample_60,
            )
            assert paint_ms < 1500.0, f"60-question EfRich paint took {paint_ms:.1f}ms (budget < 1500ms)"
            assert not mermaid_requests, "mermaid.min.js should NOT load when no mermaid block exists"
            perf_txt = page.locator("#ef-perf-host").first.inner_text()
            assert "₹5 and $10" in perf_txt

            # 4. STEM visual widgets (confusion, log-scale chart + table toggle, graph + adj matrix, mermaid, Light/Dark axe)
            widget_md = "\n".join(
                [
                    "## STEM Widgets",
                    "",
                    "```confusion",
                    '{"title":"Binary Classifier","labels":["Cat","Dog"],"matrix":[[42,3],[5,50]]}',
                    "```",
                    "",
                    "```chart",
                    '{"type":"line","title":"Validation Loss","xLabel":"Epoch","yLabel":"Loss","yScale":"logarithmic","labels":["1","2","3"],"datasets":[{"label":"Train","data":[1.2,0.4,0.08]}]}',
                    "```",
                    "",
                    "```graph",
                    '{"directed":true,"layout":"layers","caption":"2-Layer MLP","nodes":[{"id":"x1","label":"x1","layer":0},{"id":"h1","label":"h1","layer":1},{"id":"y","label":"y","layer":2}],"edges":[{"from":"x1","to":"h1","weight":"0.7"},{"from":"h1","to":"y","weight":"1.2"}]}',
                    "```",
                    "",
                    "```mermaid",
                    "flowchart LR",
                    "A[Input] --> B[Conv2d]",
                    "```",
                ]
            )
            page.evaluate(
                """async (richSample) => {
                    document.getElementById('ef-perf-host')?.remove();
                    const host = document.createElement('div');
                    host.id = 'ef-widget-host';
                    host.className = 'p-3 bg-body';
                    (document.querySelector('main') || document.body).appendChild(host);
                    Vue.createApp({
                        components: { 'ef-rich': EfRich },
                        data() { return { s: richSample }; },
                        template: `<ef-rich :content="s" content-format="md" question-id="widgets" />`
                    }).mount(host);
                    host.scrollIntoView();
                    await Vue.nextTick();
                    await new Promise(r => setTimeout(r, 900));
                }""",
                widget_md,
            )
            assert page.locator("#ef-widget-host .ef-confusion-table").count() == 1
            assert page.locator("#ef-widget-host canvas.ef-chart-canvas").count() == 1
            assert page.locator("#ef-widget-host svg.ef-graph-svg").count() == 1
            page.locator("#ef-widget-host .ef-chart-table-btn").click()
            assert page.locator("#ef-widget-host .ef-chart-table-fallback table").is_visible()
            page.locator("#ef-widget-host .ef-mermaid-svg svg").wait_for(state="visible", timeout=5000)
            assert len(mermaid_requests) >= 1

            for theme in ("light", "dark"):
                page.evaluate(f"document.documentElement.setAttribute('data-bs-theme', '{theme}')")
                page.wait_for_timeout(300)
                res_axe = axe.run(page)
                assert res_axe.violations_count == 0, f"Axe violations ({theme}):\n{res_axe.generate_report()}"

            assert not page_errors, f"Unhandled page errors: {page_errors}"
            browser.close()
    finally:
        srv.shutdown()
        time.sleep(0.05)
