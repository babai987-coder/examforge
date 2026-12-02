"""Golden, regression, robustness, and 10-layout benchmark tests for PdfImporter v3.1."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from app import create_app
from models import Attempt, Exam, ParseJob, Question, User, db
from services.importers.pdf_importer import (
    ANSWER_KEY_HEADER_RE,
    PARSER_VERSION,
    PdfImporter,
    _parse_answer_lines,
    normalize_text,
)


def _make_pdf(path: Path, pages_spec: list[dict]) -> Path:
    """Create a synthetic PDF using PyMuPDF from page specs."""
    doc = pymupdf.open()
    for spec in pages_spec:
        w = spec.get("width", 595)
        h = spec.get("height", 842)
        page = doc.new_page(width=w, height=h)
        for item in spec.get("texts", []):
            x, y, txt = item[0], item[1], item[2]
            fontsize = item[3] if len(item) > 3 else 11
            page.insert_text((x, y), txt, fontsize=fontsize)
        for rect in spec.get("rects", []):
            page.draw_rect(pymupdf.Rect(*rect), color=(0, 0, 0), width=1.5)
        for line in spec.get("lines", []):
            page.draw_line(pymupdf.Point(line[0], line[1]), pymupdf.Point(line[2], line[3]), color=(0, 0, 0), width=1.2)
    doc.save(str(path))
    doc.close()
    return path


def _build_v1_lines(total_q: int = 60, break_q17: bool = False, mismatch_q5: bool = False) -> list[str]:
    lines = [
        "EXAM TITLE: All India Mock Test V1",
        "EXAM TYPE: 2 HOUR",
        f"TOTAL QUESTIONS: {total_q}",
        "MARKS PER CORRECT: 4.0",
        "NEGATIVE MARKING: 1.0",
    ]
    subjects = ["Physics", "Chemistry", "Mathematics"]
    diffs = ["Easy", "Medium", "Hard"]
    for i in range(1, total_q + 1):
        if i == 1:
            lines.append(f"SECTION: {subjects[0]}")
        elif i == 21:
            lines.append(f"SECTION: {subjects[1]}")
        elif i == 41:
            lines.append(f"SECTION: {subjects[2]}")
        diff = diffs[(i - 1) % 3]
        lines.append(f"Q{i}. [Topic: Topic{i}] [Difficulty: {diff}] What is the value of expression {i}?")
        lines.append(f"A) {i * 10}")
        lines.append(f"B) {i * 10 + 1}")
        if not (break_q17 and i == 17):
            lines.append(f"C) {i * 10 + 2}")
        lines.append(f"D) {i * 10 + 3}")

    lines.append("=== ANSWER KEY ===")
    letters = ["A", "B", "C", "D"]
    for i in range(1, total_q + 1):
        lines.append(f"{i}. {letters[(i - 1) % 4]}")

    lines.append("=== SOLUTIONS ===")
    for i in range(1, total_q + 1):
        ans = letters[(i - 1) % 4]
        if mismatch_q5 and i == 5:
            ans = "D" if ans != "D" else "A"
        lines.append(f"S{i}. Answer: {ans}. Step-by-step derivation for question {i}.")
    return lines


def _paginate_lines(lines: list[str], lines_per_page: int = 48) -> list[dict]:
    pages = []
    for start in range(0, len(lines), lines_per_page):
        chunk = lines[start : start + lines_per_page]
        texts = [(50, 55 + idx * 15, ln, 10) for idx, ln in enumerate(chunk)]
        pages.append({"texts": texts})
    return pages


@pytest.fixture()
def client_and_app(tmp_path):
    db_path = tmp_path / "test_v3.db"
    up_dir = tmp_path / "uploads"
    ca_dir = tmp_path / "cache"
    up_dir.mkdir()
    ca_dir.mkdir()
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(up_dir),
            "CACHE_FOLDER": str(ca_dir),
            "SECRET_KEY": "test-secret-v3",
        }
    )
    with app.app_context():
        db.create_all()
        u = User(username="v3user", password_hash="x", is_admin=True)
        u.set_password("StrongPass123!")
        db.session.add(u)
        db.session.commit()
    client = app.test_client()
    me_res = client.get("/api/auth/me")
    csrf = (me_res.get_json() or {}).get("csrf_token", "")
    login_res = client.post(
        "/api/auth/login",
        json={"username": "v3user", "password": "StrongPass123!"},
        headers={"X-CSRF-Token": csrf},
    )
    csrf = (login_res.get_json() or {}).get("csrf_token", csrf)
    yield client, app, tmp_path, csrf


def test_parser_version_is_3_1():
    assert PARSER_VERSION == "3.1"


def test_generic_answer_key_section_marker_is_recognized():
    assert ANSWER_KEY_HEADER_RE.match("=== ANSWER KEY ===")


def test_format_v1_60_questions_golden(tmp_path):
    pdf_path = _make_pdf(tmp_path / "v1_60.pdf", _paginate_lines(_build_v1_lines(60)))
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="v1_60", user_id=1)
    qs = imp.parse(pdf_path)

    assert len(qs) == 60
    assert imp.last_metadata["validation_banner"] == "Format V1 verified"
    assert imp.last_metadata["exam_meta"]["title"] == "All India Mock Test V1"
    assert imp.last_metadata["exam_meta"]["type"] == "2h"
    assert imp.last_metadata["exam_meta"]["marks_correct"] == 4.0
    assert imp.last_metadata["exam_meta"]["marks_negative"] == 1.0
    assert qs[0]["subject"] == "Physics"
    assert qs[20]["subject"] == "Chemistry"
    assert qs[40]["subject"] == "Mathematics"
    assert qs[0]["topic"] == "Topic1"
    assert qs[0]["difficulty"] == "Easy"
    assert "[Topic:" not in qs[0]["text"]
    assert "[Difficulty:" not in qs[0]["text"]
    assert qs[0]["correct_option"] == "A"
    assert "Step-by-step derivation for question 1" in qs[0]["explanation"]

    # Standalone answer key & solutions PDFs understand V1
    ak = PdfImporter.parse_answer_key_pdf(pdf_path, expected_count=60)
    assert len(ak) == 60
    sols = PdfImporter.parse_solutions_pdf(pdf_path)
    assert len(sols["solutions"]) == 60


def test_format_v1_deliberate_errors(tmp_path):
    lines = _build_v1_lines(20, break_q17=True, mismatch_q5=True)
    # Also make total mismatch by removing Q20? Keep 20 but Q17 has 3 options and Q5 mismatches
    pdf_path = _make_pdf(tmp_path / "v1_err.pdf", _paginate_lines(lines))
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="v1_err", user_id=1)
    imp.parse(pdf_path)

    banner = imp.last_metadata["validation_banner"]
    assert banner != "Format V1 verified"
    assert "Q17" in banner and "gap" in banner.lower()
    assert "Q5 solution answer" in banner


def test_b1_page_noise_mid_page_digit_preserved(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "b1.pdf",
        [
            {
                "texts": [
                    (280, 20, "1"),  # top 6% (< 50.5) -> removed
                    (50, 200, "Q1. Compute 40 + 2:"),
                    (50, 220, "42"),  # mid-page pure digit -> MUST be preserved!
                    (50, 240, "A) 41"),
                    (50, 260, "B) 42"),
                    (50, 280, "C) 43"),
                    (50, 300, "D) 44"),
                    (280, 825, "Page 1 of 5"),  # bottom 6% (> 791.5) -> removed
                ]
            }
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="b1", user_id=1)
    qs = imp.parse(pdf_path)
    assert len(qs) == 1
    assert "42" in qs[0]["text"]
    assert "Page 1 of 5" not in qs[0]["text"]


def test_b2_repeated_option_d_not_removed_as_footer(tmp_path):
    pages = []
    for p in range(1, 4):
        pages.append(
            {
                "texts": [
                    (50, 25, "Confidential Coaching Header"),
                    (50, 200, f"Q{p}. Question {p} text"),
                    (50, 220, "A) Opt A"),
                    (50, 240, "B) Opt B"),
                    (50, 260, "C) Opt C"),
                    (50, 795, "D) None of the above"),  # bottom 8% AND repeated across 3 pages!
                ]
            }
        )
    pdf_path = _make_pdf(tmp_path / "b2.pdf", pages)
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="b2", user_id=1)
    qs = imp.parse(pdf_path)
    assert len(qs) == 3
    for q in qs:
        assert q["options"]["D"] == "None of the above"
        assert "Confidential Coaching Header" not in q["text"]


def test_b3_answer_key_strict_and_coverage_error(client_and_app):
    client, app, tmp_path, csrf = client_and_app
    assert _parse_answer_lines(["Physics Test 2026 A", "10 apples"]) == {}

    # PDF with only 1 answer out of 4 questions (< 50% coverage)
    ak_pdf = _make_pdf(tmp_path / "ak_low.pdf", [{"texts": [(50, 100, "1. A")]}])
    with pytest.raises(ValueError, match="50%"):
        PdfImporter.parse_answer_key_pdf(ak_pdf, expected_count=4)

    # Also test endpoint /api/exams/<id>/answer-key rejects < 50%
    with app.app_context():
        user = User.query.filter_by(username="v3user").first()
        ex = Exam(user_id=user.id, title="Cov Test", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        for i in range(1, 5):
            q = Question(exam_id=ex.id, number=i, text=f"Q{i}")
            q.options = {"A": "1", "B": "2", "C": "3", "D": "4"}
            db.session.add(q)
        db.session.commit()
        ex_id = ex.id

    with ak_pdf.open("rb") as fh:
        resp = client.post(
            f"/api/exams/{ex_id}/answer-key",
            data={"file": (fh, "ak_low.pdf")},
            headers={"X-CSRF-Token": csrf},
        )
    assert resp.status_code == 400
    assert "50%" in resp.get_json()["error"]


def test_b4_passage_header_requires_colon_or_q_range(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "b4.pdf",
        [
            {
                "texts": [
                    (50, 100, "Q1. Direction of force is downward and"),
                    (50, 118, "Passage of light through glass is refracted."),
                    (50, 140, "A) True"),
                    (50, 160, "B) False"),
                    (50, 180, "C) Both"),
                    (50, 200, "D) None"),
                    (50, 240, "Passage (Q2-Q3): Read the paragraph carefully."),
                    (50, 260, "Q2. What is the main idea?"),
                    (50, 280, "A) Alpha"),
                    (50, 300, "B) Beta"),
                    (50, 320, "C) Gamma"),
                    (50, 340, "D) Delta"),
                ]
            }
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="b4", user_id=1)
    qs = imp.parse(pdf_path)
    assert len(qs) == 2
    assert qs[0]["passage"] is None
    assert "Direction of force" in qs[0]["text"]
    assert "Passage of light" in qs[0]["text"]
    assert qs[1]["passage"] is not None
    assert "Read the paragraph carefully." in qs[1]["passage"]
    assert "Read the paragraph carefully." not in qs[1]["text"]


def test_b5_numeric_opt_does_not_swallow_next_question(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "b5.pdf",
        [
            {
                "texts": [
                    (50, 100, "1. First question?"),
                    (50, 120, "A) One"),
                    (50, 140, "B) Two"),
                    (50, 160, "C) Three"),
                    (50, 200, "2. Next question?"),
                    (50, 220, "A) Four"),
                    (50, 240, "B) Five"),
                    (50, 260, "C) Six"),
                    (50, 280, "D) Seven"),
                ]
            }
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="b5", user_id=1)
    qs = imp.parse(pdf_path)
    assert len(qs) == 2
    assert qs[0]["number"] == 1
    assert qs[1]["number"] == 2
    assert "Next question" in qs[1]["text"]


def test_numbered_word_list_with_lettered_sequence_options(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "dictionary-order.pdf",
        [
            {
                "texts": [
                    (50, 100, "21. Arrange the given words in the sequence in which they occur in the"),
                    (50, 118, "dictionary and then choose the correct sequence:"),
                    (50, 138, "1. Juncture"),
                    (50, 156, "2. Justice"),
                    (50, 174, "3. Jumbo"),
                    (50, 192, "4. Junior"),
                    (50, 222, "- (A) 3, 4, 1, 2"),
                    (50, 240, "- (B) 3, 1, 4, 2"),
                    (50, 258, "- (C) 3, 4, 2, 1"),
                    (50, 276, "- (D) 4, 3, 1, 2"),
                ]
            }
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="dict-order", user_id=1)
    qs = imp.parse(pdf_path)

    assert len(qs) == 1
    assert qs[0]["number"] == 21
    assert "1. Juncture" in qs[0]["text"]
    assert "4. Junior" in qs[0]["text"]
    assert qs[0]["options"] == {
        "A": "3, 4, 1, 2",
        "B": "3, 1, 4, 2",
        "C": "3, 4, 2, 1",
        "D": "4, 3, 1, 2",
    }


def test_b6_solutions_numbered_step_does_not_restart(tmp_path):
    sol_pdf = _make_pdf(
        tmp_path / "b6.pdf",
        [
            {
                "texts": [
                    (50, 100, "S1. First solution:"),
                    (50, 120, "1. Write formula F = ma"),
                    (50, 140, "2. Substitute values m=2, a=3"),
                    (50, 160, "S2. Second solution:"),
                    (50, 180, "Result is 10."),
                ]
            }
        ],
    )
    res = PdfImporter.parse_solutions_pdf(sol_pdf)
    assert 1 in res["solutions"] and 2 in res["solutions"]
    assert "2. Substitute values" in res["solutions"][1]
    assert "Result is 10." in res["solutions"][2]


def test_robustness_normalization_inline_garbled_vector_and_reparse(client_and_app, monkeypatch):
    client, app, tmp_path, csrf = client_and_app

    # 1. Normalization: ligatures, de-hyphenation, newlines, zero-width
    norm = normalize_text("ﬁrst ﬂow re-\nsult\u200b\nsecond line")
    assert norm == "first flow result\nsecond line"

    # 2. Single-space inline options + vector diagram
    vec_pdf = _make_pdf(
        tmp_path / "vec.pdf",
        [
            {
                "texts": [
                    (50, 100, "Q1. Identify the shape:"),
                    (50, 180, "A) Circle B) Square C) Triangle D) Hexagon"),
                ],
                "rects": [(60, 115, 130, 165)],
            }
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="vec1", user_id=1)
    qs = imp.parse(vec_pdf)
    assert len(qs) == 1
    assert qs[0]["options"] == {"A": "Circle", "B": "Square", "C": "Triangle", "D": "Hexagon"}
    assert qs[0]["image_path"] is not None

    # 3. Garbled text -> auto-snapshot with warning & bbox crop
    garbled_pdf = _make_pdf(
        tmp_path / "garbled.pdf",
        [{"texts": [(50, 100, "Q1. broken font"), (50, 120, "A) 1 B) 2 C) 3 D) 4")]}],
    )
    orig_get_text = pymupdf.Page.get_text

    def _garbled_get_text(self, option="text", *args, **kwargs):
        res = orig_get_text(self, option, *args, **kwargs)
        if option == "dict" and isinstance(res, dict):
            for b in res.get("blocks", []):
                for ln in b.get("lines", []):
                    for sp in ln.get("spans", []):
                        if "broken font" in sp.get("text", ""):
                            sp["text"] = "Q1. \ufffd\ufffd\ufffd broken font"
        return res

    monkeypatch.setattr(pymupdf.Page, "get_text", _garbled_get_text)
    imp_g = PdfImporter(upload_dir=tmp_path / "uploads", job_id="garb1", user_id=1)
    qs_g = imp_g.parse(garbled_pdf)
    monkeypatch.undo()
    assert qs_g[0]["is_snapshot"] is True
    assert any("Garbled" in w for w in qs_g[0]["warnings"])
    assert qs_g[0]["image_path"] is not None

    # 4. Reparse-page endpoint
    with app.app_context():
        user = User.query.filter_by(username="v3user").first()
        job_dir = Path(app.config["UPLOAD_FOLDER"]) / str(user.id) / "rpjob1"
        job_dir.mkdir(parents=True, exist_ok=True)
        _make_pdf(
            job_dir / "src.pdf",
            [
                {
                    "texts": [
                        (50, 100, "Q1. Left col question"),
                        (50, 120, "A) L1 B) L2 C) L3 D) L4"),
                        (320, 100, "Q2. Right col question"),
                        (320, 120, "A) R1 B) R2 C) R3 D) R4"),
                    ]
                }
            ],
        )
        db.session.add(ParseJob(id="rpjob1", user_id=user.id, filename="src.pdf", sha256="abc123", status="completed"))
        db.session.commit()

    resp = client.post(
        "/api/import/reparse-page",
        json={"job_id": "rpjob1", "page_number": 1, "mode": "2col"},
        headers={"X-CSRF-Token": csrf},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["questions"]) == 2


def test_dashboard_difficulty_accuracy(client_and_app):
    client, app, _tmp, _csrf = client_and_app
    with app.app_context():
        user = User.query.filter_by(username="v3user").first()
        ex = Exam(user_id=user.id, title="Diff Exam", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q1 = Question(exam_id=ex.id, number=1, text="Easy Q", correct_option="A", difficulty="Easy")
        q2 = Question(exam_id=ex.id, number=2, text="Hard Q", correct_option="B", difficulty="Hard")
        q1.options = {"A": "1", "B": "2", "C": "3", "D": "4"}
        q2.options = {"A": "1", "B": "2", "C": "3", "D": "4"}
        db.session.add_all([q1, q2])
        db.session.flush()
        att = Attempt(user_id=user.id, exam_id=ex.id, status="submitted", score=4.0, max_score=8.0)
        db.session.add(att)
        db.session.flush()
        from models import Response

        db.session.add(Response(user_id=user.id, attempt_id=att.id, question_id=q1.id, chosen_option="A", is_correct=True))
        db.session.add(Response(user_id=user.id, attempt_id=att.id, question_id=q2.id, chosen_option="C", is_correct=False))
        db.session.commit()

    resp = client.get("/api/analytics/summary")
    assert resp.status_code == 200
    diff_acc = resp.get_json()["charts"]["difficulty_accuracy"]
    by_diff = {d["difficulty"]: d["accuracy_pct"] for d in diff_acc}
    assert by_diff["Easy"] == 100.0
    assert by_diff["Hard"] == 0.0


def test_10_layout_pdfs_benchmark(tmp_path):
    """Benchmark 10 distinct PDF layouts and print parse accuracy per PDF."""
    layouts = [
        ("01_single_col_clean", [{"texts": [(50, 80, "Q1. Clean Q?"), (50, 100, "A) 1"), (50, 118, "B) 2"), (50, 136, "C) 3"), (50, 154, "D) 4"), (50, 200, "Q2. Second Q?"), (50, 218, "A) 5"), (50, 236, "B) 6"), (50, 254, "C) 7"), (50, 272, "D) 8")]}], 2),
        ("02_two_col_academic", [{"texts": [(40, 80, "Q1. Left Q"), (40, 100, "A) A1"), (40, 118, "B) B1"), (40, 136, "C) C1"), (40, 154, "D) D1"), (320, 80, "Q2. Right Q"), (320, 100, "A) A2"), (320, 118, "B) B2"), (320, 136, "C) C2"), (320, 154, "D) D2")]}], 2),
        ("03_two_col_fullwidth_passage", [{"texts": [(40, 60, "Passage (Q1-Q2): Full width shared context across columns."), (40, 120, "Q1. Col1 Q"), (40, 140, "A) 1"), (40, 158, "B) 2"), (40, 176, "C) 3"), (40, 194, "D) 4"), (320, 120, "Q2. Col2 Q"), (320, 140, "A) 5"), (320, 158, "B) 6"), (320, 176, "C) 7"), (320, 194, "D) 8")]}], 2),
        ("04_inline_single_space", [{"texts": [(50, 80, "Q1. Inline opts?"), (50, 100, "A) Red B) Blue C) Green D) Yellow")]}], 1),
        ("05_numeric_options", [{"texts": [(50, 80, "Q1. Numeric opt Q?"), (50, 100, "1. Ten"), (50, 118, "2. Twenty"), (50, 136, "3. Thirty"), (50, 154, "4. Forty")]}], 1),
        ("06_ligatures_dehyphen", [{"texts": [(50, 80, "Q1. Find ﬁnal ﬂow re-"), (50, 96, "sult of x?"), (50, 118, "A) 1"), (50, 136, "B) 2"), (50, 154, "C) 3"), (50, 172, "D) 4")]}], 1),
        ("07_vector_diagram", [{"texts": [(50, 80, "Q1. Area of box?"), (50, 180, "A) 1 B) 2 C) 3 D) 4")], "rects": [(60, 100, 130, 150)]}], 1),
        ("08_repeated_opt_d_footer", [{"texts": [(50, 100, "Q1. First"), (50, 120, "A) 1"), (50, 140, "B) 2"), (50, 160, "C) 3"), (50, 795, "D) None of the above")]}, {"texts": [(50, 100, "Q2. Second"), (50, 120, "A) 1"), (50, 140, "B) 2"), (50, 160, "C) 3"), (50, 795, "D) None of the above")]}], 2),
        ("09_embedded_answer_key", [{"texts": [(50, 80, "Q1. Embedded key?"), (50, 100, "A) Yes B) No C) Maybe D) NA"), (50, 150, "Answer Key"), (50, 170, "1. A")]}], 1),
        ("10_format_v1_60q", _paginate_lines(_build_v1_lines(60)), 60),
    ]

    print("\n=== PDF Importer v3.0 Accuracy Benchmark (formula: parsed_valid / expected * 100) ===")
    for name, pages_spec, expected in layouts:
        pdf_path = _make_pdf(tmp_path / f"{name}.pdf", pages_spec)
        imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id=f"bench_{name}", user_id=1)
        qs = imp.parse(pdf_path)
        valid = sum(
            1
            for q in qs
            if len(q.get("options", {})) >= 2
            and all(str(v).strip() for v in q.get("options", {}).values())
        )
        acc = (valid / expected) * 100.0 if expected else 0.0
        print(f"  {name}: {valid}/{expected} ({acc:.1f}%)")
        assert acc == 100.0
