"""Unit tests (>= 40 cases) for pure grading functions in services/grading.py."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from services.grading import (
    evaluate_question_response,
    grade_choice_answer,
    grade_number,
    grade_text,
    grade_typed_answer,
    is_integer_only_key,
    normalize_text_answer,
    parse_answer_key_expression,
    parse_numeric_value,
    resolve_question_marks,
    split_typed_blanks,
)


def test_normalize_text_nfc_and_casefold():
    # Decomposed 'cafe\u0301' == composed 'caf\u00e9', German Eszett casefold
    assert normalize_text_answer("Cafe\u0301") == normalize_text_answer("CAFÉ")
    assert normalize_text_answer("Straße") == normalize_text_answer("STRASSE")


def test_normalize_text_zero_width_and_nbsp():
    assert normalize_text_answer("pho\u200bto\u00a0synthesis") == "photo synthesis"


def test_normalize_text_whitespace_and_dashes():
    assert normalize_text_answer("  x-ray\n  diffraction  ") == "x-ray diffraction"
    assert normalize_text_answer("non\u2013linear \u2014 model") == "non-linear - model"


def test_normalize_text_outer_quotes_and_trailing_punct():
    assert normalize_text_answer('"chloroplast."') == "chloroplast"
    assert normalize_text_answer("'mitochondria!'") == "mitochondria"
    assert normalize_text_answer("...") == "..."


def test_parse_numeric_integers_and_decimals():
    val, dec = parse_numeric_value("42")
    assert val == 42 and dec is False
    val2, dec2 = parse_numeric_value("3.50")
    assert float(val2) == pytest.approx(3.5) and dec2 is True


def test_parse_numeric_unicode_minus():
    val, _ = parse_numeric_value("\u221215.25")
    assert float(val) == pytest.approx(-15.25)


def test_parse_numeric_western_and_indian_commas():
    v_west, _ = parse_numeric_value("1,234,567.5")
    assert float(v_west) == pytest.approx(1234567.5)
    v_ind, _ = parse_numeric_value("12,34,567")
    assert int(v_ind) == 1234567


def test_parse_numeric_rejects_malformed_commas():
    v, _ = parse_numeric_value("1,23,45")
    assert v is None


def test_parse_numeric_fractions():
    val, has_dec = parse_numeric_value("3/4")
    assert float(val) == pytest.approx(0.75) and has_dec is True
    v2, _ = parse_numeric_value("-6/8")
    assert float(v2) == pytest.approx(-0.75)


def test_parse_numeric_division_by_zero_rejected():
    v, _ = parse_numeric_value("5/0")
    assert v is None


def test_parse_numeric_percentages():
    val, has_dec = parse_numeric_value("75%")
    assert float(val) == pytest.approx(0.75) and has_dec is True


def test_parse_numeric_scientific_notation():
    val, _ = parse_numeric_value("1.5e-3")
    assert float(val) == pytest.approx(0.0015)
    val2, _ = parse_numeric_value("2e3")
    assert int(val2) == 2000


def test_parse_numeric_rejects_expressions_no_eval():
    for expr in ("2+2", "__import__('os').system('id')", "1e999", "NaN", "inf", "sqrt(4)"):
        val, _ = parse_numeric_value(expr)
        assert val is None


def test_grade_number_integer_only_rule():
    assert is_integer_only_key("42") is True
    assert is_integer_only_key("42.0") is False
    assert grade_number("42", "42") is True
    assert grade_number("42", "42.0") is False
    assert grade_number("42", "42.4") is False


def test_grade_number_decimal_equivalence():
    assert grade_number("3.5", "3.50") is True
    assert grade_number("0.75", "3/4") is True
    assert grade_number("0.75", "75%") is True
    assert grade_number("3.50", "3.5") is True


def test_grade_number_abs_tolerance():
    assert grade_number("3.5", "3.59", abs_tol=0.1) is True
    assert grade_number("3.5", "3.61", abs_tol=0.1) is False
    assert grade_number("3.5", "3.4", abs_tol=0.1) is True


def test_grade_number_rel_tolerance():
    assert grade_number("1000", "1004.9", rel_tol=0.005) is True
    assert grade_number("1000", "1006", rel_tol=0.005) is False


def test_grade_number_integer_key_with_tolerance_allows_decimal():
    assert grade_number("42", "42.1", abs_tol=0.2) is True


def test_grade_text_exact_and_normalized():
    assert grade_text("Photosynthesis", "  photosynthesis. ") is True
    assert grade_text("X-ray", "x\u2013ray") is True
    assert grade_text("DNA", "RNA") is False


def test_split_typed_blanks():
    assert split_typed_blanks("a ;; b", 2) == ["a", "b"]
    assert split_typed_blanks("onlyone", 3) == ["onlyone", "", ""]
    assert split_typed_blanks(None, 2) == ["", ""]


def test_parse_answer_key_expression_single_number():
    p = parse_answer_key_expression("42", question_type="tita")
    assert p["correct_option"] == "42"
    assert p["accepted_answers"] == [["42"]]
    assert p["answer_kind"] == "number"
    assert p["blank_count"] == 1
    assert p["abs_tol"] == 0.0


def test_parse_answer_key_expression_tolerance():
    p1 = parse_answer_key_expression("3.5 ±0.1", question_type="tita")
    p2 = parse_answer_key_expression("3.5 +/-0.1", question_type="tita")
    assert p1["accepted_answers"] == [["3.5"]]
    assert p1["abs_tol"] == pytest.approx(0.1)
    assert p1["answer_kind"] == "number"
    assert p1["correct_option"] == p2["correct_option"]


def test_parse_answer_key_expression_alternatives():
    p = parse_answer_key_expression("0.75 | 3/4", question_type="tita")
    assert p["accepted_answers"] == [["0.75", "3/4"]]
    assert p["answer_kind"] == "number"
    assert p["blank_count"] == 1


def test_parse_answer_key_expression_multiblank_with_alternatives():
    p = parse_answer_key_expression("photosynthesis ;; chloroplast | chloroplasts", question_type="fill_blank")
    assert p["accepted_answers"] == [["photosynthesis"], ["chloroplast", "chloroplasts"]]
    assert p["blank_count"] == 2
    assert p["answer_kind"] == "text"


def test_grade_typed_answer_single_alternatives():
    res1 = grade_typed_answer([["0.75", "3/4"]], "75%", answer_kind="number")
    assert res1.is_correct is True
    assert res1.fraction_awarded == 1.0


def test_grade_typed_answer_multi_blank_order_strict():
    acc = [["photosynthesis"], ["chloroplast", "chloroplasts"]]
    ok = grade_typed_answer(acc, "Photosynthesis ;; Chloroplasts", answer_kind="text", blank_count=2)
    assert ok.is_correct is True and ok.matched_blanks == 2
    swapped = grade_typed_answer(acc, "chloroplasts ;; photosynthesis", answer_kind="text", blank_count=2)
    assert swapped.is_correct is False and swapped.matched_blanks == 0


def test_grade_typed_answer_partial_blanks_flag():
    acc = [["photosynthesis"], ["chloroplast", "chloroplasts"]]
    off = grade_typed_answer(acc, "photosynthesis ;; wrong", answer_kind="text", blank_count=2, partial_blanks=False)
    assert off.is_correct is False and off.fraction_awarded == 0.0
    on = grade_typed_answer(acc, "photosynthesis ;; wrong", answer_kind="text", blank_count=2, partial_blanks=True)
    assert on.is_correct is False and on.matched_blanks == 1 and on.fraction_awarded == pytest.approx(0.5)


def test_grade_typed_answer_blank_response_returns_none():
    res = grade_typed_answer([["42"]], "  ;;  ", answer_kind="number", blank_count=2)
    assert res.is_correct is None


def test_grade_choice_answer_single_and_multi():
    assert grade_choice_answer("single_correct", "B", "b").is_correct is True
    assert grade_choice_answer("multiple_correct", "A,C", "C, A").is_correct is True
    assert grade_choice_answer("multiple_correct", "A,C", "A").is_correct is False
    assert grade_choice_answer("single_correct", "A", None).is_correct is None


def test_evaluate_question_response_override_precedence():
    q = SimpleNamespace(
        question_type="tita",
        answer_kind="text",
        correct_option="mitochondria",
        accepted_answers=[["mitochondria"]],
        abs_tol=0.0,
        rel_tol=0.0,
        blank_count=1,
    )
    res_true = evaluate_question_response(q, "powerhouse", override_correct=True)
    assert res_true.is_correct is True and res_true.fraction_awarded == 1.0
    res_false = evaluate_question_response(q, "mitochondria", override_correct=False)
    assert res_false.is_correct is False and res_false.fraction_awarded == 0.0


def test_resolve_question_marks_precedence():
    exam = SimpleNamespace(
        marks_correct=4.0,
        marks_negative=1.0,
        marks_by_type={"tita": {"correct": 3.0, "negative": 0.5}},
    )
    q_mcq = SimpleNamespace(question_type="single_correct", marks_correct=None, marks_negative=None)
    q_tita = SimpleNamespace(question_type="tita", marks_correct=None, marks_negative=None)
    q_fill = SimpleNamespace(question_type="fill_blank", marks_correct=None, marks_negative=None)
    q_custom = SimpleNamespace(question_type="tita", marks_correct=5.0, marks_negative=0.0)

    assert resolve_question_marks(q_mcq, exam) == (4.0, 1.0)
    assert resolve_question_marks(q_tita, exam) == (3.0, 0.5)
    # fill_blank defaults to negative 0 when no type/question override is given
    assert resolve_question_marks(q_fill, exam) == (4.0, 0.0)
    # question override beats exam.marks_by_type
    assert resolve_question_marks(q_custom, exam) == (5.0, 0.0)


@pytest.mark.parametrize(
    ("expected", "actual", "kind", "expected_ok"),
    [
        ("1,000", "1000", "number", True),
        ("10,00,000", "1000000", "number", True),
        ("3/4", "0.75", "number", True),
        ("25%", "0.25", "number", True),
        ("1e-2", "0.01", "number", True),
        ("1e2", "100", "number", True),
        ("-0.5", "\u2212.5", "number", True),
        ("alpha-beta", "ALPHA\u2014BETA", "text", True),
        ("CO2", "co2.", "text", True),
        ("exact", "exact word", "text", False),
        ("1,23,45,678", "12345678", "number", True),
        ("0", "0", "number", True),
        ("0", "0.0", "number", False),
        ("12%", "0.12", "number", True),
        ("0.5", "1/2", "number", True),
        ("-3/4", "-0.75", "number", True),
        ("\u201cMitochondria\u201d", "mitochondria", "text", True),
        ("C6H12O6", "c6h12o6!", "text", True),
        ("20%", "0.21", "number", False),
        ("42", "forty two", "number", False),
    ],
)
def test_parametrized_grading_cases(expected, actual, kind, expected_ok):
    q = SimpleNamespace(
        question_type="tita",
        answer_kind=kind,
        correct_option=expected,
        accepted_answers=[[expected]],
        abs_tol=0.0,
        rel_tol=0.0,
        blank_count=1,
    )
    res = evaluate_question_response(q, actual)
    assert res.is_correct is expected_ok


def test_parse_answer_key_tolerance_and_unicode_minus():
    p = parse_answer_key_expression("-2.5 +/- 0.05", question_type="tita")
    assert p["accepted_answers"] == [["-2.5"]]
    assert p["abs_tol"] == pytest.approx(0.05)
    assert grade_number("-2.5", "\u22122.46", abs_tol=p["abs_tol"]) is True
    assert grade_number("-2.5", "\u22122.40", abs_tol=p["abs_tol"]) is False


def test_three_blank_partial_and_full_scoring():
    acc = [["red"], ["green"], ["blue"]]
    res_full = grade_typed_answer(acc, "RED ;; green ;; BLUE", answer_kind="text", blank_count=3)
    assert res_full.is_correct is True and res_full.matched_blanks == 3
    res_two = grade_typed_answer(acc, "red ;; green ;; yellow", answer_kind="text", blank_count=3, partial_blanks=True)
    assert res_two.is_correct is False and res_two.fraction_awarded == pytest.approx(2 / 3)
