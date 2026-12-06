"""Pure grading, normalization, and answer-key expression parser for ExamForge."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from services.grading_stem import (
    extract_stem_key_flags,
    grade_matrix,
    grade_set,
    grade_tuple,
    stem_numbers_match,
)

CHOICE_QUESTION_TYPES = frozenset(
    {
        "single_correct",
        "multiple_correct",
        "assertion_reason",
        "match_following",
        "passage",
        "true_false",
    }
)
TYPED_QUESTION_TYPES = frozenset({"tita", "fill_blank", "numerical"})
OPEN_QUESTION_TYPES = frozenset({"short_answer", "long_answer"})
VALID_ANSWER_KINDS = frozenset({"text", "number", "tuple", "set", "matrix"})

_WESTERN_GROUP_RE = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?%?$")
_INDIAN_GROUP_RE = re.compile(r"^[+-]?\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?(?:[eE][+-]?\d+)?%?$")
_FRACTION_RE = re.compile(r"^\s*([+-]?[\d,]+)\s*/\s*([+-]?[\d,]+)\s*$")
_TOL_SUFFIX_RE = re.compile(r"\s*(?:±|\+/-)\s*([+-]?\d+(?:\.\d+)?|\.\d+)\s*$")

_DASH_TRANSLATION = str.maketrans(
    {
        "\u2212": "-",  # Unicode minus sign
        "\u2013": "-",  # en dash
        "\u2014": "-",  # em dash
        "\u2010": "-",  # hyphen
        "\u2011": "-",  # non-breaking hyphen
        "\u2012": "-",  # figure dash
        "\u2018": "'",  # left single quote
        "\u2019": "'",  # right single quote
        "\u201a": "'",
        "\u201c": '"',  # left double quote
        "\u201d": '"',  # right double quote
        "\u201e": '"',
        "\u00a0": " ",  # nbsp
    }
)
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")


@dataclass(frozen=True)
class GradeResult:
    """Outcome of grading one response."""

    is_correct: bool | None
    fraction_awarded: float
    matched_blanks: int
    total_blanks: int


def _normalize_common(raw: str) -> str:
    txt = unicodedata.normalize("NFC", raw or "")
    txt = _ZERO_WIDTH_RE.sub("", txt)
    txt = txt.translate(_DASH_TRANSLATION)
    return txt.strip()


def normalize_text_answer(raw: str | None) -> str:
    """Normalize text answer: Unicode NFC, dashes, quotes, casefold, whitespace, trivial edge punctuation."""
    if raw is None:
        return ""
    s = _normalize_common(str(raw))
    s = re.sub(r"\s+", " ", s).strip()
    # Strip balanced outer quotes
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    # Strip trailing sentence punctuation if not empty afterwards
    stripped = s.rstrip(".,;:!?").strip()
    if stripped:
        s = stripped
    return s.casefold()


def _strip_valid_commas(token: str) -> str | None:
    """Remove commas only when matching valid Western or Indian thousands grouping."""
    t = re.sub(r"\s+", "", token)
    if "," not in t:
        return t
    if _WESTERN_GROUP_RE.match(t) or _INDIAN_GROUP_RE.match(t):
        return t.replace(",", "")
    return None


def _token_has_decimal_or_frac(raw: str) -> bool:
    s = _normalize_common(raw)
    if "." in s or "/" in s or "%" in s:
        return True
    m = re.search(r"[eE]([+-]?\d+)", s)
    if m and int(m.group(1)) < 0:
        return True
    return False


def parse_numeric_value(raw: str | None) -> tuple[Fraction | None, bool]:
    """Parse numeric literal (int, decimal, Western/Indian commas, fraction a/b, %, scientific) without eval.

    Returns (exact Fraction value or None if unparseable, has_decimal_notation bool).
    """
    if raw is None:
        return None, False
    s = _normalize_common(str(raw))
    if not s:
        return None, False

    has_decimal_notation = _token_has_decimal_or_frac(s)

    # Fraction a/b (optionally with valid comma grouping in numerator/denominator)
    fm = _FRACTION_RE.match(s)
    if fm:
        num_str = _strip_valid_commas(fm.group(1))
        den_str = _strip_valid_commas(fm.group(2))
        if not num_str or not den_str:
            return None, True
        try:
            den = int(den_str)
            if den == 0:
                return None, True
            num = int(num_str)
            return Fraction(num, den), True
        except ValueError:
            return None, True

    compact = _strip_valid_commas(s)
    if compact is None or not compact:
        return None, has_decimal_notation

    is_percent = compact.endswith("%")
    if is_percent:
        compact = compact[:-1]
        has_decimal_notation = True
        if not compact:
            return None, True

    # Guard absurd exponents to prevent resource exhaustion in Fraction/Decimal
    exp_m = re.search(r"[eE]([+-]?\d+)$", compact)
    if exp_m:
        try:
            exp_val = int(exp_m.group(1))
        except ValueError:
            return None, has_decimal_notation
        if abs(exp_val) > 100:
            return None, has_decimal_notation

    try:
        dec = Decimal(compact)
    except InvalidOperation:
        return None, has_decimal_notation
    if not dec.is_finite():
        return None, has_decimal_notation

    frac = Fraction(dec)
    if is_percent:
        frac = frac / 100
    return frac, has_decimal_notation


def is_integer_only_key(raw: str | None) -> bool:
    """Return True when an answer key token has no decimal point, fraction, percentage, or negative exponent."""
    val, has_dec = parse_numeric_value(raw)
    return val is not None and not has_dec


def grade_number(
    expected_raw: str | None,
    actual_raw: str | None,
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
    integer_only: bool | None = None,
    sig_figs: int | None = None,
) -> bool:
    """Grade one numeric answer using exact Fraction/Decimal arithmetic, sig figs, scientific notation, and units."""
    eff_abs = max(0.0, float(abs_tol or 0.0))
    eff_rel = max(0.0, float(rel_tol or 0.0))
    if sig_figs is not None:
        return stem_numbers_match(
            actual_raw, expected_raw, abs_tol=eff_abs, rel_tol=eff_rel, sig_figs=sig_figs
        )

    exp_val, exp_has_dec = parse_numeric_value(expected_raw)
    act_val, act_has_dec = parse_numeric_value(actual_raw)
    if exp_val is None or act_val is None:
        # Handle scientific notation (1.5 x 10^-4), %, trailing units (ms, KB, Hz, etc.)
        if integer_only is True:
            # Even with units, integer-only rejects decimals if plain float has fractional part
            pass
        matched = stem_numbers_match(actual_raw, expected_raw, abs_tol=eff_abs, rel_tol=eff_rel)
        if matched and integer_only is None and eff_abs == 0.0 and eff_rel == 0.0:
            # Respect explicit integer-only key if expected is a pure integer without % or sci notation
            if exp_val is not None and not exp_has_dec and "." in str(actual_raw or ""):
                return False
        return matched

    int_only = (not exp_has_dec and eff_abs == 0.0 and eff_rel == 0.0) if integer_only is None else bool(integer_only)

    if int_only and act_has_dec:
        return False

    if eff_abs == 0.0 and eff_rel == 0.0:
        return act_val == exp_val

    diff = abs(act_val - exp_val)
    allowed_abs = Fraction(Decimal(str(eff_abs))) if eff_abs > 0 else Fraction(0)
    allowed_rel = (Fraction(Decimal(str(eff_rel))) * abs(exp_val)) if eff_rel > 0 else Fraction(0)
    allowed = max(allowed_abs, allowed_rel)
    return diff <= allowed


def grade_text(expected_raw: str | None, actual_raw: str | None) -> bool:
    """Grade one text answer after Unicode/case/whitespace/punctuation normalization."""
    exp_norm = normalize_text_answer(expected_raw)
    act_norm = normalize_text_answer(actual_raw)
    return bool(exp_norm) and exp_norm == act_norm


def split_typed_blanks(raw: str | None, blank_count: int = 1) -> list[str]:
    """Split a typed response or single-blank key into N ordered blank strings."""
    n = max(1, int(blank_count or 1))
    if not raw:
        return [""] * n
    parts = [p.strip() for p in str(raw).split(";;")]
    if n == 1:
        return [str(raw).strip()]
    if len(parts) < n:
        parts.extend([""] * (n - len(parts)))
    return parts[:n]


def parse_answer_key_expression(
    raw: str | None,
    question_type: str = "tita",
    hint_answer_kind: str | None = None,
) -> dict[str, Any]:
    """Parse answer key expressions into accepted_answers, abs_tol, blank_count, and answer_kind.

    Supports:
    - "42"
    - "3.5 ±0.1" / "3.5 +/- 0.1"
    - "0.75 | 3/4"
    - "photosynthesis ;; chloroplast | chloroplasts"
    """
    text = _normalize_common(raw or "")
    if not text:
        return {
            "correct_option": None,
            "accepted_answers": [],
            "abs_tol": 0.0,
            "blank_count": 1,
            "sig_figs": None,
            "answer_kind": hint_answer_kind or ("number" if question_type == "tita" else "text"),
        }

    flags = extract_stem_key_flags(text)
    text = flags["cleaned"]
    sig_figs = flags["sig_figs"]
    unordered = flags["unordered"]

    # Extract optional trailing tolerance (±0.1 or +/-0.1) on single-blank or whole expression
    abs_tol = 0.0
    tol_m = _TOL_SUFFIX_RE.search(text)
    if tol_m and ";;" not in text[tol_m.start():]:
        try:
            abs_tol = max(0.0, float(tol_m.group(1)))
        except ValueError:
            abs_tol = 0.0
        text = text[: tol_m.start()].strip()

    raw_blanks = [b.strip() for b in text.split(";;")]
    blanks: list[list[str]] = []
    for b_str in raw_blanks:
        # Also handle tolerance written on an individual blank like "3.5 ±0.1"
        b_tol_m = _TOL_SUFFIX_RE.search(b_str)
        if b_tol_m:
            try:
                cand_tol = max(0.0, float(b_tol_m.group(1)))
                if cand_tol > abs_tol:
                    abs_tol = cand_tol
            except ValueError:
                pass
            b_str = b_str[: b_tol_m.start()].strip()
        alts = [_normalize_common(a) for a in b_str.split("|") if _normalize_common(a)]
        if alts:
            blanks.append(alts)

    if not blanks:
        return {
            "correct_option": None,
            "accepted_answers": [],
            "abs_tol": 0.0,
            "blank_count": 1,
            "sig_figs": sig_figs,
            "answer_kind": hint_answer_kind or "text",
        }

    # Infer answer_kind cleanly
    all_numeric = all(parse_numeric_value(alts[0])[0] is not None for alts in blanks)
    if hint_answer_kind in VALID_ANSWER_KINDS:
        inferred_kind = hint_answer_kind
    elif unordered:
        inferred_kind = "set"
    elif all_numeric:
        inferred_kind = "number"
    else:
        inferred_kind = "text"

    canonical = " ;; ".join(" | ".join(alts) for alts in blanks)
    if abs_tol > 0:
        canonical = f"{canonical} ±{abs_tol:g}"
    if unordered and inferred_kind == "set":
        canonical = f"{canonical} ;unordered"
    if sig_figs is not None:
        canonical = f"{canonical} [SigFigs: {sig_figs}]"

    return {
        "correct_option": canonical,
        "accepted_answers": blanks,
        "abs_tol": abs_tol,
        "blank_count": len(blanks),
        "sig_figs": sig_figs,
        "answer_kind": inferred_kind,
    }


def grade_typed_answer(
    accepted_answers: list[list[str]],
    chosen_raw: str | None,
    answer_kind: str = "text",
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
    blank_count: int = 1,
    partial_blanks: bool = False,
    sig_figs: int | None = None,
) -> GradeResult:
    """Grade single or multi-blank typed answer against accepted alternatives per blank."""
    total_blanks = max(len(accepted_answers), int(blank_count or 1), 1)
    if not accepted_answers:
        return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=total_blanks)

    chosen_blanks = split_typed_blanks(chosen_raw, total_blanks)
    if not any(b.strip() for b in chosen_blanks):
        return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=total_blanks)

    matched = 0
    for idx in range(total_blanks):
        alts = accepted_answers[idx] if idx < len(accepted_answers) else []
        actual = chosen_blanks[idx] if idx < len(chosen_blanks) else ""
        if not alts or not actual:
            continue
        is_match = False
        if answer_kind == "set":
            is_match = grade_set(actual, alts, abs_tol=abs_tol, rel_tol=rel_tol)
        elif answer_kind == "tuple":
            is_match = grade_tuple(actual, alts, abs_tol=abs_tol, rel_tol=rel_tol)
        elif answer_kind == "matrix":
            is_match = grade_matrix(actual, alts, abs_tol=abs_tol, rel_tol=rel_tol)
        else:
            for alt in alts:
                if answer_kind == "number":
                    if grade_number(alt, actual, abs_tol=abs_tol, rel_tol=rel_tol, sig_figs=sig_figs):
                        is_match = True
                        break
                else:
                    if grade_text(alt, actual):
                        is_match = True
                        break
        if is_match:
            matched += 1

    if matched == total_blanks:
        return GradeResult(is_correct=True, fraction_awarded=1.0, matched_blanks=matched, total_blanks=total_blanks)
    if partial_blanks and total_blanks > 1 and matched > 0:
        return GradeResult(
            is_correct=False,
            fraction_awarded=matched / total_blanks,
            matched_blanks=matched,
            total_blanks=total_blanks,
        )
    return GradeResult(is_correct=False, fraction_awarded=0.0, matched_blanks=matched, total_blanks=total_blanks)


def grade_choice_answer(question_type: str, expected_raw: str | None, chosen_raw: str | None) -> GradeResult:
    """Grade single-choice or multiple-correct letter answers."""
    if not expected_raw or not chosen_raw or not chosen_raw.strip():
        return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=1)
    expected = expected_raw.strip()
    actual = chosen_raw.strip()
    if question_type == "multiple_correct":
        exp_set = {x.strip().upper() for x in expected.split(",") if x.strip()}
        act_set = {x.strip().upper() for x in actual.split(",") if x.strip()}
        if not act_set:
            return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=1)
        ok = exp_set == act_set
        return GradeResult(is_correct=ok, fraction_awarded=1.0 if ok else 0.0, matched_blanks=1 if ok else 0, total_blanks=1)
    ok = actual.upper() == expected.upper()
    return GradeResult(is_correct=ok, fraction_awarded=1.0 if ok else 0.0, matched_blanks=1 if ok else 0, total_blanks=1)


def get_question_accepted_answers(question: Any) -> list[list[str]]:
    """Extract normalized accepted_answers matrix for a Question model or dict."""
    acc = getattr(question, "accepted_answers", None)
    if isinstance(acc, list) and acc:
        cleaned = [[str(a).strip() for a in grp if str(a).strip()] for grp in acc if isinstance(grp, list)]
        cleaned = [g for g in cleaned if g]
        if cleaned:
            return cleaned
    corr = getattr(question, "correct_option", None)
    if corr:
        parsed = parse_answer_key_expression(
            corr,
            question_type=getattr(question, "question_type", "tita") or "tita",
            hint_answer_kind=getattr(question, "answer_kind", None),
        )
        return parsed["accepted_answers"]
    return []


def evaluate_question_response(
    question: Any,
    chosen_raw: str | None,
    override_correct: bool | None = None,
    partial_blanks: bool = False,
) -> GradeResult:
    """Evaluate a Question + Response cleanly respecting manual override and question type."""
    qtype = getattr(question, "question_type", "single_correct") or "single_correct"
    total_blanks = max(1, int(getattr(question, "blank_count", 1) or 1)) if qtype in TYPED_QUESTION_TYPES else 1
    if override_correct is not None:
        ok = bool(override_correct)
        return GradeResult(
            is_correct=ok,
            fraction_awarded=1.0 if ok else 0.0,
            matched_blanks=total_blanks if ok else 0,
            total_blanks=total_blanks,
        )

    if qtype in OPEN_QUESTION_TYPES:
        return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=1)

    if qtype in TYPED_QUESTION_TYPES:
        acc = get_question_accepted_answers(question)
        if not acc:
            return GradeResult(is_correct=None, fraction_awarded=0.0, matched_blanks=0, total_blanks=total_blanks)
        abs_tol = float(getattr(question, "abs_tol", 0.0) or 0.0)
        rel_tol = float(getattr(question, "rel_tol", 0.0) or 0.0)
        if qtype == "numerical" and abs_tol == 0.0 and rel_tol == 0.0:
            # Backward safety if any unmigrated 'numerical' dict is passed directly
            abs_tol = 1e-3
        akind = getattr(question, "answer_kind", None) or ("number" if qtype == "numerical" else "text")
        sig_figs: int | None = None
        if getattr(question, "correct_option", None):
            parsed = parse_answer_key_expression(getattr(question, "correct_option", None), qtype, akind)
            if abs_tol == 0.0 and parsed["abs_tol"] > 0.0:
                abs_tol = parsed["abs_tol"]
            sig_figs = parsed.get("sig_figs")
        return grade_typed_answer(
            acc,
            chosen_raw,
            answer_kind=akind,
            abs_tol=abs_tol,
            rel_tol=rel_tol,
            blank_count=max(total_blanks, len(acc)),
            partial_blanks=partial_blanks,
            sig_figs=sig_figs,
        )

    return grade_choice_answer(qtype, getattr(question, "correct_option", None), chosen_raw)


def resolve_question_marks(question: Any, exam: Any) -> tuple[float, float]:
    """Precedence: question override > exam.marks_by_type_json > exam default (tita/fill_blank default negative 0)."""
    qtype = getattr(question, "question_type", "single_correct") or "single_correct"
    by_type = getattr(exam, "marks_by_type", None) or {}
    if not isinstance(by_type, dict):
        by_type = {}
    type_cfg = by_type.get(qtype) or {}
    if not isinstance(type_cfg, dict):
        type_cfg = {}

    q_pos = getattr(question, "marks_correct", None)
    if q_pos is not None:
        pos = float(q_pos)
    elif type_cfg.get("correct") is not None:
        pos = float(type_cfg["correct"])
    else:
        pos = float(getattr(exam, "marks_correct", 4.0) or 0.0)

    q_neg = getattr(question, "marks_negative", None)
    if q_neg is not None:
        neg = float(q_neg)
    elif type_cfg.get("negative") is not None:
        neg = float(type_cfg["negative"])
    elif qtype in TYPED_QUESTION_TYPES:
        neg = 0.0
    else:
        neg = float(getattr(exam, "marks_negative", 0.0) or 0.0)

    if math.isnan(pos) or math.isinf(pos):
        pos = 4.0
    if math.isnan(neg) or math.isinf(neg):
        neg = 0.0
    return pos, neg

