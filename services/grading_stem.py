"""STEM grading helpers for ExamForge (no eval; pure deterministic parsing)."""

from __future__ import annotations

import math
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from fractions import Fraction
from typing import Any

_IGNORED_UNITS_RE = re.compile(
    r"\s*(?:%|msec|ms|secs|sec|s|tb|gb|mb|kb|bytes|byte|bits|bit|"
    r"ghz|mhz|khz|hz|gflops|mflops|tflops|flops|flop|"
    r"params|parameters|epochs|epoch|batches|batch|layers|layer|"
    r"neurons|neuron|units|unit|dims|dim|px)\s*$",
    re.IGNORECASE,
)
_SCI_NOTATION_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))?\s*(?:[x×*·]\s*)?10\s*(?:\^|\*\*)\s*\{?\s*([+-]?\d+)\s*\}?\s*$",
    re.IGNORECASE,
)
_SIGFIGS_TAG_RE = re.compile(r"\[\s*sig\s*[-_ ]?\s*figs?\s*[:=]\s*(\d+)\s*\]", re.IGNORECASE)
_UNORDERED_TAG_RE = re.compile(r"(?:^|\s)[;:]\s*unordered\b", re.IGNORECASE)
_FRACTION_RE = re.compile(r"^\s*([+-]?\d+(?:,\d+)*)\s*/\s*([+-]?\d+(?:,\d+)*)\s*$")
_PLAIN_DEC_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def extract_stem_key_flags(raw_key: str) -> dict[str, Any]:
    """Extract [SigFigs: N], ;unordered/:unordered tags and cleaned key expression."""
    text = str(raw_key or "").strip()
    sig_figs: int | None = None
    m_sf = _SIGFIGS_TAG_RE.search(text)
    if m_sf:
        val = int(m_sf.group(1))
        if 1 <= val <= 15:
            sig_figs = val
        text = (_SIGFIGS_TAG_RE.sub(" ", text)).strip()

    unordered = False
    if _UNORDERED_TAG_RE.search(text):
        unordered = True
        text = (_UNORDERED_TAG_RE.sub(" ", text)).strip()

    return {
        "cleaned": re.sub(r"\s{2,}", " ", text).strip(),
        "sig_figs": sig_figs,
        "unordered": unordered,
    }


def round_to_sig_figs(val: float, sig_figs: int) -> Decimal | None:
    """Round finite float to N significant figures using Decimal ROUND_HALF_UP."""
    if not math.isfinite(val) or sig_figs < 1:
        return None
    if val == 0.0:
        return Decimal("0")
    try:
        d = Decimal(str(val))
        exp = d.adjusted()
        shift = sig_figs - 1 - exp
        quant = Decimal(1).scaleb(-shift)
        return d.quantize(quant, rounding=ROUND_HALF_UP).normalize()
    except (InvalidOperation, ValueError):
        return None


def parse_stem_numeric(raw: str | None) -> tuple[float, bool] | None:
    """Parse number supporting scientific notation (1.5e-4, 1.5 x 10^-4), %, fractions, trailing units.

    Returns (numeric_value, had_percent) or None.
    """
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if not s:
        return None

    # Handle trailing unit or %
    had_percent = False
    if s.endswith("%"):
        had_percent = True
        s = s[:-1].strip()
    else:
        stripped_unit = _IGNORED_UNITS_RE.sub("", s).strip()
        if stripped_unit != s:
            if s.lower().rstrip().endswith("%"):
                had_percent = True
            s = stripped_unit

    if not s:
        return None

    # Clean commas used as thousands separators when unambiguous
    no_commas = s.replace(",", "") if re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$", s) else s

    m_sci = _SCI_NOTATION_RE.match(no_commas)
    if m_sci:
        mant_raw = m_sci.group(1)
        exp_raw = m_sci.group(2)
        try:
            mant = float(mant_raw) if mant_raw not in (None, "", "+", "-") else (-1.0 if mant_raw == "-" else 1.0)
            exp = int(exp_raw)
            val = mant * (10.0**exp)
            if math.isfinite(val):
                return val, had_percent
        except (ValueError, OverflowError):
            return None

    m_frac = _FRACTION_RE.match(no_commas)
    if m_frac:
        try:
            num = int(m_frac.group(1).replace(",", ""))
            den = int(m_frac.group(2).replace(",", ""))
            if den == 0:
                return None
            return float(Fraction(num, den)), had_percent
        except (ValueError, ZeroDivisionError):
            return None

    if _PLAIN_DEC_RE.match(no_commas):
        try:
            val = float(no_commas)
            if math.isfinite(val):
                return val, had_percent
        except ValueError:
            return None

    return None


