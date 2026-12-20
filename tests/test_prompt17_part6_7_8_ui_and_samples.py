"""Tests for Prompt 17 Parts 5.1-5.3, 6, 7, and 8: Sample 30Q bank, Format Panel, Written Answers, Self-Review, Taxonomy Analytics & Filters, plus Playwright + axe (Light/Dark, Mobile & Desktop)."""

from __future__ import annotations

import base64
import io
import json
import os
import threading
import time

import pytest
from werkzeug.serving import make_server

from models import Question, User, db

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


_TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEklEQVR42mP8z8BQz0AEwMgAAAYLAQJh59mCAAAAAElFTkSuQmCC"
)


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


def _check_axe_light_and_dark(page, axe, label: str):
    for theme in ("light", "dark"):
        page.evaluate(f"document.documentElement.setAttribute('data-bs-theme', '{theme}')")
        page.wait_for_timeout(300)
        res = axe.run(page)
        assert res.violations_count == 0, f"Axe violations on {label} ({theme}):\n{res.generate_report()}"


def test_part7_sample_v1_2_endpoints_and_roundtrip(app, client):
    """Part 7: 30-question ML/DL sample downloads (.md, .json, .pdf), generator prompt V1.2, and lossless parse verification."""
    app.config["MARKDOWN_IMPORT"] = True

    r_md = client.get("/api/import/sample-stem.md")
    assert r_md.status_code == 200
    md_text = r_md.data.decode("utf-8")
    assert "FORMAT: V1.2" in md_text

    r_json = client.get("/api/import/sample-stem.json")
    assert r_json.status_code == 200
    j_data = r_json.get_json()
    assert j_data["schema_version"] == "1.2"
    assert len(j_data["questions"]) == 30

    r_pdf = client.get("/api/import/sample-stem.pdf")
    assert r_pdf.status_code == 200
    assert r_pdf.data.startswith(b"%PDF")

    r_pr = client.get("/api/import/generator-prompt-v1-2")
    assert r_pr.status_code == 200
    assert "FORMAT: V1.2" in r_pr.data.decode("utf-8")

    r_list = client.get("/api/import/samples")
    assert r_list.status_code == 200
    samples_payload = r_list.get_json()
    assert len(samples_payload["samples"]) >= 3
    assert any(s["count"] == 30 for s in samples_payload["samples"])

    # Parse 30Q sample Markdown & check timing and rich fields
    t0 = time.perf_counter()
    res_parse = client.post("/api/import", json={"source": "markdown", "exam_type": "1h", "markdown": md_text})
    md_ms = (time.perf_counter() - t0) * 1000
    assert res_parse.status_code == 200
    parsed = res_parse.get_json()
    assert len(parsed["questions"]) == 30
    assert md_ms < 2500.0
    qtypes = {q["question_type"] for q in parsed["questions"]}
    assert {"single_correct", "multiple_correct", "tita", "true_false", "short_answer", "long_answer"}.issubset(qtypes)
    assert len(parsed.get("groups") or []) >= 1
    assert any(q.get("topic_path") and "/" in q["topic_path"] for q in parsed["questions"])
    assert any(q.get("rubric") for q in parsed["questions"])

    # Parse JSON import directly as file upload
    res_j_imp = client.post(
        "/api/import",
        data={
            "source": "markdown",
            "exam_type": "1h",
            "file": (io.BytesIO(json.dumps(j_data).encode("utf-8")), "sample_v1_2.json"),
        },
        content_type="multipart/form-data",
    )
    assert res_j_imp.status_code == 200
    assert len(res_j_imp.get_json()["questions"]) == 30

    # Parse 30Q PDF import (thread executor may return 202 and finish asynchronously)
    res_pdf_imp = client.post(
        "/api/import",
        data={"source": "pdf", "exam_type": "1h", "async": "0", "file": (io.BytesIO(r_pdf.data), "sample_v1_2.pdf")},
        content_type="multipart/form-data",
    )
    assert res_pdf_imp.status_code in (200, 202)
    pdf_data = res_pdf_imp.get_json()
    if res_pdf_imp.status_code == 202:
        job_id = pdf_data["job_id"]
        for _ in range(40):
            st = client.get(f"/api/import/status/{job_id}").get_json()
            if st.get("status") == "completed":
                pdf_data = st
                break
            assert st.get("status") != "failed", f"PDF parse failed: {st}"
            time.sleep(0.15)
    pdf_parsed = pdf_data.get("result") or pdf_data
    assert len(pdf_parsed["questions"]) >= 25


