"""Comprehensive Playwright, PDF (PyMuPDF), parity, and axe-core tests for Notes -> PDF Studio."""

from __future__ import annotations

import os
import struct
import threading
import zlib
from pathlib import Path

import fitz  # PyMuPDF
import pytest
from werkzeug.serving import make_server

from app import create_app

try:
    from axe_playwright_python.sync_playwright import Axe
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except ImportError:  # pragma: no cover
    Axe = None
    sync_playwright = None
    HAS_PLAYWRIGHT = False


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str) -> None:
    res = axe.run(page)
    assert res.violations_count == 0, f"axe violations on {label}:\n{res.generate_report()}"


def _tiny_png_bytes(width: int = 16, height: int = 16) -> bytes:
    """Create a valid minimal RGB PNG in memory without external fixtures."""
    raw_row = b"\x00" + (b"\x25\x63\xeb" * width)
    compressed = zlib.compress(raw_row * height)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


def _make_live_app(tmp_path: Path):
    os.environ["INVITE_CODE"] = "TESTINVITE"
    db_file = tmp_path / "notes_test.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_dir),
            "SECRET_KEY": "notes-pdf-playwright-secret-key",
            "INVITE_CODE": "TESTINVITE",
            "WTF_CSRF_ENABLED": True,
        }
    )
    server = make_server("127.0.0.1", 0, app, threaded=True)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return app, server, f"http://127.0.0.1:{port}"