def stem_numbers_match(
    cand_raw: str | None,
    exp_raw: str | None,
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
    sig_figs: int | None = None,
) -> bool:
    """Compare numeric STEM candidate & expected strings with sci notation, %, units, and sig-fig support."""
    c_parsed = parse_stem_numeric(cand_raw)
    e_parsed = parse_stem_numeric(exp_raw)
    if c_parsed is None or e_parsed is None:
        return False

    c_val, c_pct = c_parsed
    e_val, e_pct = e_parsed

    def _close(a: float, b: float) -> bool:
        if sig_figs is not None:
            ra = round_to_sig_figs(a, sig_figs)
            rb = round_to_sig_figs(b, sig_figs)
            if ra is not None and rb is not None and ra == rb:
                return True
        if abs_tol > 0 or rel_tol > 0:
            if abs(a - b) <= abs_tol:
                return True
            if rel_tol > 0 and abs(a - b) <= rel_tol * max(abs(a), abs(b), 1e-12):
                return True
            return False
        if abs(b) < 1e-12:
            return abs(a - b) <= 1e-9
        return abs(a - b) <= max(1e-9, 1e-6 * max(abs(a), abs(b)))

    if _close(c_val, e_val):
        return True
    if c_pct and not e_pct and _close(c_val / 100.0, e_val):
        return True
    if e_pct and not c_pct and _close(c_val * 100.0, e_val):
        return True
    return False


def _norm_sym(token: str) -> str:
    s = unicodedata.normalize("NFKC", str(token or "")).strip()
    s = re.sub(r"\s+", " ", s)
    return s.lower()


def _items_equal(a: str, b: str, abs_tol: float = 0.0, rel_tol: float = 0.0) -> bool:
    na = parse_stem_numeric(a)
    nb = parse_stem_numeric(b)
    if na is not None and nb is not None:
        return stem_numbers_match(a, b, abs_tol=abs_tol, rel_tol=rel_tol)
    return _norm_sym(a) == _norm_sym(b)


def parse_tuple_items(raw: str | None) -> list[str] | None:
    """Parse tuple/tensor shape like '(32, 64, 56, 56)', '32x64x56x56', '32 64 56 56'."""
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if not s:
        return None
    if (s.startswith("(") and s.endswith(")")) or (s.startswith("[") and s.endswith("]")):
        s = s[1:-1].strip()
    if not s:
        return None

    if "," in s:
        parts = [p.strip() for p in s.split(",")]
    elif re.search(r"[x×]", s, re.IGNORECASE) and not re.search(r"\b(?:max|idx|x\d)\b", s, re.IGNORECASE):
        parts = [p.strip() for p in re.split(r"\s*[x×]\s*", s, flags=re.IGNORECASE)]
    else:
        parts = [p.strip() for p in s.split()]
    cleaned = [p for p in parts if p]
    return cleaned if cleaned else None