def test_part8_taxonomy_analytics_and_filters(app, client):
    """Part 8: Hierarchical topic_path tree accuracy, weakest topics, tag/year/source search & error filters."""
    app.config["MARKDOWN_IMPORT"] = True

    md_paper = "\n".join(
        [
            "FORMAT: V1.2",
            "EXAM TITLE: Taxonomy Tree Test",
            "EXAM TYPE: 1h",
            "MARKS PER CORRECT: 4",
            "NEGATIVE MARKING: 1",
            "SUBMIT UNLOCK: 0",
            "",
            "## Deep Learning",
            "### CNN",
            "#### Pooling",
            "Q1. What does max pooling preserve best? {type=mcq tags=\"cnn,pooling\" year=2025 source=\"BenchA\"}",
            "A) Salient features",
            "B) Color histogram",
            "C) File size",
            "D) Epoch count",
            "",
            "### Transformers",
            "#### Attention",
            "Q2. Scaled dot-product attention scales by $\\frac{1}{\\sqrt{d_k}}$. {type=tf tags=\"attention,scaling\" year=2024 source=\"BenchB\"}",
            "A) True",
            "B) False",
            "",
            "## Answer Key",
            "1. A",
            "2. A",
        ]
    )
    imp = client.post("/api/import", json={"source": "markdown", "exam_type": "1h", "markdown": md_paper}).get_json()
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Taxonomy Tree Test",
            "type": "1h",
            "duration_min": 60,
            "marks_correct": 4,
            "marks_negative": 1,
            "submit_unlock_minutes": 0,
            "source": "markdown",
            "questions": imp["questions"],
        },
    ).get_json()
    exam_id = pub["exam"]["id"]
    with app.app_context():
        qs = Question.query.filter_by(exam_id=exam_id).order_by(Question.number).all()
        qids = [q.id for q in qs]

    att = client.post(f"/api/exams/{exam_id}/attempts", json={}).get_json()["attempt"]
    sub = client.post(
        f"/api/attempts/{att['id']}/submit",
        json={
            "time_spent_sec": 45,
            "responses": [
                {"question_id": qids[0], "chosen_option": "A", "status": "answered", "time_spent_sec": 15},
                {"question_id": qids[1], "chosen_option": "B", "status": "answered", "time_spent_sec": 30},
            ],
        },
    )
    assert sub.status_code == 200

    # 1. Analytics summary contains hierarchical tree with cumulative parent "Deep Learning"
    summ = client.get("/api/analytics/summary?type=all").get_json()
    tax = summ["taxonomy"]
    assert len(tax["topic_tree"]) == 1
    root = tax["topic_tree"][0]
    assert root["name"] == "Deep Learning"
    assert root["correct"] == 1 and root["wrong"] == 1 and root["accuracy_pct"] == 50.0
    child_names = {c["name"]: c for c in root["children"]}
    assert child_names["CNN"]["accuracy_pct"] == 100.0
    assert child_names["Transformers"]["accuracy_pct"] == 0.0
    assert tax["weakest_topics"][0]["accuracy_pct"] == 0.0

    # 2. Search API filters by topic_path, tag, year, source
    sr_tag = client.get("/api/search?tag=pooling").get_json()["results"]
    assert len(sr_tag) == 1 and sr_tag[0]["number"] == 1
    sr_yr = client.get("/api/search?year=2024&source=BenchB").get_json()["results"]
    assert len(sr_yr) == 1 and sr_yr[0]["number"] == 2
    sr_path = client.get("/api/search?topic_path=Deep%20Learning%20/%20CNN").get_json()["results"]
    assert len(sr_path) == 1 and sr_path[0]["number"] == 1

    # 3. Errors API filters by topic_path, qtag, year, source
    err_pos = client.get("/api/errors?topic_path=Deep%20Learning%20/%20Transformers&qtag=attention&year=2024&source=BenchB").get_json()["errors"]
    assert len(err_pos) == 1
    err_empty = client.get("/api/errors?qtag=pooling").get_json()["errors"]
    assert len(err_empty) == 0


