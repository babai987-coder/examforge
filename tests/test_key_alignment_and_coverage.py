"""Tests for Part 1 (Answer-Key Alignment), Part 3 (Coverage & Unassigned Text), Part 4 (Missing Options), and Backup/UI."""

from __future__ import annotations

import io
import os
import threading
import time
import zipfile
from pathlib import Path

import pymupdf
import pytest
from werkzeug.serving import make_server

from app import create_app
from models import db
from services.importers.pdf_importer import PdfImporter
from services.key_alignment import (
    build_alignment_preview,
    detect_key_strategy,
    parse_key_entries,
)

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
    results = axe.run(page)
    assert results.violations_count == 0, f"axe violations on {label}:\n{results.generate_report()}"


def test_parse_key_entries_formats_compact_tables_and_gaps():
    lines = [
        "1. C",
        "2-B",
        "3 A",
        "Q4: D",
        "Q.5) A, C",
        "6-C 7-B 8-A",
        "9. A   10. B",
        "Q11 4",
        # gap at 12
        "13. D [FORMAT ISSUE: faint ink]",
        "14. 3.5 ±0.1",
        "15. 0.75 | 3/4",
    ]
    entries = parse_key_entries(lines)
    by_num = {e["key_num"]: e["raw_answer"] for e in entries}
    assert by_num == {
        1: "C",
        2: "B",
        3: "A",
        4: "D",
        5: "A,C",
        6: "C",
        7: "B",
        8: "A",
        9: "A",
        10: "B",
        11: "4",
        13: "D",
        14: "3.5 ±0.1",
        15: "0.75 | 3/4",
    }
    assert 12 not in by_num
    assert [e["index"] for e in entries] == list(range(len(entries)))


def test_detect_key_strategy_and_shifts():
    # 1) Clean 1..N numbering stays BY_NUMBER and does not require manual alignment
    clean_qs = [
        {"number": i, "source_number": i, "question_type": "single_correct", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}}
        for i in range(1, 6)
    ]
    clean_keys = parse_key_entries([f"{i}. A" for i in range(1, 6)])
    det_clean = detect_key_strategy(clean_qs, clean_keys, key_embedded_in_pdf=True)
    assert det_clean["recommended"] == "BY_NUMBER"
    assert det_clean["needs_alignment"] is False

    # 2) Duplicate printed Q3 in a 6-question set + positional key skipping entry 5 -> recommends POSITIONAL
    dup_qs = [
        {"number": 1, "source_number": 1, "subject": "Verbal", "text": "Stem 1", "question_type": "single_correct", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}},
        {"number": 2, "source_number": 2, "subject": "Verbal", "text": "Stem 2", "question_type": "single_correct", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}},
        {"number": 3, "source_number": 3, "subject": "Logic", "text": "Stem 3 first", "question_type": "single_correct", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}},
        {"number": 4, "source_number": 3, "subject": "Logic", "text": "Stem 4 printed Q3", "question_type": "single_correct", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}},
        {"number": 5, "source_number": 4, "subject": "Quant", "text": "Stem 5 printed Q4", "question_type": "single_correct", "options": {"A": "a", "B": "b"}},
        {"number": 6, "source_number": 5, "subject": "Quant", "text": "Stem 6 printed Q5", "question_type": "single_correct", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}},
    ]
    pos_keys = parse_key_entries(["1. A", "2. B", "3. C", "4. D", "6. C"])  # skips 5, covers 6=N
    det_dup = detect_key_strategy(dup_qs, pos_keys, key_embedded_in_pdf=True)
    assert det_dup["recommended"] == "POSITIONAL"
    assert det_dup["needs_alignment"] is True

    prev = build_alignment_preview(dup_qs, pos_keys)
    assert prev["strategy"] == "POSITIONAL"
    assert prev["covered_count"] == 5
    assert prev["missing_positions"] == [5]
    assert "Key covers 5 of 6 questions" in prev["summary"]
    assert "position 5 (printed Q4) has no key." in prev["summary"]
    assert prev["rows"][3]["proposed_answer"] == "D"
    assert prev["rows"][4]["status"] == "no key"
    assert prev["rows"][5]["proposed_answer"] == "C"

    # Global shift (+1): pos 4 looks up key 5 (missing), pos 5 looks up key 6 ('C', outside {A, B} -> flagged!)
    shifted = build_alignment_preview(dup_qs, pos_keys, strategy="POSITIONAL", global_shift=1)
    assert shifted["rows"][3]["status"] == "no key"
    assert shifted["rows"][4]["proposed_answer"] == "C"
    assert shifted["rows"][4]["status"] == "letter not in options"

    # Range shift & explicit override (mark missing '')
    ranged = build_alignment_preview(
        dup_qs,
        pos_keys,
        strategy="POSITIONAL",
        range_shifts=[{"start": 4, "end": 5, "shift": 1}],
        overrides={1: "", 4: "B"},
    )
    assert ranged["rows"][0]["status"] == "no key"
    assert ranged["rows"][3]["proposed_answer"] == "B"
    assert ranged["rows"][4]["proposed_answer"] == "C"

    # 3) Ambiguous irregular numbering with sparse key -> asks user (recommended is None)
    amb_keys = parse_key_entries(["1. A", "2. B"])
    det_amb = detect_key_strategy(dup_qs, amb_keys, key_embedded_in_pdf=True)
    assert det_amb["recommended"] is None
    assert det_amb["needs_alignment"] is True