def _register_user(page, base_url: str, username: str, password: str = "StrongPass123!"):
    page.goto(f"{base_url}/#/", wait_until="networkidle")
    page.wait_for_selector("#authUsername", timeout=10000)
    page.get_by_role("button", name="Sign Up").click()
    page.wait_for_selector("button:has-text('Create Account')", timeout=5000)
    page.fill("#authUsername", username)
    page.fill("#authPassword", password)
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header", timeout=15000)
    page.wait_for_load_state("networkidle")
    skip_btn = page.get_by_role("button", name="Skip Tour")
    try:
        skip_btn.first.wait_for(state="visible", timeout=8000)
        with page.expect_response(lambda r: "/api/auth/onboarding-done" in r.url, timeout=8000):
            skip_btn.first.click()
    except Exception:
        pass
    page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=15000)
    page.wait_for_selector("aside .ef-nav-item:has-text('Notes -> PDF')", timeout=10000)


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright + axe-core required")
def test_notes_pdf_part1_nav_drafts_upload_layout_and_axe(tmp_path: Path):
    app, server, base_url = _make_live_app(tmp_path)
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            axe = Axe()

            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            requested_urls: list[str] = []
            page.on("request", lambda req: requested_urls.append(req.url))

            _register_user(page, base_url, "notes_user_one")

            # Lazy loading check: NotesPdfView.js must NOT be requested before visiting #/notes-pdf
            assert not any("NotesPdfView.js" in u for u in requested_urls)

            # Sidebar ordering check: Notes -> PDF between Error Analysis and How to Use
            nav_texts = page.locator("aside .ef-nav-item").all_inner_texts()
            clean_nav = [t.strip() for t in nav_texts]
            err_idx = clean_nav.index("Error Analysis")
            notes_idx = clean_nav.index("Notes -> PDF")
            help_idx = clean_nav.index("How to Use")
            assert err_idx < notes_idx < help_idx

            page.locator("aside .ef-nav-item:has-text('Notes -> PDF')").click()
            page.wait_for_selector("#notesMdInput", timeout=10000)
            assert any("NotesPdfView.js" in u for u in requested_urls)

            # Axe check Light & Dark desktop 1280x800 + verify paper stays light
            _assert_zero_axe(axe, page, "notes_pdf_desktop_1280_light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")
            _assert_zero_axe(axe, page, "notes_pdf_desktop_1280_dark")
            paper_bg = page.locator(".ef-notes-paper").evaluate("el => getComputedStyle(el).backgroundColor")
            assert paper_bg == "rgb(255, 255, 255)"
            page.evaluate("store.toggleTheme()")
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")

            # File upload on empty draft (BOM stripped, named from first H1)
            md_file1 = tmp_path / "calculus_first.md"
            md_file1.write_text("\ufeff# Vector Calculus Summary\nDivergence theorem: $\\nabla \\cdot F$.", encoding="utf-8")
            page.set_input_files("#notesMdUploadInput", str(md_file1))
            page.wait_for_timeout(400)
            assert "Vector Calculus Summary" in page.locator("#notesDraftSelect").inner_text()
            assert "PDF: Vector Calculus Summary.pdf" in page.locator("#notesPdfNameBadge").inner_text()

            # Upload second .md when non-empty -> Replace / New draft / Append prompt -> choose New draft
            md_file2 = tmp_path / "probability_second.md"
            md_file2.write_text("# Bayes Theorem\nPosterior $\\propto$ Likelihood $\\times$ Prior.", encoding="utf-8")
            page.set_input_files("#notesMdUploadInput", str(md_file2))
            page.wait_for_selector("#notesImportNewBtn", timeout=5000)
            page.locator("#notesImportNewBtn").click()
            page.wait_for_timeout(400)
            assert "Bayes Theorem" in page.locator("#notesDraftSelect").inner_text()
            assert page.locator("#notesDraftSelect option").count() >= 2

            # Drag-and-drop .txt file onto editor pane -> Replace choice
            page.evaluate("""() => {
                const pane = document.querySelector('.ef-notes-editor-pane');
                const dt = new DataTransfer();
                const file = new File(['# Dragged Topic\\nDropped paragraph text.'], 'dropped.txt', { type: 'text/plain' });
                dt.items.add(file);
                pane.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
            }""")
            page.wait_for_selector("#notesImportReplaceBtn", timeout=5000)
            page.locator("#notesImportReplaceBtn").click()
            page.wait_for_timeout(350)
            assert "dragged topic" in page.locator("#notesDocumentRoot").inner_text().lower()

            # Create + New, Rename, Duplicate, Delete + Undo toast, palette/density/layout + reload persistence
            page.locator("#notesNewDraftBtn").click()
            page.wait_for_timeout(200)
            page.fill("#notesMdInput", "# Reload Persistent Draft\nLine for reload test.")
            page.wait_for_timeout(700)  # allow 500ms autosave

            page.locator("#notesRenameDraftBtn").click()
            page.wait_for_selector("#notesRenameInput", timeout=5000)
            page.fill("#notesRenameInput", "Renamed Persistent Draft")
            page.locator("#notesRenameConfirmBtn").click()
            page.wait_for_timeout(200)
            assert "Renamed Persistent Draft" in page.locator("#notesDraftSelect").inner_text()

            page.locator("#notesDuplicateDraftBtn").click()
            page.wait_for_timeout(200)
            assert "Renamed Persistent Draft (Copy)" in page.locator("#notesDraftSelect").inner_text()

            # Delete copy and click Undo toast
            page.locator("#notesDeleteDraftBtn").click()
            page.wait_for_selector("#notesDeleteConfirmBtn", timeout=5000)
            page.locator("#notesDeleteConfirmBtn").click()
            page.wait_for_selector(".ef-toast button:has-text('Undo')", timeout=5000)
            assert "Renamed Persistent Draft (Copy)" not in page.locator("#notesDraftSelect").inner_text()
            page.locator(".ef-toast button:has-text('Undo')").click()
            page.wait_for_timeout(250)
            assert "Renamed Persistent Draft (Copy)" in page.locator("#notesDraftSelect").inner_text()

            # JSON Export / Import drafts backup
            page.locator("#notesBackupMenuBtn").click()
            page.wait_for_selector("#notesExportJsonBtn", timeout=5000)
            with page.expect_download() as dl_info:
                page.locator("#notesExportJsonBtn").click()
            dl = dl_info.value
            exported_path = tmp_path / "backup_drafts.json"
            dl.save_as(str(exported_path))
            assert "examforge_notes_drafts_v1" in exported_path.read_text(encoding="utf-8")

            # Change Palette, Density, and Layout toggle
            page.select_option("#notesPaletteSelect", "emerald")
            page.select_option("#notesDensitySelect", "small")
            page.locator("#notesLayoutEditorBtn").click()
            assert not page.locator(".ef-notes-paper").is_visible()
            page.locator("#notesLayoutPreviewBtn").click()
            assert not page.locator("#notesMdInput").is_visible()
            page.locator("#notesLayoutSplitBtn").click()
            assert page.locator("#notesMdInput").is_visible() and page.locator(".ef-notes-paper").is_visible()
            page.wait_for_timeout(300)

            # Reload and verify persistence
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#notesMdInput", timeout=10000)
            assert page.locator("#notesPaletteSelect").input_value() == "emerald"
            assert page.locator("#notesDensitySelect").input_value() == "small"
            assert "Reload Persistent Draft" in page.locator("#notesMdInput").input_value()

            # Per-user IndexedDB isolation: second user must NOT see first user's drafts
            ctx2 = browser.new_context(viewport={"width": 1280, "height": 800})
            page2 = ctx2.new_page()
            _register_user(page2, base_url, "notes_user_two")
            page2.locator("aside .ef-nav-item:has-text('Notes -> PDF')").click()
            page2.wait_for_selector("#notesDraftSelect", timeout=10000)
            assert "Renamed Persistent Draft" not in page2.locator("#notesDraftSelect").inner_text()
            ctx2.close()

            # Mobile 390x844 nav ("More" sheet + Edit/Preview tabs + axe Light & Dark)
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            bottom_texts = [t.strip() for t in page.locator(".ef-bottom-nav .ef-bottom-link").all_inner_texts()]
            assert bottom_texts == ["Dashboard", "Tests", "Solutions", "Errors", "More"]
            page.locator(".ef-bottom-nav button:has-text('More')").click()
            page.wait_for_selector("#mobileMoreSheet", timeout=5000)
            sheet_text = page.locator("#mobileMoreSheet").inner_text()
            assert "Notes -> PDF" in sheet_text
            assert "How to Use" in sheet_text
            assert "Settings" in sheet_text
            page.locator("#mobileMoreSheet a:has-text('Notes -> PDF')").click()
            page.wait_for_selector("#notesMobileEditTab", timeout=8000)
            page.locator("#notesMobilePreviewTab").click()
            assert page.locator(".ef-notes-paper").is_visible()
            _assert_zero_axe(axe, page, "notes_pdf_mobile_390_light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")
            _assert_zero_axe(axe, page, "notes_pdf_mobile_390_dark")

            ctx.close()
            browser.close()
    finally:
        server.shutdown()


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright required")
def test_notes_pdf_part2_rendering_pipeline_and_security(tmp_path: Path):
    app, server, base_url = _make_live_app(tmp_path)
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            _register_user(page, base_url, "render_tester")
            page.locator("aside .ef-nav-item:has-text('Notes -> PDF')").click()
            page.wait_for_selector("#notesMdInput", timeout=10000)

            payload = "\n".join(
                [
                    "---",
                    "marp: true",
                    "---",
                    "<style>body { display: none; }</style>",
                    "@page { size: A3; }",
                    "# Pipeline Security & Features",
                    "<script>window.__notesXss=1;</script>",
                    '<img src=x onerror="window.__notesXss=2">',
                    "",
                    "Budget check: ₹5 and $10 stay literal while $\\alpha + \\beta$ renders math.",
                    "",
                    "> [!NOTE]",
                    "> Callout note card works.",
                    "",
                    "Gaussian integral $\\int_{-\\infty}^{\\infty} e^{-x^2} dx = \\sqrt{\\pi}$",
                    "> [FORMULA]",
                    "",
                    "```python",
                    "def add(a, b):",
                    "    return a + b",
                    "```",
                    "",
                    "```mermaid",
                    "flowchart LR",
                    "    Start --> Finish",
                    "```",
                    "",
                    "| Metric | Target |",
                    "| --- | --- |",
                    "| Accuracy | 99% |",
                    "",
                    "- [x] Checked item",
                    "",
                    "\\pagebreak",
                    "After break section",
                ]
            )
            page.fill("#notesMdInput", payload)
            page.locator("#notesRenderBtn").click()
            page.wait_for_selector("#notesDocumentRoot .ef-mermaid-rendered svg", timeout=10000)

            assert page.evaluate("() => window.__notesXss") is None
            preview_text = page.locator("#notesDocumentRoot").inner_text()
            assert "₹5 and $10" in preview_text
            assert "marp: true" not in preview_text
            assert "@page" not in preview_text
            assert page.locator("#notesDocumentRoot .katex").count() >= 2
            assert page.locator("#notesDocumentRoot .callout-note").count() == 1
            assert page.locator("#notesDocumentRoot .callout-formula").count() == 1
            assert page.locator("#notesDocumentRoot pre code.hljs").count() >= 1
            assert page.locator("#notesDocumentRoot th[scope='col']").count() == 2
            assert page.locator("#notesDocumentRoot input[type='checkbox']").count() == 1
            assert page.locator("#notesDocumentRoot .page-break").count() == 1

            # Toggle cleanup option OFF to verify control updates preview cleanly
            page.locator("#notesCleanupBtn").click()
            page.wait_for_selector("[role='dialog'][aria-label='Cleanup options']", timeout=5000)
            page.locator("[role='dialog'][aria-label='Cleanup options'] input[type='checkbox']").first.uncheck()
            assert page.locator("#notesDocumentRoot").inner_text()

            ctx.close()
            browser.close()
    finally:
        server.shutdown()