def test_parts_5_6_8_format_panel_written_runner_self_review_and_axe(app, tmp_path):
    """End-to-end Playwright + axe (Light/Dark, Mobile & Desktop) covering Format Panel, Written Answer, Self-Review & Taxonomy."""
    app.config["MARKDOWN_IMPORT"] = True
    srv = make_server("127.0.0.1", 0, app)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{srv.server_port}"

    tiny_img_path = tmp_path / "work.png"
    tiny_img_path.write_bytes(base64.b64decode(_TINY_PNG_B64))

    try:
        with app.app_context():
            u = User(username="stem_e2e_user", is_admin=False, active=True, onboarding_done=True)
            u.set_password("StrongPass123!")
            db.session.add(u)
            db.session.commit()

        axe = axe_mod.Axe()
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 1280, "height": 844})
            page = context.new_page()
            page_errors: list[str] = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            _login_ui(page, base_url, "stem_e2e_user", "StrongPass123!")

            # Navigate to Take Test -> Paste Markdown + Format Panel
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.get_by_role("button", name="Paste Markdown").click()
            page.wait_for_selector("#markdownQuestions")
            page.wait_for_selector("aside[aria-label='Format V1.2 Assistant']")

            # Test Format Panel Insert tab, AI Prompt dual-mode tab & Samples tab
            page.get_by_role("tab", name="Insert").click()
            page.get_by_role("button", name="+ Grammar / PYQ").click()
            assert "SNAP 2024" in page.locator("#markdownQuestions").input_value()
            page.get_by_role("button", name="+ Long Written + Rubric").click()
            assert "long_answer" in page.locator("#markdownQuestions").input_value()

            page.get_by_role("tab", name="AI prompt").click()
            page.wait_for_selector("#fpPromptModeV11")
            assert "FORMAT: V1.2" in page.locator("aside[aria-label='Format V1.2 Assistant'] pre").inner_text()
            page.locator("#fpPromptModeV11").click()
            assert "FORMAT: V1.1" in page.locator("aside[aria-label='Format V1.2 Assistant'] pre").inner_text()
            page.locator("#fpPromptModeV12").click()

            page.get_by_role("tab", name="Samples").click()
            page.get_by_role("button", name="Load", exact=True).nth(2).click()
            assert "LayerNorm" in page.locator("#markdownQuestions").input_value()

            page.get_by_role("tab", name="Preview").click()
            page.wait_for_selector(".ef-rich-body")
            _check_axe_light_and_dark(page, axe, "TakeTest + FormatPanel Desktop")

            # Also check Mobile 390x844 layout for TakeTest + FormatPanel toggle
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_role("button", name="Parse Markdown").click()
            page.wait_for_selector("button:has-text('Publish Test')", timeout=10000)

            # Publish & confirm exam card export buttons
            page.locator("button:has-text('Publish Test')").first.click()
            page.wait_for_selector("a[title='Export as Markdown']", timeout=10000)
            assert page.locator("a[title='Export as JSON']").count() >= 1

            # Start Exam -> Written answer runner (Write | Preview + Tab spaces + word count + photo upload)
            page.get_by_role("button", name="Start Test").first.click()
            page.wait_for_selector("textarea[aria-label^='Written answer']", timeout=10000)
            ta = page.locator("textarea[aria-label^='Written answer']")
            ta.click()
            ta.fill("Initial draft")
            ta.press("Tab")
            ta.type("indented detail")
            assert "  indented detail" in ta.input_value()
            assert "words" in page.locator("body").inner_text()

            page.get_by_role("button", name="Preview").click()
            page.wait_for_selector(".ef-rich-body")
            page.get_by_role("button", name="Write").click()

            # Upload handwritten photo attachment
            page.locator("input[type='file'][accept='image/*']").set_input_files(str(tiny_img_path))
            page.wait_for_selector("img[alt='Written work photo 1']", timeout=10000)
            _check_axe_light_and_dark(page, axe, "ExamRunner Written Mobile")

            # Submit exam
            page.get_by_role("button", name="Submit Test").click()
            page.wait_for_selector("button:has-text('Confirm Submit')", timeout=5000)
            page.get_by_role("button", name="Confirm Submit").click()

            # On Solutions view -> see pending self-review banner + rubric keywords + save self-review
            page.wait_for_selector("text=need self-review", timeout=10000)
            page.wait_for_selector("text=Model Answer", timeout=5000)
            _check_axe_light_and_dark(page, axe, "Solutions Self-Review Mobile")

            # Enter rubric points and save self-review
            rubric_inputs = page.locator("input[aria-label^='Rubric criterion']")
            assert rubric_inputs.count() >= 1
            rubric_inputs.first.fill("0")
            page.get_by_role("button", name="Save Self-Review").click()
            page.wait_for_selector("text=Reviewed", timeout=10000)

            # Navigate to Error Notebook (because low self-review score pushes to Errors) & test filters + axe
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("#errorsFiltersBtn", timeout=10000)
            page.click("#errorsFiltersBtn")
            page.wait_for_selector("input[aria-label='Filter by topic path']", timeout=5000)
            _check_axe_light_and_dark(page, axe, "ErrorNotebook STEM Filters Mobile")
            page.get_by_role("button", name="Close panel").click()
            page.wait_for_timeout(150)

            # Navigate to Dashboard & check Taxonomy Mastery tree + Weakest First + axe
            dash_link = page.locator("a[href='#/']:visible").first
            if dash_link.count() > 0:
                dash_link.click()
            else:
                page.evaluate("window.location.hash = '#/'")
            page.wait_for_selector("text=Topic Mastery", timeout=10000)
            page.get_by_role("button", name="Weakest First").click()
            _check_axe_light_and_dark(page, axe, "Dashboard Taxonomy Mobile")

            assert not page_errors, f"Unhandled page errors: {page_errors}"
            browser.close()
    finally:
        srv.shutdown()
        time.sleep(0.05)