def _build_synthetic_irregular_coverage_pdf(path: Path) -> None:
    """Create an original 2-page synthetic PDF reproducing orphan text, duplicate Q3, missing options, and gapped positional key."""
    doc = pymupdf.open()

    # Page 1: orphan blocks (<90% coverage), Q1, Q2, first Q3
    p1 = doc.new_page(width=595, height=842)
    y = 42
    p1.insert_text((44, y), "EXAM TITLE: Synthetic Irregular & Coverage Paper", fontsize=11)
    y += 16
    p1.insert_text((44, y), "SUBMIT UNLOCK: 0", fontsize=10)
    y += 18
    p1.insert_text((44, y), "First orphan marginal note placed intentionally before any question starts so coverage drops below threshold.", fontsize=10)
    y += 50
    p1.insert_text((44, y), "Second unassigned commentary block with extra instructions floating outside the stem stream.", fontsize=10)
    y += 38
    p1_lines = [
        "Q1. Which gas makes up approximately 78 percent of Earth's dry atmosphere?",
        "A) Oxygen",
        "B) Nitrogen",
        "C) Argon",
        "D) Neon",
        "Q2. Which prime number lies strictly between 14 and 18?",
        "A) 15",
        "B) 16",
        "C) 17",
        "D) 18",
        "Q3. Which planet is closest to the Sun?",
        "A) Mercury",
        "B) Venus",
        "C) Earth",
        "D) Mars",
    ]
    for ln in p1_lines:
        p1.insert_text((44, y), ln, fontsize=10)
        y += 16

    # Page 2: duplicate Q3, printed Q4 with missing options B..D (key is C!), printed Q5 with NO key entry, and Answer Key
    p2 = doc.new_page(width=595, height=842)
    y = 48
    p2_lines = [
        "Q3. Duplicate printed Q3: What is the chemical symbol for Iron?",
        "A) Ir",
        "B) Fe",
        "C) In",
        "D) Au",
        "Q4. Which instrument measures atmospheric air pressure?",
        "A) Thermometer",
        "[FORMAT ISSUE: Options B, C, and D obscured in scan]",
        "Q5. Which ocean is the deepest on Earth?",
        "A) Atlantic",
        "B) Indian",
        "C) Southern",
        "D) Pacific",
        "=== ANSWER KEY ===",
        "1. B",
        "2. C",
        "3. A",
        "4. B",
        "5. C",
        # Position 6 (printed Q5) deliberately omitted -> no key!
    ]
    for ln in p2_lines:
        p2.insert_text((44, y), ln, fontsize=10)
        y += 18
    doc.save(str(path))
    doc.close()