def grade_tuple(
    cand_raw: str | None,
    accepted_variants: list[str],
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> bool:
    cand_items = parse_tuple_items(cand_raw)
    if not cand_items:
        return False
    for alt in accepted_variants:
        exp_items = parse_tuple_items(alt)
        if not exp_items or len(cand_items) != len(exp_items):
            continue
        if all(_items_equal(c, e, abs_tol=abs_tol, rel_tol=rel_tol) for c, e in zip(cand_items, exp_items)):
            return True
    return False


def parse_set_items(raw: str | None) -> list[str] | None:
    """Parse unordered set elements separated by commas, pipes, or semicolons."""
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if not s:
        return None
    if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
        s = s[1:-1].strip()
    if not s:
        return None
    parts = [p.strip() for p in re.split(r"\s*[|,;]\s*", s) if p.strip()]
    return parts if parts else None


def grade_set(
    cand_raw: str | None,
    accepted_variants: list[str],
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> bool:
    cand_items = parse_set_items(cand_raw)
    if not cand_items:
        return False
    # Deduplicate candidate tokens canonically
    cand_canon: list[str] = []
    for item in cand_items:
        if not any(_items_equal(item, prev, abs_tol=abs_tol, rel_tol=rel_tol) for prev in cand_canon):
            cand_canon.append(item)

    # Support either multiple single-element alternatives OR full set expressions in accepted_variants
    if len(accepted_variants) > 1 and all(
        "," not in v and ";" not in v and "|" not in v for v in accepted_variants
    ):
        exp_sets = [accepted_variants]
    else:
        exp_sets = [parse_set_items(v) or [] for v in accepted_variants]

    for exp_items in exp_sets:
        exp_canon: list[str] = []
        for item in exp_items:
            if not any(_items_equal(item, prev, abs_tol=abs_tol, rel_tol=rel_tol) for prev in exp_canon):
                exp_canon.append(item)
        if len(cand_canon) != len(exp_canon):
            continue
        if all(
            any(_items_equal(c, e, abs_tol=abs_tol, rel_tol=rel_tol) for e in exp_canon)
            for c in cand_canon
        ):
            return True
    return False


def parse_matrix_rows(raw: str | None) -> list[list[str]] | None:
    """Parse matrix from '[[1, 2], [3, 4]]', '1 2; 3 4', or multi-line format without eval()."""
    if raw is None:
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if not s:
        return None

    rows_raw: list[str] = []
    if s.startswith("[[") and s.endswith("]]"):
        inner = s[1:-1].strip()
        # Extract each [...] row safely
        row_matches = re.findall(r"\[([^\[\]]+)\]", inner)
        if not row_matches:
            return None
        rows_raw = row_matches
    elif ";" in s:
        rows_raw = [r.strip() for r in s.split(";") if r.strip()]
    elif "\n" in s:
        rows_raw = [r.strip() for r in s.splitlines() if r.strip()]
    else:
        return None

    matrix: list[list[str]] = []
    expected_cols: int | None = None
    for row_str in rows_raw:
        if "," in row_str:
            cols = [c.strip() for c in row_str.split(",") if c.strip()]
        else:
            cols = [c.strip() for c in row_str.split() if c.strip()]
        if not cols:
            return None
        if expected_cols is None:
            expected_cols = len(cols)
        elif len(cols) != expected_cols:
            return None
        matrix.append(cols)
    return matrix if matrix else None


def grade_matrix(
    cand_raw: str | None,
    accepted_variants: list[str],
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> bool:
    cand_m = parse_matrix_rows(cand_raw)
    if not cand_m:
        return False
    for alt in accepted_variants:
        exp_m = parse_matrix_rows(alt)
        if not exp_m:
            continue
        if len(cand_m) != len(exp_m) or len(cand_m[0]) != len(exp_m[0]):
            continue
        if all(
            _items_equal(cand_m[r][c], exp_m[r][c], abs_tol=abs_tol, rel_tol=rel_tol)
            for r in range(len(exp_m))
            for c in range(len(exp_m[0]))
        ):
            return True
    return False


def compute_rubric_keyword_hints(answer_text: str | None, rubric: list[dict] | None) -> list[dict]:
    """Check rubric keyword presence cleanly (hint only, not automated grading)."""
    text_low = unicodedata.normalize("NFKC", str(answer_text or "")).lower()
    hints: list[dict] = []
    for idx, point in enumerate(rubric or []):
        kws = [str(k).strip() for k in (point.get("keywords") or []) if str(k).strip()]
        matched: list[str] = []
        missing: list[str] = []
        for kw in kws:
            kw_low = kw.lower()
            if len(kw_low) <= 3 and kw_low.isalnum():
                hit = bool(re.search(rf"(?<![a-z0-9_]){re.escape(kw_low)}(?![a-z0-9_])", text_low))
            else:
                hit = kw_low in text_low
            (matched if hit else missing).append(kw)
        hints.append(
            {
                "index": idx,
                "text": str(point.get("text") or ""),
                "marks": float(point.get("marks") or 0.0),
                "matched_keywords": matched,
                "missing_keywords": missing,
                "hit_ratio": round(len(matched) / len(kws), 2) if kws else None,
            }
        )
    return hints