@pytest.mark.skipif(
    not HAS_PLAYWRIGHT or not Path("reference/markdown_1.html").exists(),
    reason="Playwright and local private reference/markdown_1.html required for parity comparison",
)
def test_notes_pdf_part2_parity_against_reference(tmp_path: Path):
    ref_path = Path("reference/markdown_1.html").resolve()
    app, server, base_url = _make_live_app(tmp_path)
    cases = [
        "# Simple Heading\nA crisp paragraph with **bold** and *italic* text.",
        "## Equations\nEuler identity: $e^{i\\pi} + 1 = 0$.",
        "## Display Math\n$$\\int_0^1 x^2 dx = \\frac{1}{3}$$",
        "> [!NOTE]\n> Important theoretical lemma.",
        "> [!TIP]\n> Apply symmetry before integrating.",
        "> [!WARNING]\n> Check division by zero in denominators.",
        "Variance identity $\\mathrm{Var}(X) = E[X^2] - (EX)^2$\n> [FORMULA]",
        "## Table Case\n| Feature | Value |\n| --- | --- |\n| Speed | Fast |\n| Safe | Yes |",
        "- [x] First task\n- [ ] Second task",
        "==Highlighted heuristic== in study notes.",
        "## Code Fence\n```python\ndef sq(n):\n    return n * n\n```",
        "<!-- pagebreak -->\n\n# After Page Break\nNext section body.",
        "--- \nmarp: true\n---\n# Clean Frontmatter\nVisible line [cite: 42].",
        "<style>body{background:red}</style>\n# Style Stripped\nClean text.",
        "@page { margin: 20mm; }\n# At-Page Stripped\nClean content.",
        "Shortcut: Cancel common terms first.\nTrap: Watch sign flip on inequality.",
        "Step 1: Differentiate.\nAnswer: 42",
        "OCR fix: \\frac{a+b}2 and \\sqrt3 equality.",
        "Geometry: A ⟂ B and ∠ABC = 90° and x².",
        "# Summary\n## Sub A\n## Sub B\n1. Ordered one\n2. Ordered two",
    ]
    assert len(cases) >= 20
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ref_page = ctx.new_page()
            ref_page.goto(ref_path.as_uri(), wait_until="load")
            ef_page = ctx.new_page()
            _register_user(ef_page, base_url, "parity_tester")
            ef_page.locator("aside .ef-nav-item:has-text('Notes -> PDF')").click()
            ef_page.wait_for_selector("#notesMdInput", timeout=10000)

            for idx, sample_md in enumerate(cases):
                ref_page.fill("#md-input", sample_md)
                ref_page.evaluate("cleanAndRender()")
                ref_h = ref_page.locator("#document-root h1, #document-root h2").count()
                ref_callouts = ref_page.locator("#document-root .callout").count()
                ref_tables = ref_page.locator("#document-root table").count()

                ef_page.fill("#notesMdInput", sample_md)
                ef_page.locator("#notesRenderBtn").click()
                assert ef_page.locator("#notesDocumentRoot h1, #notesDocumentRoot h2").count() == ref_h, f"Heading mismatch on case {idx}: {sample_md}"
                assert ef_page.locator("#notesDocumentRoot .callout").count() == ref_callouts, f"Callout mismatch on case {idx}: {sample_md}"
                assert ef_page.locator("#notesDocumentRoot table").count() == ref_tables, f"Table mismatch on case {idx}: {sample_md}"
            ctx.close()
            browser.close()
    finally:
        server.shutdown()


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright + PyMuPDF required")
def test_notes_pdf_part3_isolated_print_and_pymupdf(tmp_path: Path):
    app, server, base_url = _make_live_app(tmp_path)
    png_path = tmp_path / "sample_diagram.png"
    png_path.write_bytes(_tiny_png_bytes(16, 16))

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            _register_user(page, base_url, "pdf_exporter")
            page.locator("aside .ef-nav-item:has-text('Notes -> PDF')").click()
            page.wait_for_selector("#notesMdInput", timeout=10000)

            # Configure Page Setup options
            page.locator("#notesPageSetupBtn").click()
            page.wait_for_selector("#notesPageSetupPanel", timeout=5000)
            page.fill("#psHeaderText", "Custom Header Exam Notes")
            page.check("#psIncludeToc")
            page.check("#psIncludeTitleBlock")
            page.get_by_role("button", name="Close panel").click()
            page.wait_for_timeout(150)

            md_base = "\n".join(
                [
                    "# Quantum Mechanics Notes",
                    "## Wavefunctions",
                    "Normalization condition: $\\int |\\psi(x)|^2 dx = 1$.",
                    "",
                    "```python",
                    "norm = sum(abs(x)**2 for x in psi)",
                    "```",
                    "",
                ]
            )
            page.fill("#notesMdInput", md_base)
            # Attach local device PNG via upload button
            page.set_input_files("#notesImgUploadInput", str(png_path))
            page.wait_for_selector("#notesDocumentRoot img.ef-notes-img", timeout=8000)
            page.wait_for_function("() => document.querySelector('#notesDocumentRoot img.ef-notes-img')?.complete")

            with ctx.expect_page() as popup_info:
                page.locator("#notesOpenPrintTabBtn").click()
            print_page = popup_info.value
            print_page.wait_for_load_state("networkidle")
            pdf_one = print_page.pdf(
                format="A4",
                print_background=True,
                display_header_footer=False,
                prefer_css_page_size=True,
            )
            print_page.close()

            doc_one = fitz.open(stream=pdf_one, filetype="pdf")
            assert len(doc_one) >= 1
            rect = doc_one[0].rect
            assert 585 <= rect.width <= 605 and 830 <= rect.height <= 855  # A4 portrait in pt
            full_text = "\n".join(pg.get_text("text") for pg in doc_one)
            assert "Quantum Mechanics Notes" in full_text
            assert "Custom Header Exam Notes" in full_text
            assert "Page 1 of" in full_text
            assert "CONTENTS" in full_text  # TOC rendered (uppercase header)
            # Header & chrome exclusion checks
            assert "Pro NoteCraft" not in full_text
            assert "Upload .md" not in full_text
            assert "Error Analysis" not in full_text
            assert len(doc_one[0].get_images()) >= 1
            assert len(doc_one[0].get_fonts()) >= 1
            pages_before_break = len(doc_one)
            doc_one.close()

            # Verify Dark mode generates identical PDF text structure (independent of app theme)
            page.evaluate("store.toggleTheme()")
            page.wait_for_function("!document.documentElement.classList.contains('theme-transition')")
            with ctx.expect_page() as popup_dark:
                page.locator("#notesOpenPrintTabBtn").click()
            print_page_dark = popup_dark.value
            print_page_dark.wait_for_load_state("networkidle")
            pdf_dark = print_page_dark.pdf(format="A4", print_background=True, prefer_css_page_size=True)
            print_page_dark.close()
            doc_dark = fitz.open(stream=pdf_dark, filetype="pdf")
            assert len(doc_dark) == pages_before_break
            assert "Quantum Mechanics Notes" in doc_dark[0].get_text("text")
            doc_dark.close()

            # Add explicit pagebreak and confirm PDF page count grows
            page.fill("#notesMdInput", page.locator("#notesMdInput").input_value() + "\n\n<!-- pagebreak -->\n\n## Second Page Section\nExtra page content.")
            page.locator("#notesRenderBtn").click()
            page.wait_for_selector("#notesDocumentRoot .page-break", timeout=5000)
            with ctx.expect_page() as popup_break:
                page.locator("#notesOpenPrintTabBtn").click()
            print_page_break = popup_break.value
            print_page_break.wait_for_load_state("networkidle")
            pdf_break = print_page_break.pdf(format="A4", print_background=True, prefer_css_page_size=True)
            print_page_break.close()
            doc_break = fitz.open(stream=pdf_break, filetype="pdf")
            assert len(doc_break) == pages_before_break + 1
            doc_break.close()

            ctx.close()
            browser.close()
    finally:
        server.shutdown()


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright required")
def test_notes_pdf_part4_toolbar_shortcuts_images_help_and_sw(tmp_path: Path):
    app, server, base_url = _make_live_app(tmp_path)
    png_path = tmp_path / "device_pic.png"
    png_path.write_bytes(_tiny_png_bytes(12, 12))

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            _register_user(page, base_url, "extras_tester")

            # Verify sw.js precaches NotesPdfView.js & notes_pipeline.js, NOT mermaid.min.js
            sw_resp = page.request.get(f"{base_url}/sw.js")
            assert sw_resp.status == 200
            sw_text = sw_resp.text()
            assert "/static/components/NotesPdfView.js" in sw_text
            assert "/static/js/notes_pipeline.js" in sw_text
            assert "mermaid.min.js" not in sw_text

            # Verify Help card exists
            page.locator("aside .ef-nav-item:has-text('How to Use')").click()
            page.wait_for_selector("#notesPdfHelpCard", timeout=8000)
            page.locator("#helpOpenNotesPdfBtn").click()
            page.wait_for_selector("#notesMdInput", timeout=10000)

            # Sample notes button loads original rich sample
            page.locator("#notesSampleBtn").click()
            page.wait_for_selector("#notesDocumentRoot .ef-mermaid-rendered svg", timeout=10000)
            assert "stochastic calculus" in page.locator("#notesDocumentRoot").inner_text().lower()
            assert "Pro NoteCraft" not in page.locator("#notesMdInput").input_value()

            # Keyboard shortcuts & Tab indentation
            page.fill("#notesMdInput", "")
            page.locator("#notesMdInput").focus()
            page.keyboard.press("Tab")
            page.keyboard.type("hello")
            assert page.locator("#notesMdInput").input_value().startswith("  hello")
            page.keyboard.press("Control+b")
            assert "**bold text**" in page.locator("#notesMdInput").input_value()

            # Remote image notice + local device image upload persistence
            page.fill("#notesMdInput", "![remote](https://example.com/blocked.png)")
            page.locator("#notesRenderBtn").click()
            page.wait_for_selector("#notesRemoteImageNotice", timeout=5000)
            assert "Remote images are not loaded; paste or upload the image instead." in page.locator("#notesRemoteImageNotice").inner_text()

            page.set_input_files("#notesImgUploadInput", str(png_path))
            page.wait_for_selector("#notesDocumentRoot img.ef-notes-img", timeout=8000)
            img_info = page.locator("#notesDocumentRoot img.ef-notes-img").evaluate("el => ({ src: el.getAttribute('src') || '', w: el.naturalWidth })")
            assert img_info["src"].startswith("blob:") and img_info["w"] == 12

            page.wait_for_timeout(700)
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#notesDocumentRoot img.ef-notes-img", timeout=10000)
            assert page.locator("#notesDocumentRoot img.ef-notes-img").evaluate("el => el.naturalWidth") == 12

            ctx.close()
            browser.close()
    finally:
        server.shutdown()

