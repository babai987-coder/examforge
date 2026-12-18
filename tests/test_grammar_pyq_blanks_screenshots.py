"""Regression & E2E tests for grammar PYQ metadata, stem-part demotion, inner numbering, underlines, blanks & Markdown screenshot cropper."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pymupdf
import pytest
from PIL import Image
from werkzeug.serving import make_server

from app import create_app
from models import Asset, Question
from services.importers.core import detect_question_type, extract_pyq_metadata
from services.importers.markdown_importer import parse_markdown
from services.importers.pdf_importer import PdfImporter

try:
    from axe_playwright_python.sync_playwright import Axe
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except Exception:
    HAS_PLAYWRIGHT = False


def _launch_browser(p):
    for kw in ({"channel": "chrome", "headless": True}, {"headless": True}):
        try:
            return p.chromium.launch(**kw)
        except Exception:
            continue
    return p.chromium.launch(headless=True)


def test_grammar_leading_brace_attrs_match_type_and_stem_part_demotion():
    md = "\n".join(
        [
            "FORMAT: V1.2",
            "EXAM TITLE: Grammar Regression Check",
            "",
            'Q1. {type=mcq tags="grammar,error spotting" year=2013 source="SNAP 2013 Q94"} Identify the incorrect phrase.',
            "(a) Each of the members",
            "(b) of the committee",
            "(c) who were present",
            "(d) is aware of this.",
            "A) a",
            "B) b",
            "C) c",
            "D) d",
            "",
            'Q2. {type=mcq tags="modals,conditionals" source="Original XAT-style"} Read the following sentences carefully.',
            "(1) You must not smoke here.",
            "(2) He ought to have informed us earlier.",
            "(5) If it rains tomorrow, the match will be cancelled.",
            "Which of the following options contains only grammatically CORRECT sentences?",
            "A) 1 & 2",
            "B) 2 & 5",
            "C) 1 & 5",
            "D) All",
            "",
            'Q3. {type=tita answer_kind=number marks=4 year=2018 source="SNAP 2018 Q92"} Plural Roll No is _____. (TITA)',
            "",
            "=== ANSWER KEY ===",
            "1. D",
            "2. A",
            "3. 101",
        ]
    )
    res = parse_markdown(md)
    qs = res["questions"]
    assert len(qs) == 3

    q1 = qs[0]
    assert q1["low_confidence"] is False
    assert q1["confidence"] == 1.0
    assert q1["year"] == 2013
    assert q1["source"] == "SNAP 2013 Q94"
    assert q1["tags"] == ["grammar", "error spotting"]
    assert "{type=" not in q1["text"]
    assert "(a) Each of the members" in q1["text"]
    assert q1["options"] == {"A": "a", "B": "b", "C": "c", "D": "d"}
    assert q1["correct_option"] == "D"

    q2 = qs[1]
    assert q2["question_type"] == "single_correct"
    assert q2["source"] == "Original XAT-style"
    assert "(5) If it rains tomorrow" in q2["text"]
    assert detect_question_type(q2["text"], q2["options"], False) == "single_correct"

    q3 = qs[2]
    assert q3["question_type"] == "tita"
    assert q3["year"] == 2018
    assert q3["source"] == "SNAP 2018 Q92"
    assert q3["correct_option"] == "101"


def test_pyq_citation_extraction_and_bare_inner_numbering_guard():
    cleaned, yr, src = extract_pyq_metadata("Identify the incorrect phrase. (SNAP 2013 Q94)\n(a) First part")
    assert yr == 2013
    assert src == "SNAP 2013 Q94"
    assert "(SNAP 2013" not in cleaned
    assert cleaned.startswith("Identify the incorrect phrase.")

    # Historical years inside stem prose must NEVER be stripped
    prose, prose_yr, prose_src = extract_pyq_metadata("In 1995, the treaty was signed after (1991) reforms.")
    assert prose_yr is None
    assert prose_src is None
    assert "1995" in prose

    # Bare-numbered paper with inner 1./2./3. inside question 2 before options
    md = "\n".join(
        [
            "1. Which sentence is grammatically sound?",
            "A) She went home.",
            "B) She gone home.",
            "",
            "2. Check these statements (CAT 2021):",
            "1. Neither of them is ready.",
            "2. Either of them are ready.",
            "A) Only 1",
            "B) Only 2",
        ]
    )
    res = parse_markdown(md)
    assert len(res["questions"]) == 2
    assert res["questions"][1]["number"] == 2
    assert res["questions"][1]["year"] == 2021
    assert "(CAT 2021)" not in res["questions"][1]["text"]
    assert "1. Neither of them is ready." in res["questions"][1]["text"]
    assert "2. Either of them are ready." in res["questions"][1]["text"]


def test_pdf_vector_underlines_blanks_pyq_and_statement_demotion(tmp_path: Path):
    pdf_path = tmp_path / "grammar_synthetic.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)

    # Q1: Underline vector stroke beneath "such severe" + spaced blank + PYQ citation
    y = 70
    page.insert_text((50, y), "Q1. The winter was ", fontsize=11)
    x_ul_start = 152
    page.insert_text((x_ul_start, y), "such severe", fontsize=11)
    # Draw thin horizontal underline stroke right under "such severe" baseline
    page.draw_line((x_ul_start, y + 2.0), (x_ul_start + 60.0, y + 2.0), color=(0, 0, 0), width=1.0)
    page.insert_text((x_ul_start + 63, y), " that water froze. [SNAP 2019 Q12]", fontsize=11)

    page.insert_text((50, y + 24), "A) so severe", fontsize=11)
    page.insert_text((50, y + 40), "B) too severe", fontsize=11)

    # Q2: Statements (A) and (B) followed by uppercase A) / B) options (Exam 27 Q18 pattern)
    y2 = 160
    page.insert_text((50, y2), "Q2. Two statements (A) and (B) are given. (XAT 2022)", fontsize=11)
    page.insert_text((50, y2 + 18), "(A) Inflation rose sharply.", fontsize=11)
    page.insert_text((50, y2 + 34), "(B) Central bank hiked rates.", fontsize=11)
    page.insert_text((50, y2 + 52), "A) (A) is the cause and (B) is its effect", fontsize=11)
    page.insert_text((50, y2 + 68), "B) (B) is the cause and (A) is its effect", fontsize=11)

    # Q3: Spaced underscore blank inside sentence
    y3 = 270
    page.insert_text((50, y3), "Q3. She insisted _ _ _ _ going alone.", fontsize=11)
    page.insert_text((50, y3 + 18), "A) on", fontsize=11)
    page.insert_text((50, y3 + 34), "B) at", fontsize=11)

    doc.save(str(pdf_path))
    doc.close()

    importer = PdfImporter(upload_dir=tmp_path / "uploads", user_id=1)
    qs = importer.parse(pdf_path)
    assert len(qs) == 3

    q1 = qs[0]
    assert "<u>such severe</u>" in q1["text"]
    assert q1["content_format"] == "md"
    assert q1["year"] == 2019
    assert q1["source"] == "SNAP 2019 Q12"
    assert "[SNAP 2019" not in q1["text"]

    q2 = qs[1]
    assert q2["low_confidence"] is False
    assert "(A) Inflation rose sharply." in q2["text"]
    assert "(B) Central bank hiked rates." in q2["text"]
    assert q2["options"]["A"].startswith("(A) is the cause")
    assert q2["year"] == 2022

    q3 = qs[2]
    assert "______" in q3["text"]


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright + axe-core required")
def test_markdown_screenshot_cropper_underlines_blanks_and_axe_playwright(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/grammar_e2e.db",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "test-grammar-secret",
            "INVITE_CODE": "INVITE99",
            "ADMIN_USERNAME": "admin",
            "MARKDOWN_IMPORT": True,
            "WTF_CSRF_ENABLED": True,
        }
    )
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    # Build a small test PNG file on disk to upload into the Screenshot & Cropper modal
    img_path = tmp_path / "sample_diagram.png"
    im = Image.new("RGB", (240, 140), color=(32, 96, 180))
    im.save(img_path, format="PNG")

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            axe = Axe()
            ctx = browser.new_context(viewport={"width": 1280, "height": 860})
            page = ctx.new_page()

            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.wait_for_selector("#authUsername", timeout=10000)
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "grammar_user")
            page.fill("#authPassword", "StrongPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "INVITE99")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header", timeout=15000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            try:
                skip_btn.first.wait_for(state="visible", timeout=5000)
                skip_btn.first.click()
            except Exception:
                pass
            page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=10000)

            page.locator("aside .ef-nav-item:has-text('Take Test')").click()
            page.wait_for_selector("button:has-text('Paste Markdown')", timeout=10000)
            page.locator("button:has-text('Paste Markdown')").click()
            page.wait_for_selector("#markdownQuestions", timeout=8000)

            sample_md = "\n".join(
                [
                    "FORMAT: V1.2",
                    "EXAM TITLE: Grammar Underlines & Blanks Test",
                    "",
                    'Q1. {type=mcq year=2013 source="SNAP 2013 Q94"} Look at __in__ and <u>such severe</u>. Neither ___ nor ___ is wrong.',
                    "(a) Part one",
                    "(b) Part two",
                    "A) a",
                    "B) b",
                    "",
                    "=== ANSWER KEY ===",
                    "1. A",
                ]
            )
            page.fill("#markdownQuestions", sample_md)
            # Place cursor cleanly at the end of Q1 stem before === ANSWER KEY ===
            page.evaluate(
                """() => {
                    const ta = document.getElementById('markdownQuestions');
                    const idx = ta.value.indexOf('\\n(a) Part one');
                    ta.focus();
                    ta.setSelectionRange(idx, idx);
                }"""
            )

            # Open + Screenshot modal, pick image, crop a region, insert into Markdown!
            page.locator("#mdAddScreenshotBtn").click()
            page.wait_for_selector("#mdShotPickFileBtn", timeout=5000)
            page.set_input_files("input[type='file'][accept='image/png,image/jpeg,image/webp']", str(img_path))
            page.wait_for_selector("img[alt='Screenshot crop preview']", timeout=5000)

            # Drag to select a crop rectangle on the preview image
            box = page.locator("img[alt='Screenshot crop preview']").bounding_box()
            assert box is not None
            page.mouse.move(box["x"] + 20, box["y"] + 20)
            page.mouse.down()
            page.mouse.move(box["x"] + 120, box["y"] + 90)
            page.mouse.up()

            page.fill("#mdShotAltInput", "Grammar diagram crop")
            page.fill("#mdShotCaptionInput", "Fig 1")
            page.locator("#mdShotConfirmBtn").click()
            page.wait_for_selector("#mdShotConfirmBtn", state="detached", timeout=10000)

            md_val = page.input_value("#markdownQuestions")
            assert "![Grammar diagram crop](fig:" in md_val

            # Parse Markdown into Review & check clean PYQ badge, zero low-confidence, Preview rendering, and axe!
            page.locator("button:has-text('Parse Markdown')").click()
            page.wait_for_selector("#review-q-1", timeout=10000)
            assert "SNAP 2013 Q94" in page.locator("#review-q-1").inner_text()
            assert page.locator("#review-q-1:has-text('Low Confidence')").count() == 0

            # Live Preview in left pane Screenshot Studio & Question Preview renders <u>, .ef-blank, and cropped figure!
            page.wait_for_selector(".ef-underline", timeout=8000)
            assert page.locator("u.ef-underline:has-text('in')").count() >= 1
            assert page.locator("u.ef-underline:has-text('such severe')").count() >= 1
            assert page.locator("span.ef-blank").count() >= 2
            assert page.locator("hr").count() == 0
            page.wait_for_function(
                "() => { const img = document.querySelector('img.ef-fig-img'); return img && img.complete && img.naturalWidth > 0; }",
                timeout=8000,
            )

            # XSS safety: underline tags cannot carry handlers
            res_light = axe.run(page)
            assert len(res_light.response.get("violations", [])) == 0, json.dumps(res_light.response.get("violations", []), indent=2)

            # Toggle Dark theme via account menu & re-check axe
            page.locator("#accountMenuBtn").click()
            page.locator("#accountMenuPopover button:has-text('Theme')").click()
            page.locator("#accountMenuBtn").click()
            res_dark = axe.run(page)
            assert len(res_dark.response.get("violations", [])) == 0, json.dumps(res_dark.response.get("violations", []), indent=2)

            # Publish & verify rendered in Solutions/Exam
            page.locator("button:has-text('Publish Test')").click()
            page.wait_for_selector("button:has-text('Start Test')", timeout=10000)

            with app.app_context():
                assert Asset.query.count() >= 1
                q_row = Question.query.order_by(Question.id.desc()).first()
                assert q_row is not None
                assert q_row.year == 2013
                assert q_row.source == "SNAP 2013 Q94"
                assert "{type=" not in q_row.text

            ctx.close()
            browser.close()
    finally:
        server.shutdown()
