"""Unit, API, CLI repair, and Playwright + Axe tests for shared paragraphs, DM caselets & DI datasets/charts."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timedelta, timezone

import pytest
from werkzeug.serving import make_server

from models import Attempt, ErrorEntry, Exam, Question, QuestionGroup, Response, User, db
from services.importers.core import backfill_missing_question_groups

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
    page.fill("#authPassword", "SharedGrp123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=12000)
    skip_btn = page.get_by_role("button", name="Skip Tour")
    if skip_btn.is_visible(timeout=2000):
        skip_btn.click()


def test_publish_auto_creates_missing_question_groups(client, app):
    """Publishing questions with passage / group_id auto-synthesizes QuestionGroup rows cleanly."""
    payload = {
        "title": "Auto Group Publish Test",
        "type": "1h",
        "groups": [],
        "questions": [
            {
                "number": 1,
                "question_type": "passage",
                "subject": "Verbal Ability",
                "topic": "RC",
                "text": "What is the author's primary argument?",
                "options": {"A": "Alpha", "B": "Beta", "C": "Gamma", "D": "Delta"},
                "correct_option": "A",
                "content_format": "md",
                "group_id": "grp_va_pub",
                "passage": "Shared Verbal paragraph explaining epistemic humility.",
            },
            {
                "number": 2,
                "question_type": "passage",
                "subject": "Data Interpretation",
                "topic": "Tables",
                "text": "Which store grew fastest?",
                "options": {"A": "Store A", "B": "Store B"},
                "correct_option": "B",
                "content_format": "md",
                "passage": "| Store | Growth |\n| --- | --- |\n| Store A | 10% |\n| Store B | 25% |",
            },
        ],
    }
    resp = client.post("/api/exams/publish", json=payload)
    assert resp.status_code in (200, 201), resp.get_data(as_text=True)
    data = resp.get_json()
    exam_id = data.get("exam_id") or (data.get("exam") or {}).get("id")

    with app.app_context():
        groups = QuestionGroup.query.filter_by(exam_id=exam_id).order_by(QuestionGroup.id).all()
        assert len(groups) == 2
        keys = {g.group_key for g in groups}
        assert "grp_va_pub" in keys
        qs = Question.query.filter_by(exam_id=exam_id).order_by(Question.number).all()
        assert all(q.group_id in keys for q in qs)
        assert all((q.passage or "").strip() for q in qs)


def test_backfill_missing_groups_pie_chart_and_recovery_idempotent(app):
    """backfill_missing_question_groups creates missing PDF QuestionGroups, adds pie ```chart```, links duplicates, and recovers (A) keys."""
    with app.app_context():
        u = User(username="backfill_tester", password_hash="pbkdf2:sha256:1$abc$def")
        db.session.add(u)
        db.session.flush()

        # Legacy PDF exam without QuestionGroup rows + missing (A) answer
        ex1 = Exam(user_id=u.id, title="PDF Legacy Exam", type="3h", duration_min=180)
        db.session.add(ex1)
        db.session.flush()

        q1 = Question(
            exam_id=ex1.id, number=1, question_type="single_correct",
            subject="Decision Making", topic="Caselets",
            text="A long decision making stem that uniquely identifies the problem across exams?",
            options_json='{"A":"Option one","B":"Option two","C":"Option three"}',
            correct_option=None,
            explanation="(A) Option one aligns incentives best.",
            group_id="grp_1_legacy",
            passage="DM Caselet: Priya runs a boutique coffee roastery in Bengaluru.",
            content_format="plain",
        )
        # Pie chart group already stored in QuestionGroup with 2-column % table
        ex2 = Exam(user_id=u.id, title="MD DI Pie Exam", type="1h", duration_min=60)
        db.session.add(ex2)
        db.session.flush()

        pie_content = (
            "A pie chart shows how a total of 350 chocolates is shared among five persons.\n\n"
            "| Person | Share | Chocolates (of 350) |\n| :--- | :---: | :---: |\n"
            "| Ravi | 30% | 105 |\n| Ramesh | 25% | 87.5 |\n| Praful | 20% | 70 |\n| Vamshi | 15% | 52.5 |\n| Srujay | 10% | 35 |"
        )
        grp_pie = QuestionGroup(
            exam_id=ex2.id, group_key="grp_1_pie", title="Chocolate distribution (pie chart data)",
            content=pie_content, content_format="md",
        )
        q2 = Question(
            exam_id=ex2.id, number=1, question_type="passage",
            subject="Quantitative Ability", topic="DI",
            text="How many chocolates did Ravi receive?",
            options_json='{"A":"105","B":"90","C":"70"}',
            correct_option="A",
            group_id="grp_1_pie",
            passage=None,
            content_format="md",
        )
        # Separate exam belonging to same user missing its paragraph for exact duplicate Q1
        ex3 = Exam(user_id=u.id, title="Sectional Copy", type="1h", duration_min=60)
        db.session.add(ex3)
        db.session.flush()
        q3 = Question(
            exam_id=ex3.id, number=1, question_type="single_correct",
            subject="Decision Making", topic="Caselets",
            text="A long decision making stem that uniquely identifies the problem across exams?",
            options_json='{"A":"Option one","B":"Option two","C":"Option three"}',
            correct_option="A",
            group_id=None,
            passage=None,
            content_format="plain",
        )
        db.session.add_all([q1, grp_pie, q2, q3])
        db.session.commit()

        s1 = backfill_missing_question_groups()
        db.session.commit()
        assert s1["groups_created"] >= 2  # grp_1_legacy on ex1 + auto group on ex3
        assert s1["answers_recovered"] == 1
        assert s1["pie_charts_added"] == 1
        assert s1["passages_synced"] == 1
        assert s1["questions_linked"] == 1

        db.session.refresh(q1)
        db.session.refresh(q2)
        db.session.refresh(q3)
        db.session.refresh(grp_pie)
        assert q1.correct_option == "A"
        assert QuestionGroup.query.filter_by(exam_id=ex1.id, group_key="grp_1_legacy").first() is not None
        assert "```chart" in (grp_pie.content or "")
        assert "```chart" in (q2.passage or "")
        assert q3.group_id is not None
        assert "Bengaluru" in (q3.passage or "")

        # Idempotent on second run
        s2 = backfill_missing_question_groups()
        assert all(v == 0 for v in s2.values()), f"Expected zero diff on 2nd run, got {s2}"


def test_v1_pdf_quarter_wrap_and_di_chart_attachment(tmp_path):
    """V1.1 PDFs do not split on wrapped 'Q4: 80.' quarter labels and attach raster DI figures to matching questions."""
    import pymupdf
    from PIL import Image

    from services.importers.pdf_importer import PdfImporter

    # Create a tiny synthetic PNG chart
    img_path = tmp_path / "chart.png"
    Image.new("RGB", (240, 140), (30, 90, 180)).save(str(img_path))

    pdf_path = tmp_path / "v1_di_test.pdf"
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((40, 45), "FORMAT: V1.1\nEXAM TYPE: 1h\nSECTION: DI\n")
    p1.insert_text((40, 82), "Q1. [Type: MCQ] Warmup?\nA) Yes\nB) No\n")
    p1.insert_text(
        (40, 125),
        "Q56. [Type: MCQ] Store A - Q1: 40, Q2: 55. The same data is shown in the figure below.\n"
        "Which store led Q1?\nA) A\nB) B\n",
    )
    p1.insert_image(pymupdf.Rect(60, 190, 300, 315), filename=str(img_path))
    p1.insert_text(
        (40, 340),
        "Q57. [Type: MCQ] Store B - Q1: 35, Q2: 50, Q3: 45,\n"
        "Q4: 80. The same data is shown in the figure below.\n"
        "What is the ratio?\nA) 18:25\nB) 16:25\n",
    )
    p1.insert_image(pymupdf.Rect(60, 435, 300, 560), filename=str(img_path))
    p1.insert_text((40, 580), "Q58. [Type: MCQ] What is area?\nA) 50\nB) 60\n")
    p1.insert_text((40, 640), "=== ANSWER KEY ===\n1. A\n56. A\n57. B\n58. A\n")
    doc.save(str(pdf_path))
    doc.close()

    job_dir = tmp_path / "1" / "job"
    job_dir.mkdir(parents=True)
    importer = PdfImporter(upload_dir=tmp_path, job_id="job", user_id=1)
    qs = importer.parse(pdf_path)

    assert importer.last_metadata.get("format") == "v1.1"
    assert [q["number"] for q in qs] == [1, 56, 57, 58]
    q1, q56, q57, _q58 = qs
    assert q1["image_path"] is None
    assert "Q4: 80." in q57["text"]
    assert q57["options"] == {"A": "18:25", "B": "16:25"}
    assert q56["image_path"] is not None
    assert len(q56["figures"]) == 1
    assert q57["image_path"] is not None
    assert len(q57["figures"]) == 1



def test_shared_paragraphs_and_di_charts_render_in_runner_solutions_errors_and_review(app, monkeypatch):
    """Playwright E2E: Verbal paragraph, DM caselet, and DI table+chart render across ExamRunner, Solutions, Error Analysis (card + modal), and TakeTest review with zero axe violations."""
    monkeypatch.setitem(app.config, "MARKDOWN_IMPORT", True)
    axe = axe_mod.Axe()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    chart_spec = json.dumps({
        "type": "pie",
        "title": "Chocolate Share (%)",
        "data": {
            "labels": ["Ravi", "Ramesh", "Praful", "Vamshi", "Srujay"],
            "datasets": [{"label": "Share (%)", "data": [30, 25, 20, 15, 10]}],
        },
    })
    di_markdown = (
        "A pie chart and table describe 350 chocolates.\n\n"
        "| Person | Share |\n| --- | --- |\n"
        "| Ravi | 30% |\n| Ramesh | 25% |\n| Praful | 20% |\n| Vamshi | 15% |\n| Srujay | 10% |\n\n"
        f"```chart\n{chart_spec}\n```"
    )

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
            page = ctx.new_page()
            _register_and_login(page, base_url, "va_dm_di_student")

            with app.app_context():
                u = User.query.filter_by(username="va_dm_di_student").first()
                ex = Exam(user_id=u.id, title="VA DM DI Combined", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()

                # String-keyed QuestionGroups (like real Markdown imports!)
                g_va = QuestionGroup(
                    exam_id=ex.id, group_key="grp_va_str", title="Verbal Reading Passage",
                    content="PASSAGE_VA_UNIQUE: Cognitive plasticity allows rapid skill transfer across domains.",
                    content_format="md",
                )
                g_dm = QuestionGroup(
                    exam_id=ex.id, group_key="grp_dm_str", title="Decision Making Caselet",
                    content="CASELET_DM_UNIQUE: Metro Transit must reduce peak congestion within fixed capex.",
                    content_format="md",
                )
                db.session.add_all([g_va, g_dm])

                # Q1: Verbal with QuestionGroup (q.passage intentionally None to test groupsMap lookup by string group_key!)
                q1 = Question(
                    exam_id=ex.id, number=1, question_type="passage",
                    subject="Verbal Ability", topic="RC",
                    text="Which conclusion follows from cognitive plasticity?",
                    options_json='{"A":"Transfer improves","B":"Transfer fails","C":"None","D":"Unknown"}',
                    correct_option="A", explanation="Plasticity supports transfer.",
                    group_id="grp_va_str", passage=None, content_format="md",
                )
                # Q2: Decision Making with QuestionGroup
                q2 = Question(
                    exam_id=ex.id, number=2, question_type="passage",
                    subject="Decision Making", topic="Urban Policy",
                    text="Which policy balances congestion and budget?",
                    options_json='{"A":"Staggered pricing","B":"Freeze buses"}',
                    correct_option="A", explanation="Staggered pricing eases peaks.",
                    group_id="grp_dm_str", passage=None, content_format="md",
                )
                # Q3: DI set WITHOUT a QuestionGroup row (tests q.passage fallback + Chart.js pie!)
                q3 = Question(
                    exam_id=ex.id, number=3, question_type="passage",
                    subject="Data Interpretation", topic="Pie Charts",
                    text="How many chocolates did Ramesh receive?",
                    options_json='{"A":"87.5","B":"105"}',
                    correct_option="A", explanation="25% of 350 = 87.5.",
                    group_id="grp_di_missing_row", passage=di_markdown, content_format="md",
                )
                db.session.add_all([q1, q2, q3])
                db.session.flush()

                now = datetime.now(timezone.utc)
                att = Attempt(
                    user_id=u.id, exam_id=ex.id, started_at=now - timedelta(minutes=12),
                    submitted_at=now - timedelta(minutes=1), status="submitted",
                    score=1.0, max_score=3.0,
                )
                db.session.add(att)
                db.session.flush()

                db.session.add_all([
                    Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="B", status="answered", is_correct=False),
                    Response(user_id=u.id, attempt_id=att.id, question_id=q2.id, chosen_option="A", status="answered", is_correct=True),
                    Response(user_id=u.id, attempt_id=att.id, question_id=q3.id, chosen_option="B", status="answered", is_correct=False),
                ])
                db.session.add_all([
                    ErrorEntry(user_id=u.id, question_id=q1.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Concept gap", status="Unresolved"),
                    ErrorEntry(user_id=u.id, question_id=q3.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", reason_tag="Calculation error", status="Unresolved"),
                ])
                # Also create an in-progress attempt for ExamRunner check
                att_run = Attempt(
                    user_id=u.id, exam_id=ex.id, started_at=now,
                    ends_at=now + timedelta(minutes=60),
                    remaining_sec=3600,
                    status="in_progress", score=0.0, max_score=3.0,
                )
                db.session.add(att_run)
                db.session.flush()
                db.session.add_all([
                    Response(user_id=u.id, attempt_id=att_run.id, question_id=q1.id, status="not_visited"),
                    Response(user_id=u.id, attempt_id=att_run.id, question_id=q2.id, status="not_visited"),
                    Response(user_id=u.id, attempt_id=att_run.id, question_id=q3.id, status="not_visited"),
                ])
                db.session.commit()
                att_run_id = att_run.id

            # 1. ExamRunner: Q1 Verbal -> Q2 DM -> Q3 DI table + chart
            page.goto(f"{base_url}/#/exam/{att_run_id}", wait_until="networkidle")
            page.wait_for_selector("text=PASSAGE_VA_UNIQUE", timeout=10000)
            _assert_zero_axe(axe, page, "ExamRunner Q1 Verbal Passage")
            page.get_by_role("button", name="Next").click()
            page.wait_for_selector("text=CASELET_DM_UNIQUE", timeout=10000)
            page.get_by_role("button", name="Next").click()
            page.wait_for_selector("canvas.ef-chart-canvas", timeout=10000)
            assert page.locator("table").first.is_visible()
            _assert_zero_axe(axe, page, "ExamRunner Q3 DI Table & Chart")

            # 2. Solutions View timeline -> Open solutions -> Q1 Verbal, Q2 DM, Q3 DI table + chart all visible
            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.get_by_role("button", name="Open solutions").first.click()
            page.wait_for_selector("text=PASSAGE_VA_UNIQUE", timeout=10000)
            page.mouse.move(0, 0)
            page.wait_for_timeout(200)
            assert page.get_by_text("CASELET_DM_UNIQUE").is_visible()
            assert page.locator("canvas.ef-chart-canvas").first.is_visible()
            _assert_zero_axe(axe, page, "Solutions Light Desktop")

            # 3. Error Analysis: main cards & Quick Review modal both show shared paragraph + DI chart
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("[data-testid='error-shared-context']", timeout=10000)
            # Expand any collapsed subject accordion headers so both Verbal & DI contexts are visible
            collapsed = page.locator("button[aria-expanded='false']:has-text('VA DM DI Combined')")
            while collapsed.count() > 0:
                collapsed.first.click()
                page.wait_for_timeout(100)
            assert page.get_by_text("PASSAGE_VA_UNIQUE").is_visible()
            assert page.locator("[data-testid='error-shared-context'] canvas.ef-chart-canvas").count() >= 1
            _assert_zero_axe(axe, page, "Error Analysis Light Desktop")

            # Open Quick Review modal
            page.get_by_role("button", name="Review one by one").click()
            page.wait_for_selector("[data-testid='flash-shared-context']", timeout=10000)
            assert page.locator("[data-testid='flash-shared-context']").is_visible()
            page.get_by_role("button", name="Close review mode").click()

            # Dark theme + Mobile 390x844 check
            page.evaluate("""() => {
                document.documentElement.setAttribute('data-bs-theme', 'dark');
                document.documentElement.setAttribute('data-theme', 'dark');
            }""")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Error Analysis Dark Mobile")

            # 4. Take Test Paste Markdown Review renders rich DI table via <ef-rich>
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("button:has-text('Paste Markdown')", timeout=10000)
            page.locator("button:has-text('Paste Markdown')").click()
            md_sample = (
                ":::group 1-1\nTitle: Retail DI\n\n"
                "| Quarter | Sales |\n| --- | --- |\n| Q1 | 120 |\n| Q2 | 150 |\n:::\n\n"
                "Q1. [Type: MCQ] [Subject: Data Interpretation] Which quarter had higher sales?\n"
                "A) Q1\nB) Q2\n\nAnswers:\n1. B\n"
            )
            page.fill("#markdownQuestions", md_sample)
            page.get_by_role("button", name="Parse Markdown").click()
            # If triage notice appears first, click Review or check if triage banner vs review draft
            if page.locator("button:has-text('Keep all as-is & review')").is_visible(timeout=2000):
                page.locator("button:has-text('Keep all as-is & review')").click()
            page.wait_for_selector("[data-testid='review-shared-context']", timeout=10000)
            assert page.locator("[data-testid='review-shared-context'] table").is_visible()
            _assert_zero_axe(axe, page, "TakeTest Review Shared Context")

            # 5. FormatPanel DI/Verbal/DM snippets, Tidy Paste & date-wise exam sort
            page.get_by_role("button", name="Cancel").first.click()
            # Ensure older + newer exams appear sorted date-wise and switch newest <-> oldest
            with app.app_context():
                u = User.query.filter_by(username="va_dm_di_student").first()
                ex_old = Exam(
                    user_id=u.id, title="Older Archive Test", type="1h", duration_min=60,
                    created_at=datetime.now(timezone.utc) - timedelta(days=5),
                )
                db.session.add(ex_old)
                db.session.flush()
                db.session.add(Question(exam_id=ex_old.id, number=1, question_type="single_correct", text="Old Q?", options_json='{"A":"1","B":"2"}', correct_option="A"))
                db.session.commit()
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#examSortSelect", timeout=10000)
            titles_newest = page.locator("h3.h5").all_text_contents()
            assert titles_newest[0] == "VA DM DI Combined" and "Older Archive Test" in titles_newest
            page.select_option("#examSortSelect", "oldest")
            page.wait_for_timeout(300)
            titles_oldest = page.locator("h3.h5").all_text_contents()
            assert titles_oldest[0] == "Older Archive Test"

            # Search tests on Take Test
            page.fill("#examSearchInput", "Older Archive")
            page.wait_for_timeout(150)
            assert page.locator("h3.h5").all_text_contents() == ["Older Archive Test"]
            page.fill("#examSearchInput", "")

            # Paste outer-fenced LLM output with DI pie chart + stray --- divider, run Tidy Paste, then Parse & check Chart.js renders!
            if page.locator("button:has-text('Paste Markdown')").is_visible(timeout=1500):
                page.locator("button:has-text('Paste Markdown')").click()
            raw_llm_paste = (
                "```markdown\n"
                "FORMAT: V1.2\n"
                "EXAM TITLE: Tidy Paste DI Test\n"
                "EXAM TYPE: 1h\n\n"
                "::: group 1-1 title=\"DI: Tidy Chart Set\"\n"
                "| Segment | Share |\n| --- | --- |\n| Alpha | 60% |\n| Beta | 40% |\n\n"
                "```chart\n"
                '{"type":"pie","title":"Segments","labels":["Alpha","Beta"],"datasets":[{"label":"Share","data":[60,40]}]}\n'
                "```\n"
                ":::\n"
                "Q1. [Type: Passage] What is Alpha's share?\n"
                "A) 60%\n"
                "B) 40%\n"
                "---\n\n"
                "S1. Answer: A. Directly from table.\n"
                "```\n"
            )
            page.fill("#markdownQuestions", raw_llm_paste)
            page.click("#tidyMarkdownBtn")
            tidied_val = page.input_value("#markdownQuestions")
            assert not tidied_val.startswith("```markdown")
            assert ":::group 1-1" in tidied_val
            assert "\n---\n" not in tidied_val
            page.get_by_role("button", name="Parse Markdown").click()
            if page.locator("button:has-text('Keep all as-is & review')").is_visible(timeout=2000):
                page.locator("button:has-text('Keep all as-is & review')").click()
            page.wait_for_selector("[data-testid='review-shared-context'] canvas.ef-chart-canvas", timeout=10000)
            _assert_zero_axe(axe, page, "TakeTest Tidy Paste DI Chart Review")
            page.get_by_role("button", name="Cancel").first.click()

            # 6. Dashboard recent attempts search/sort & Solutions/Error search + Remove Test everywhere
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.wait_for_selector("#dashRecentSearch", timeout=10000)
            page.fill("#dashRecentSearch", "VA DM DI")
            page.wait_for_timeout(150)
            assert page.get_by_text("VA DM DI Combined").first.is_visible()
            _assert_zero_axe(axe, page, "Dashboard Recent Search & Sort")

            # Also seed a submitted attempt for Older Archive Test so Solutions shows date-wise exam cards
            with app.app_context():
                u = User.query.filter_by(username="va_dm_di_student").first()
                ex_old = Exam.query.filter_by(user_id=u.id, title="Older Archive Test").first()
                q_old = Question.query.filter_by(exam_id=ex_old.id).first()
                old_dt = datetime.now(timezone.utc) - timedelta(days=5)
                att_old = Attempt(
                    user_id=u.id, exam_id=ex_old.id, started_at=old_dt, submitted_at=old_dt + timedelta(minutes=10),
                    status="submitted", score=4.0, max_score=4.0,
                )
                db.session.add(att_old)
                db.session.flush()
                db.session.add(Response(user_id=u.id, attempt_id=att_old.id, question_id=q_old.id, chosen_option="A", status="answered", is_correct=True))
                db.session.commit()

            page.goto(f"{base_url}/#/solutions", wait_until="networkidle")
            page.wait_for_selector("#solutionsTestCardsGrid .ef-err-test-card", timeout=10000)
            sol_titles_newest = page.locator("#solutionsTestCardsGrid .ef-err-test-card-title").all_text_contents()
            assert sol_titles_newest[0] == "VA DM DI Combined" and sol_titles_newest[-1] == "Older Archive Test"

            # Click Older Archive Test card -> opens #/solutions/<attemptId>, back to timeline flips sort, axe Light & Dark zero violations, Delete button works directly
            page.locator("#solutionsTestCardsGrid .ef-err-test-card-btn:has-text('Older Archive Test')").click()
            page.wait_for_selector("text=Old Q?", timeout=8000)
            page.locator("nav[aria-label='Breadcrumb']").get_by_role("link", name="Answers & Solutions").click()
            page.wait_for_selector("#solutionsSortSelect", timeout=8000)
            page.select_option("#solutionsSortSelect", "oldest")
            page.wait_for_timeout(150)
            oldest_titles = page.locator("#solutionsTestCardsGrid .ef-err-test-card-title").all_text_contents()
            assert oldest_titles[0] == "Older Archive Test" and oldest_titles[-1] == "VA DM DI Combined"
            page.select_option("#solutionsSortSelect", "newest")
            _assert_zero_axe(axe, page, "Solutions Date Cards Light")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)
            _assert_zero_axe(axe, page, "Solutions Date Cards Dark")
            page.evaluate("store.toggleTheme()")
            page.wait_for_timeout(300)

            page.locator("#solutionsTestCardsGrid button[aria-label='Delete test Older Archive Test']").click()
            page.wait_for_timeout(300)
            rem_titles = page.locator("#solutionsTestCardsGrid .ef-err-test-card-title").all_text_contents()
            assert "Older Archive Test" not in rem_titles and "VA DM DI Combined" in rem_titles

            page.locator("#solutionsTestCardsGrid .ef-err-test-card:has-text('VA DM DI Combined') button:has-text('Open solutions')").first.click()
            page.wait_for_selector("#solutionsQuestionSearch", timeout=10000)
            page.fill("#solutionsQuestionSearch", "Plasticity supports transfer")
            page.wait_for_timeout(150)
            assert page.get_by_text("PASSAGE_VA_UNIQUE").is_visible()
            page.fill("#solutionsQuestionSearch", "")
            page.click("#solutionsDeleteExamBtn")
            page.wait_for_selector("text=No submitted attempts yet", timeout=10000)
            _assert_zero_axe(axe, page, "Solutions After Exam Removal")

            # Verify Error Analysis & Dashboard also cleared the removed test automatically
            page.goto(f"{base_url}/#/errors", wait_until="networkidle")
            page.wait_for_selector("text=No mistakes found", timeout=10000)
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.wait_for_selector("text=No attempts recorded yet", timeout=10000)

            ctx.close()
            browser.close()
    finally:
        server.shutdown()


def test_exams_date_sort_api_and_updated_prompts_and_samples(client, app):
    """GET /api/exams?sort=newest|oldest orders strictly by date, and AI prompts/samples teach parser-exact DI/group rules."""
    with app.app_context():
        u = User.query.order_by(User.id).first()
        ex_old = Exam(user_id=u.id, title="Jan Test", type="1h", duration_min=60, created_at=datetime.now(timezone.utc) - timedelta(days=10))
        ex_new = Exam(user_id=u.id, title="Dec Test", type="1h", duration_min=60, created_at=datetime.now(timezone.utc))
        db.session.add_all([ex_old, ex_new])
        db.session.commit()

    r_newest = client.get("/api/exams?type=1h&sort=newest")
    assert r_newest.status_code == 200
    titles_new = [e["title"] for e in r_newest.get_json()["exams"]]
    assert titles_new.index("Dec Test") < titles_new.index("Jan Test")

    r_oldest = client.get("/api/exams?type=1h&sort=oldest")
    assert r_oldest.status_code == 200
    titles_old = [e["title"] for e in r_oldest.get_json()["exams"]]
    assert titles_old.index("Jan Test") < titles_old.index("Dec Test")

    pr12 = client.get("/api/import/generator-prompt-v1-2").data.decode("utf-8")
    assert ":::group 1-3" in pr12
    assert "```chart" in pr12
    assert "Q4: 80." in pr12
    assert "SNAP 2019" in pr12
    assert "<u>phrase</u>" in pr12
    assert "[SigFigs: 3]" in pr12
    assert "PRE-OUTPUT VALIDATION CHECKLIST" in pr12

    pr11 = client.get("/api/import/generator-prompt").data.decode("utf-8")
    assert "Passage (Q. a-b):" in pr11
    assert ":::group a-b" in pr11
    assert "[Year:" in pr11
    assert "<u>phrase</u>" in pr11
    assert "Model answer:" in pr11
    assert "Q4:" in pr11

    samples_payload = client.get("/api/import/samples").get_json()
    assert "FORMAT: V1.2" in samples_payload["prompt_v12"]
    assert "FORMAT: V1.1" in samples_payload["prompt_v11"]
    samples = samples_payload["samples"]
    assert any(s["id"] == "di_va_dm_mini" and "```chart" in s["markdown"] for s in samples)


def test_delete_exam_hides_from_attempts_errors_analytics_and_retry(client, app):
    """Deleting a test hides it across /api/exams, /api/attempts, /api/errors, /api/analytics/summary, and /api/errors/retry; restore brings it back."""
    with app.app_context():
        u = User.query.order_by(User.id).first()
        ex = Exam(user_id=u.id, title="Delete Cascade Verification Test", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q1 = Question(
            exam_id=ex.id, number=1, question_type="single_correct", subject="Quant",
            topic="Arithmetic", text="2+2=?", options_json='{"A":"3","B":"4"}', correct_option="B",
        )
        db.session.add(q1)
        db.session.flush()
        now = datetime.now(timezone.utc)
        att = Attempt(
            user_id=u.id, exam_id=ex.id, started_at=now - timedelta(minutes=5),
            submitted_at=now, status="submitted", score=0.0, max_score=4.0,
        )
        db.session.add(att)
        db.session.flush()
        db.session.add(Response(user_id=u.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", status="answered", is_correct=False))
        db.session.add(ErrorEntry(user_id=u.id, question_id=q1.id, attempt_id=att.id, last_attempt_id=att.id, miss_count=1, exam_type="1h", status="Unresolved"))
        db.session.commit()
        ex_id, att_id = ex.id, att.id

    assert client.delete(f"/api/exams/{ex_id}").status_code == 200
    assert ex_id not in [e["id"] for e in client.get("/api/exams?type=1h").get_json()["exams"]]
    assert att_id not in [a["id"] for a in client.get("/api/attempts").get_json()["attempts"]]
    assert client.get(f"/api/attempts/{att_id}").status_code == 404
    assert ex_id not in [err["exam_id"] for err in client.get("/api/errors").get_json()["errors"]]
    assert ex_id not in [ra["exam_id"] for ra in client.get("/api/analytics/summary?type=all").get_json()["recent_attempts"]]
    assert client.post("/api/errors/retry", json={"exam_type": "all"}).status_code == 400

    assert client.post(f"/api/exams/{ex_id}/restore").status_code == 200
    assert att_id in [a["id"] for a in client.get("/api/attempts").get_json()["attempts"]]
    assert client.get(f"/api/attempts/{att_id}").status_code == 200
    assert ex_id in [err["exam_id"] for err in client.get("/api/errors").get_json()["errors"]]