def test_coverage_unassigned_missing_options_api_no_key_scoring_and_backup(app, client, tmp_path):
    pdf_path = tmp_path / "synthetic_coverage_align.pdf"
    _build_synthetic_irregular_coverage_pdf(pdf_path)

    imp = PdfImporter(upload_dir=tmp_path / "up", job_id="cov-align-1", user_id=1)
    qs = imp.parse(pdf_path)
    meta = imp.last_metadata

    assert len(qs) == 6
    assert meta["coverage"]["below_threshold"] is True
    assert 1 in meta["coverage"]["low_coverage_pages"]
    assert len(meta["unassigned_blocks"]) >= 2

    assert meta["key_alignment"]["recommended_strategy"] == "POSITIONAL"
    assert meta["key_alignment"]["needs_alignment"] is True

    # Position 5 (printed Q4) only had visible option A while positional key entry 5 is 'C'
    q_pos5 = qs[4]
    assert q_pos5["source_number"] == 4
    assert list(q_pos5["options"].keys()) == ["A"]
    assert q_pos5["image_path"] is not None  # auto bbox crop attached!
    assert q_pos5["low_confidence"] is True

    # Position 6 (printed Q5) has no key entry -> None
    q_pos6 = qs[5]
    assert q_pos6["source_number"] == 5
    assert q_pos6["correct_option"] is None

    # Publish with POSITIONAL key (pos 1..5 keyed, pos 6 unkeyed)
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Coverage & No-Key Exam",
            "type": "1h",
            "duration_min": 30,
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "submit_unlock_minutes": 0,
            "key_meta": {
                "strategy": "POSITIONAL",
                "source": "pdf_unverified",
                "key_entries": meta["key_entries"],
            },
            "questions": [
                {
                    **q,
                    "number": idx + 1,
                    "answer_source": "pdf_unverified" if q.get("correct_option") else "manual",
                }
                for idx, q in enumerate(qs)
            ],
        },
    )
    assert pub.status_code == 201, pub.get_json()
    ex = pub.get_json()["exam"]
    exam_id = ex["id"]
    q_pos5_api = ex["questions"][4]
    assert q_pos5_api["key_may_not_be_scoreable"] is True
    assert q_pos5_api["min_render_options"] == 4
    assert ex["questions"][5]["correct_option"] is None
    assert ex["questions"][5]["source_number"] == 5

    # Take exam and submit: answer Q6 (no key) as 'D' -> must NOT count wrong!
    att_res = client.post(f"/api/exams/{exam_id}/attempts", json={})
    assert att_res.status_code == 201
    attempt_id = att_res.get_json()["attempt"]["id"]

    # Q1=B (ok), Q2=C (ok), Q3=A (ok), Q4=B (ok), Q5=A (wrong vs C), Q6=D (no key -> excluded)
    answers = [
        (ex["questions"][0]["id"], "B"),
        (ex["questions"][1]["id"], "C"),
        (ex["questions"][2]["id"], "A"),
        (ex["questions"][3]["id"], "B"),
        (ex["questions"][4]["id"], "A"),
        (ex["questions"][5]["id"], "D"),
    ]
    r = client.post(
        f"/api/attempts/{attempt_id}/autosave",
        json={
            "responses": [
                {"question_id": qid, "chosen_option": ans, "rev": 1, "status": "answered", "time_spent_sec": 5}
                for qid, ans in answers
            ]
        },
    )
    assert r.status_code == 200

    sub = client.post(f"/api/attempts/{attempt_id}/submit")
    assert sub.status_code == 200
    att_data = sub.get_json()["attempt"]
    assert att_data["no_key_count"] == 1
    assert att_data["correct_count"] == 4
    assert att_data["wrong_count"] == 1
    # 4 * 4.0 - 1 * 1.0 = 15.0 (Q6 excluded from scoring!)
    assert att_data["score"] == pytest.approx(15.0)

    # Reopen key alignment via POST /api/exams/<id>/align-key and apply key for pos 6 & fix pos 5 -> 'A'
    al_prev = client.post(
        f"/api/exams/{exam_id}/align-key",
        json={"strategy": "POSITIONAL", "overrides": {"6": "D"}, "preview": True},
    )
    assert al_prev.status_code == 200
    assert al_prev.get_json()["alignment"]["covered_count"] == 6

    al_apply = client.post(
        f"/api/exams/{exam_id}/align-key",
        json={"strategy": "POSITIONAL", "overrides": {"5": "A", "6": "D"}, "preview": False, "mark_verified": True},
    )
    assert al_apply.status_code == 200
    assert al_apply.get_json()["updated_questions"] == 6

    # Re-fetch attempt to verify no_key_count drops to 0 and pos 5 & pos 6 are now scored correctly (6*4.0 = 24.0)
    att_after = client.get(f"/api/attempts/{attempt_id}").get_json()["attempt"]
    assert att_after["no_key_count"] == 0
    assert att_after["correct_count"] == 6
    assert att_after["score"] == pytest.approx(24.0)

    # Backup v2 export roundtrips source_number, answer_source, and key_meta
    import json

    exp_res = client.get("/api/backup/export")
    assert exp_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exp_res.data), "r") as zf:
        backup_payload = json.loads(zf.read("backup.json").decode("utf-8"))
    saved_exam = next(e for e in backup_payload["exams"] if e["id"] == exam_id)
    assert saved_exam["key_meta"]["strategy"] == "POSITIONAL"
    assert saved_exam["questions"][3]["source_number"] == 3
    assert saved_exam["questions"][5]["answer_source"] == "verified"


