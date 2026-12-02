"""Section D tests: Format V1.1 parser (tags, A-J, typed keys, solutions, banner) and V1 backward regression."""

from __future__ import annotations

import pymupdf

from services.importers.pdf_importer import PdfImporter
from tests.test_pdf_importer_v3 import _build_v1_lines


def _write_pdf(path, lines: list[str]) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 45
    for ln in lines:
        if y > 790:
            page = doc.new_page(width=595, height=842)
            y = 45
        page.insert_text((45, y), ln, fontsize=10)
        y += 15
    doc.save(str(path))
    doc.close()


def test_golden_format_v1_1_all_types_and_banner(tmp_path):
    pdf_path = tmp_path / "golden_v1_1.pdf"
    lines = [
        "FORMAT: V1.1",
        "EXAM TITLE: Golden V1.1 All Types",
        "EXAM TYPE: 2 HOURS",
        "TOTAL QUESTIONS: 7",
        "MARKS PER CORRECT: 4.0",
        "NEGATIVE MARKING: 1.0",
        "SUBMIT UNLOCK: 8",
        "SECTION: Physics",
        "Q1. [Topic: Optics] [Difficulty: Easy] [Type: MCQ] [Marks: 5] [Negative: 1.25] Choose the 6-option value.",
        "A) 1",
        "B) 2",
        "C) 3",
        "D) 4",
        "E) 5",
        "F) 6",
        "Q2. [Topic: Mechanics] [Difficulty: Hard] [Type: MULTI] Select all true statements (10 choices):",
        *[f"({chr(97 + i)}) Choice {i + 1}" for i in range(10)],
        "SECTION: Logic",
        "Q3. [Topic: Sets] [Type: TF] Every finite set is countable.",
        "SECTION: Math",
        "Q4. [Topic: Calculus] [Difficulty: Medium] [Type: TITA] Evaluate the limit within 0.1 tolerance.",
        "Q5. [Type: TITA] Express 3/4 as a fraction or decimal.",
        "SECTION: Biology",
        "Q6. [Type: FILL] ____ occurs inside ____.",
        "Q7. [Type: TITA] [Marks: 2] [Negative: 0] Exact integer answer for 6 * 7.",
        "=== ANSWER KEY ===",
        "1. F",
        "2. A, C, J",
        "3. A",
        "4. 3.5 ±0.1",
        "5. 0.75 | 3/4",
        "6. photosynthesis ;; chloroplast | chloroplasts",
        "7. 42",
        "=== SOLUTIONS ===",
        "S1. Answer: F. Six is F.",
        "S2. Answer: A, C, J. Multiple options A, C, J hold.",
        "S3. Answer: A. Finite sets are countable.",
        "S4. Answer: 3.5 ±0.1. Numerical integral.",
        "S5. Answer: 0.75 | 3/4. Equivalent forms.",
        "S6. Answer: photosynthesis ;; chloroplast | chloroplasts. Standard organelle.",
        "S7. Answer: 42. Integer product.",
    ]
    _write_pdf(pdf_path, lines)

    imp = PdfImporter(upload_dir=tmp_path / "u", user_id=1)
    qs = imp.parse(pdf_path)

    assert imp.last_metadata["format"] == "v1.1"
    assert imp.last_metadata["validation_banner"] == "Format V1.1 verified"
    assert imp.last_metadata["v1_errors"] == []
    assert imp.last_metadata["exam_meta"]["submit_unlock_minutes"] == 8
    assert len(qs) == 7

    assert qs[0]["question_type"] == "single_correct"
    assert len(qs[0]["options"]) == 6
    assert qs[0]["marks_correct"] == 5.0
    assert qs[0]["marks_negative"] == 1.25

    assert qs[1]["question_type"] == "multiple_correct"
    assert len(qs[1]["options"]) == 10
    assert qs[1]["correct_option"] == "A,C,J"

    assert qs[2]["question_type"] == "true_false"
    assert qs[2]["options"] == {"A": "True", "B": "False"}
    assert qs[2]["correct_option"] == "A"

    assert qs[3]["question_type"] == "tita"
    assert qs[3]["answer_kind"] == "number"
    assert qs[3]["abs_tol"] == 0.1

    assert qs[4]["accepted_answers"] == [["0.75", "3/4"]]

    assert qs[5]["question_type"] == "fill_blank"
    assert qs[5]["blank_count"] == 2
    assert qs[5]["accepted_answers"] == [["photosynthesis"], ["chloroplast", "chloroplasts"]]

    assert qs[6]["question_type"] == "tita"
    assert qs[6]["marks_correct"] == 2.0
    assert qs[6]["marks_negative"] == 0.0


def test_format_v1_regression_still_reports_v1_verified_and_v1_1_validation_errors(tmp_path):
    # Legacy V1 PDF must still report "Format V1 verified"
    legacy_pdf = tmp_path / "legacy_v1.pdf"
    _write_pdf(legacy_pdf, _build_v1_lines(10))
    imp_old = PdfImporter(upload_dir=tmp_path / "u_old", user_id=1)
    qs_old = imp_old.parse(legacy_pdf)
    assert len(qs_old) == 10
    assert imp_old.last_metadata["format"] == "v1"
    assert imp_old.last_metadata["validation_banner"] == "Format V1 verified"

    # V1.1 error: fill_blank text has 2 blanks, key gives 1 blank
    bad_pdf = tmp_path / "bad_v1_1.pdf"
    _write_pdf(
        bad_pdf,
        [
            "FORMAT: V1.1",
            "EXAM TYPE: 1 HOUR",
            "TOTAL QUESTIONS: 1",
            "Q1. [Type: FILL] First ____ and second ____.",
            "=== ANSWER KEY ===",
            "1. onlyone",
            "=== SOLUTIONS ===",
            "S1. Answer: onlyone. Mismatched blanks.",
        ],
    )
    imp_bad = PdfImporter(upload_dir=tmp_path / "u_bad", user_id=1)
    imp_bad.parse(bad_pdf)
    assert imp_bad.last_metadata["validation_banner"] != "Format V1.1 verified"
    assert any("blanks" in err for err in imp_bad.last_metadata["v1_errors"])


def test_general_pdf_cues_for_blanks_and_tita(tmp_path):
    gen_pdf = tmp_path / "gen_typed.pdf"
    _write_pdf(
        gen_pdf,
        [
            "1. The powerhouse of the cell is ____.",
            "2. Enter value to the nearest integer: 7 * 8.",
            "3. Capital of Japan (type your answer):",
        ],
    )
    imp = PdfImporter(upload_dir=tmp_path / "u_gen", user_id=1)
    qs = imp.parse(gen_pdf)
    assert [q["question_type"] for q in qs] == ["fill_blank", "tita", "tita"]
    assert qs[1]["answer_kind"] == "number"

