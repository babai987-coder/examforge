"""Tests for Sample V1.1 PDF & AI Prompt download endpoints, parse roundtrip, and Playwright UI + axe."""

from __future__ import annotations

import os
import threading

import pytest
from werkzeug.serving import make_server

from app import create_app
from services.importers.pdf_importer import PdfImporter

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")
Axe = axe_mod.Axe
sync_playwright = playwright.sync_playwright


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def test_sample_v1_1_pdf_and_prompt_endpoints_and_parse_roundtrip(app, client, tmp_path):
    """Sample V1.1 PDF and AI prompt endpoints enforce auth and roundtrip cleanly through PdfImporter & publish."""
    # Log out first to verify 401 when unauthenticated
    anon = app.test_client()
    assert anon.get("/api/import/sample-pdf").status_code == 401
    assert anon.get("/api/import/generator-prompt").status_code == 401

    res_pdf = client.get("/api/import/sample-pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.mimetype == "application/pdf"
    assert "ExamForge_Sample_V1_1_All_Types.pdf" in res_pdf.headers.get("Content-Disposition", "")
    assert res_pdf.data.startswith(b"%PDF")

    res_prompt = client.get("/api/import/generator-prompt")
    assert res_prompt.status_code == 200
    prompt_txt = res_prompt.data.decode("utf-8")
    assert "FORMAT: V1.1" in prompt_txt
    assert "=== ANSWER KEY ===" in prompt_txt
    assert "[Type:" in prompt_txt
    assert "Number questions 1 to N continuously" in prompt_txt

    sample_file = tmp_path / "downloaded_sample.pdf"
    sample_file.write_bytes(res_pdf.data)

    imp = PdfImporter(upload_dir=tmp_path / "u", job_id="samp-rt", user_id=1)
    qs = imp.parse(sample_file)

    assert len(qs) == 24
    assert imp.last_metadata["format"] == "v1.1"
    assert imp.last_metadata["validation_banner"] == "Format V1.1 verified"
    assert imp.last_metadata["v1_errors"] == []
    assert imp.last_metadata["coverage"]["overall_pct"] == pytest.approx(100.0)
    assert imp.last_metadata["unassigned_blocks"] == []
    assert all(not q["low_confidence"] for q in qs)
    assert all(q["confidence"] == 1.0 for q in qs)
    assert all(bool(q["explanation"]) for q in qs)
    assert all(bool(q["correct_option"]) for q in qs)

    assert len({q["subject"] for q in qs}) == 3
    assert len({q["passage_id"] for q in qs[:3]}) == 1
    assert qs[0]["passage"] and qs[0]["passage"].startswith("Coastal kelp forests")
    assert "Instructions [4-5]" in qs[3]["text"]
    assert "Instructions [4-5]" in qs[4]["text"]

    assert [q["question_type"] for q in qs] == [
        "passage",
        "passage",
        "passage",
        "single_correct",
        "single_correct",
        "true_false",
        "single_correct",
        "single_correct",
        "multiple_correct",
        "single_correct",
        "assertion_reason",
        "match_following",
        "single_correct",
        "single_correct",
        "tita",
        "tita",
        "tita",
        "tita",
        "tita",
        "fill_blank",
        "fill_blank",
        "single_correct",
        "single_correct",
        "tita",
    ]
    assert qs[3]["marks_correct"] == 3.0
    assert qs[3]["marks_negative"] == 0.75
    assert list(qs[5]["options"].keys()) == ["A", "B"]
    assert list(qs[6]["options"].keys()) == ["A", "B", "C"]
    assert list(qs[7]["options"].keys()) == ["A", "B"]
    assert list(qs[8]["options"].keys()) == ["A", "B", "C", "D", "E"]
    assert qs[8]["correct_option"] == "A,B,D"
    assert list(qs[9]["options"].keys()) == ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]
    assert qs[9]["correct_option"] == "J"
    assert qs[15]["abs_tol"] == pytest.approx(0.05)
    assert qs[16]["abs_tol"] == pytest.approx(0.02)
    assert qs[17]["accepted_answers"] == [["0.75", "3/4"]]
    assert qs[19]["blank_count"] == 2
    assert qs[19]["accepted_answers"] == [["sunlight", "light"], ["plant", "leaf"]]
    assert qs[20]["blank_count"] == 2
    assert qs[20]["accepted_answers"] == [["water", "liquid water"], ["steam", "water vapor"]]

    # Verify full publish works seamlessly
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": imp.last_metadata["exam_meta"]["title"],
            "type": imp.last_metadata["exam_meta"]["type"],
            "submit_unlock_minutes": 0,
            "questions": qs,
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    assert len(ex["questions"]) == 24


def test_sample_pdf_download_ui_and_axe_playwright(tmp_path, monkeypatch):
    """Playwright + axe verification of Sample PDF and AI Prompt download UI in TakeTestView & HelpView."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("SECRET_KEY", "sample-pdf-e2e-secret")
    monkeypatch.setenv("PARSE_EXECUTOR", "inline")

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'sample_ui.db'}",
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

    axe = Axe()
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
            page = ctx.new_page()

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "sample_user")
            page.fill("#authPassword", "SamplePass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # 1) TakeTestView download buttons & real download
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("#downloadSamplePdfBtn", timeout=10000)
            assert page.locator("#downloadAiPromptBtn").is_visible()

            with page.expect_download() as dl_info:
                page.locator("#downloadSamplePdfBtn").click()
            dl = dl_info.value
            assert dl.suggested_filename == "ExamForge_Sample_V1_1_All_Types.pdf"
            dl_path = tmp_path / "ui_dl.pdf"
            dl.save_as(str(dl_path))
            assert dl_path.read_bytes().startswith(b"%PDF")

            res_tt = axe.run(page)
            assert res_tt.violations_count == 0, res_tt.generate_report()

            # 2) HelpView card, download, Light & Dark axe
            page.goto(f"{base_url}/#/help", wait_until="networkidle")
            page.wait_for_selector("#formatTemplateHelpCard", timeout=10000)
            assert page.locator("#helpDownloadSamplePdfBtn").is_visible()
            assert page.locator("#helpDownloadAiPromptBtn").is_visible()
            assert page.locator("#helpCopyAiPromptBtn").is_visible()

            with page.expect_download() as dl_prompt_info:
                page.locator("#helpDownloadAiPromptBtn").click()
            assert "Prompt_V1_1" in dl_prompt_info.value.suggested_filename

            res_help_light = axe.run(page)
            assert res_help_light.violations_count == 0, res_help_light.generate_report()
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            res_help_dark = axe.run(page)
            assert res_help_dark.violations_count == 0, res_help_dark.generate_report()

            browser.close()
    finally:
        server.shutdown()