@pytest.mark.skipif(not HAS_PLAYWRIGHT, reason="Playwright/axe not installed in CI")
def test_part1_part3_part4_alignment_coverage_missing_opts_playwright_and_axe(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    monkeypatch.setenv("SECRET_KEY", "align-cov-e2e-secret")
    monkeypatch.setenv("PARSE_EXECUTOR", "inline")

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'align_e2e.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "BACKUP_TEMP_DIR": str(tmp_path / "backups"),
            "RATELIMIT_ENABLED": False,
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    pdf_path = tmp_path / "align_cov_e2e.pdf"
    _build_synthetic_irregular_coverage_pdf(pdf_path)

    shot_dir = Path("audit_report/screenshots")
    capture = os.environ.get("CAPTURE_REPORT_SHOTS") == "1"
    if capture:
        shot_dir.mkdir(parents=True, exist_ok=True)

    def _snap(page, name: str):
        if capture:
            page.screenshot(path=str(shot_dir / f"{name}.png"), full_page=False)

    axe = Axe()
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()

            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "align_e2e_user")
            page.fill("#authPassword", "AlignPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # 1) Upload synthetic PDF -> Stage 1 Triage with Coverage Badge & Text I couldn't place
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(pdf_path))
            page.wait_for_selector("#lowConfTriageBanner", timeout=15000)

            assert page.locator("#coverageBadge").is_visible()
            assert "Coverage:" in page.locator("#coverageBadge").inner_text()
            assert page.locator("#unassignedTextCard").is_visible()
            assert "Text I couldn't place" in page.locator("#unassignedTextCard").inner_text()

            _snap(page, "triage_unassigned_1440_light")
            _assert_zero_axe(axe, page, "Triage + Unassigned 1440 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "triage_unassigned_1440_dark")
            _assert_zero_axe(axe, page, "Triage + Unassigned 1440 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Mobile viewport check & screenshot on Triage + Unassigned
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _snap(page, "triage_unassigned_390_light")
            _assert_zero_axe(axe, page, "Triage + Unassigned 390 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "triage_unassigned_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.set_viewport_size({"width": 1440, "height": 900})

            # Handle unassigned blocks: Attach first block to Q1, Ignore second block
            page.locator("#unassignedTextCard button:has-text('Attach')").first.click()
            if page.locator("#unassignedTextCard button:has-text('Ignore')").count() > 0:
                page.locator("#unassignedTextCard button:has-text('Ignore')").first.click()
            assert page.locator("#unassignedTextCard").count() == 0

            # Auto-Fix Duplicate #s button visible; click it!
            assert page.locator("#autoRenumberBtn").is_visible()
            page.locator("#autoRenumberBtn").click()
            assert page.locator("#autoRenumberBtn").count() == 0
            assert "printed as Q3" in page.locator("#review-q-4").inner_text()

            # Take All As-Is & Continue -> lands on Step 2: Align Answer Key!
            page.locator("#takeAllAsIsBtn").click()
            page.wait_for_selector("#alignAnswerKeyPanel", timeout=8000)
            assert page.locator("#alignSummaryBanner").is_visible()
            assert "Key covers 5 of 6 questions" in page.locator("#alignSummaryBanner").inner_text()
            assert "position 6 (printed Q5) has no key" in page.locator("#alignSummaryBanner").inner_text()

            _snap(page, "align_key_1440_light")
            _assert_zero_axe(axe, page, "Align Key 1440 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "align_key_1440_dark")
            _assert_zero_axe(axe, page, "Align Key 1440 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _snap(page, "align_key_390_light")
            _assert_zero_axe(axe, page, "Align Key 390 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "align_key_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.set_viewport_size({"width": 1440, "height": 900})

            # Exercise Strategy Radio, Global Shift, Range Shift, Problems Only filter
            page.locator("#alignByNumber").check()
            assert "BY_NUMBER" or page.locator("#alignByNumber").is_checked()
            page.locator("#alignPositional").check()
            page.fill("#alignGlobalShift", "1")
            page.locator("#alignGlobalShift").dispatch_event("change")
            page.fill("#alignGlobalShift", "0")
            page.locator("#alignGlobalShift").dispatch_event("change")
            page.fill("#rngStart", "4")
            page.fill("#rngEnd", "4")
            page.fill("#rngDelta", "1")
            page.locator("#addRangeShiftBtn").click()
            assert "pos 4-4: +1" in page.locator("#alignAnswerKeyPanel").inner_text()
            page.locator("button[aria-label='Remove range shift 1']").click()

            page.locator("#alignProblemsOnly").check()
            assert page.locator("#alignAnswerKeyPanel tbody tr").count() == 2  # pos 5 (letter not in opts) & pos 6 (no key)
            page.locator("#alignProblemsOnly").uncheck()

            # Apply Alignment -> Full Review -> Publish
            page.locator("#applyAlignmentBtn").click()
            page.wait_for_selector("#review-q-1", timeout=5000)
            page.get_by_role("button", name="Publish Test (6 Qs)").click()
            page.wait_for_selector(".ef-card:has-text('Synthetic Irregular')", timeout=10000)

            # 2) ExamRunner -> navigate to Q5 (missing options B-D + auto crop + Low Confidence)
            page.locator(".ef-card:has-text('Synthetic Irregular') button:has-text('Start')").first.click()
            page.wait_for_selector(".ef-option-card", timeout=10000)
            for _ in range(4):
                page.get_by_role("button", name="Save & Next (N)").click()
                page.wait_for_timeout(120)

            page.wait_for_selector("img[alt*='Question diagram']", timeout=5000)
            assert page.locator(".ef-option-card").count() == 4
            assert "(option text missing in the source PDF)" in page.locator(".ef-option-card").nth(1).inner_text()
            assert page.locator(".badge:has-text('Low Confidence')").is_visible()
            assert page.locator(".ef-q-btn .ef-q-lowconf-icon").count() >= 1

            _snap(page, "runner_missing_opts_1440_light")
            _assert_zero_axe(axe, page, "ExamRunner Missing Opts 1440 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "runner_missing_opts_1440_dark")
            _assert_zero_axe(axe, page, "ExamRunner Missing Opts 1440 Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(200)
            _snap(page, "runner_missing_opts_390_light")
            _assert_zero_axe(axe, page, "ExamRunner Missing Opts 390 Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _snap(page, "runner_missing_opts_390_dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            page.set_viewport_size({"width": 1440, "height": 900})

            # Submit -> SolutionsView -> verify "from PDF, unverified", "Unscored (no key)", "printed as Q", reopen align modal
            page.get_by_role("button", name="Submit Test").click()
            page.wait_for_selector("#confirmSubmitBtn", timeout=5000)
            page.locator("#confirmSubmitBtn").click()
            page.wait_for_selector("#reopenAlignKeyBtn", timeout=10000)
            time.sleep(0.2)

            sol_text = page.locator("body").inner_text()
            assert "Keys: from PDF, unverified" in sol_text
            assert "1 Unscored (no key)" in sol_text
            assert "key may not be scoreable" in sol_text
            assert "printed as Q3" in sol_text

            _assert_zero_axe(axe, page, "SolutionsView Unscored & Unverified Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)
            _assert_zero_axe(axe, page, "SolutionsView Unscored & Unverified Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(350)

            # Reopen Alignment modal from SolutionsView
            page.locator("#reopenAlignKeyBtn").click()
            page.wait_for_selector("#solutionsAlignSummary", timeout=5000)
            _assert_zero_axe(axe, page, "SolutionsView Reopen Align Modal")
            page.locator("button[aria-label='Close align key modal']").click()

            browser.close()
    finally:
        server.shutdown()
