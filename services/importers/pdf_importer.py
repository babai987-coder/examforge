"""5-Stage PDF Importer for ExamForge (PyMuPDF + pdfplumber + pytesseract + Snapshot Mode)."""

from __future__ import annotations

import logging
import math
import os
import re
import shutil
import unicodedata
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import pdfplumber
import pymupdf
import pytesseract
from PIL import Image

from services.grading import parse_answer_key_expression
from services.importers.base import BaseImporter, QuestionDict
from services.key_alignment import (
    build_alignment_preview,
    entries_to_map,
    parse_key_entries,
)

logger = logging.getLogger("examforge.pdf_importer")

PARSER_VERSION = "3.1"
MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_PDF_PAGES = 200
MAX_PIXMAP_PIXELS = 40_000_000  # ~40 MP cap to prevent OOM

# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

QUESTION_START_RE = re.compile(
    r"^\s*(?:"
    r"Question\s*(?:No\.?)?\s*(\d{1,3})\s*[:.)\-]?"
    r"|Q\.?\s*(?:No\.?)?\s*(\d{1,3})\s*[:.)\-]"
    r"|Q\.?\s*(\d{1,3})(?=\s+[A-Za-z\"'(])"
    r"|\((\d{1,3})\)\s+"
    r"|(\d{1,3})\s*[.)]\s+"
    r")(.*)$",
    re.IGNORECASE,
)

FORMAT_ISSUE_RE = re.compile(r"\[FORMAT\s+ISSUE\s*:\s*([^\]]+)\]", re.IGNORECASE)

# Format V1 / V1.1 exact patterns
V1_HEADER_FORMAT_RE = re.compile(r"^\s*FORMAT(?:\s+VERSION)?\s*:\s*V?(1(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_EXAM_TYPE_RE = re.compile(r"^\s*EXAM\s+TYPE\s*:\s*(.+)$", re.IGNORECASE)
V1_HEADER_TITLE_RE = re.compile(r"^\s*EXAM\s+TITLE\s*:\s*(.+)$", re.IGNORECASE)
V1_HEADER_TOTAL_RE = re.compile(r"^\s*TOTAL\s+QUESTIONS\s*:\s*(\d+)\s*$", re.IGNORECASE)
V1_HEADER_MARKS_RE = re.compile(r"^\s*MARKS\s+PER\s+CORRECT\s*:\s*([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_NEG_RE = re.compile(r"^\s*NEGATIVE\s+MARKING\s*:\s*([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_SUBMIT_UNLOCK_RE = re.compile(r"^\s*SUBMIT\s+UNLOCK\s*:\s*(\d+)\s*(?:min(?:utes?)?)?\s*$", re.IGNORECASE)
V1_SECTION_RE = re.compile(r"^\s*SECTION\s*:\s*(.+?)\s*$", re.IGNORECASE)
V1_QUESTION_RE = re.compile(r"^Q(\d+)\.\s*(.*)$")
V1_TAG_RE = re.compile(r"\[\s*(Topic|Difficulty|Type|Marks|Negative)\s*:\s*([^\]]+?)\s*\]", re.IGNORECASE)
V1_TYPE_ALIAS_MAP = {
    "mcq": "single_correct",
    "single": "single_correct",
    "single_correct": "single_correct",
    "multi": "multiple_correct",
    "multiple": "multiple_correct",
    "multiple_correct": "multiple_correct",
    "tf": "true_false",
    "true_false": "true_false",
    "true/false": "true_false",
    "tita": "tita",
    "numerical": "tita",
    "type_in": "tita",
    "fill": "fill_blank",
    "fill_blank": "fill_blank",
    "fill_in_the_blank": "fill_blank",
    "fib": "fill_blank",
    "assertion_reason": "assertion_reason",
    "match_following": "match_following",
    "passage": "passage",
}
V1_OPTION_RE = re.compile(r"^(?:([A-J])\)|\(([a-jA-J])\))\s+(.+)$")
V1_KEY_MARKER_RE = re.compile(r"^\s*===\s*ANSWER\s+KEY\s*===\s*$", re.IGNORECASE)
V1_SOL_MARKER_RE = re.compile(r"^\s*===\s*SOLUTIONS\s*===\s*$", re.IGNORECASE)
V1_KEY_LINE_RE = re.compile(r"^(\d+)\.\s*(.+)$")
V1_SOL_LINE_RE = re.compile(r"^S(\d+)\.\s*Answer:\s*(.+?)(?:(?:\.(?:\s+(.*)|$))|$)", re.IGNORECASE)

ALPHA_OPT_LINE_RE = re.compile(r"^\s*(?:-\s*)?(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).:])\s*(.*)$")
NUM_OPT_LINE_RE = re.compile(r"^\s*(?:\((10|[1-9])\)|(10|[1-9])\s*[).:])\s*(.*)$")
INLINE_ALPHA_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).])(?=\s|$)")
INLINE_NUM_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\((10|[1-9])\)|(10|[1-9])\s*[).])(?=\s|$)")

# B1: Only matched inside top/bottom 6% of page by y-coordinate
PAGE_NOISE_RE = re.compile(
    r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|[-–—]\s*\d+\s*[-–—]|\d+\s*/\s*\d+|\d{1,4})\s*$",
    re.IGNORECASE,
)

# B4: Require Passage/Comprehension followed by : or (Q...), or Directions: with colon
PASSAGE_HEADER_RE = re.compile(
    r"^\s*(?:(?:Passage|Comprehension)\s*(?:\d+\s*)?(?:\(\s*Q[^)]*\)\s*:?|:)|Directions(?:\s*\([^)]*\))?\s*:)\s*(.*)$",
    re.IGNORECASE,
)
PASSAGE_RANGE_RE = re.compile(r"(?:Q\.?\s*(?:Nos?\.?)?\s*)?(\d{1,3})\s*(?:to|[-–])\s*(\d{1,3})", re.IGNORECASE)

# B3: Whole-line answer key & strict word-boundary table pair
ANSWER_KEY_HEADER_RE = re.compile(
    r"^\s*(?:=+\s*)?(?:answer\s*key|answers|correct\s*answers|key)(?:\s*=+)?\s*[:\-]?\s*$",
    re.IGNORECASE,
)
ANSWER_PAIR_RE = re.compile(
    r"^\s*(?:Q\.?\s*)?(\d{1,3})\s*[.):\-]\s*\(?([A-J](?:\s*,\s*[A-J])*|10|[1-9])\)?\s*$",
    re.IGNORECASE,
)
ANSWER_TABLE_PAIR_RE = re.compile(
    r"(?<!\w)(\d{1,3})\s*[.):\-]\s*\(?([A-J](?:,[A-J])*|10|[1-9])\)?(?!\w)",
    re.IGNORECASE,
)

# B6: Solution headers
SOLUTION_PREFIXED_RE = re.compile(
    r"^\s*(?:S(\d+)|(?:Solution|Sol\.?|Explanation|Ans(?:wer)?\.?|Q\.?)\s*(?:for\s*)?(?:Q\.?\s*)?(\d{1,3}))\s*[:.)\-]\s*(.*)$",
    re.IGNORECASE,
)
SOLUTION_BARE_NUM_RE = re.compile(r"^\s*(\d{1,3})\s*[.)]\s+(.*)$")
MATH_SYMBOL_RE = re.compile(r"[∫∑∏√∞±×÷≠≤≥≈∂∇∆θλμπσφαβγ∈∉⊂∪∩→⇒⇔^_{}\\]")

LIGATURE_MAP = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "ft",
    "\ufb06": "st",
}
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ocr_available() -> bool:
    enabled = os.getenv("OCR_ENABLED", "true").strip().lower() not in {"0", "false", "no"}
    return enabled and shutil.which("tesseract") is not None


def get_installed_ocr_languages() -> list[dict[str, str]]:
    """Return installed tesseract OCR language options matching system binaries."""
    if not _ocr_available():
        return []
    label_map = {
        "eng": "English (eng)",
        "hin": "Hindi (hin)",
        "tel": "Telugu (tel)",
        "fra": "French (fra)",
        "ara": "Arabic (ara)",
    }
    try:
        langs = set(pytesseract.get_languages(config="")) - {"osd"}
    except Exception:
        langs = {"eng"}
    out: list[dict[str, str]] = []
    if "eng" in langs:
        out.append({"code": "eng", "label": "English (eng)"})
    for extra in ("hin", "tel", "fra", "ara"):
        if extra in langs:
            code = f"eng+{extra}" if "eng" in langs else extra
            out.append({"code": code, "label": f"English + {label_map[extra]}" if "eng" in langs else label_map[extra]})
    for other in sorted(langs - {"eng", "hin", "tel", "fra", "ara"}):
        out.append({"code": other, "label": other})
    return out or [{"code": "eng", "label": "English (eng)"}]


OPTION_LETTERS = tuple("ABCDEFGHIJ")
CHOICE_QTYPES = frozenset(
    {
        "single_correct",
        "multiple_correct",
        "assertion_reason",
        "match_following",
        "passage",
        "true_false",
    }
)


def _num_to_letter(label: str) -> str:
    mapping = {str(i + 1): OPTION_LETTERS[i] for i in range(10)}
    upper = label.strip().upper()
    return mapping.get(upper, upper)


def _normalize_option_dict(
    raw_opts: dict[str, str],
    duplicate_keys: set[str] | None = None,
) -> tuple[dict[str, str], list[str], bool]:
    """Return ordered parsed options dict, list of structural warnings, and whether low-confidence issues exist."""
    warnings: list[str] = []
    present_keys = [k for k in OPTION_LETTERS if str(raw_opts.get(k, "")).strip()]
    ordered = {k: str(raw_opts[k]).strip() for k in present_keys}
    has_issue = False
    if duplicate_keys:
        warnings.append("Duplicate option label(s): " + ", ".join(sorted(duplicate_keys)))
        has_issue = True
    if len(present_keys) < 2:
        warnings.append("Fewer than 2 non-empty options detected.")
        has_issue = True
    elif present_keys != list(OPTION_LETTERS[: len(present_keys)]):
        expected = list(OPTION_LETTERS[: len(present_keys)])
        missing = [k for k in expected if k not in present_keys]
        if not missing:
            missing = [k for k in OPTION_LETTERS[: OPTION_LETTERS.index(present_keys[-1])] if k not in present_keys]
        warnings.append("Option sequence has gap(s): " + ", ".join(missing or present_keys))
        has_issue = True
    return ordered, warnings, has_issue


def _normalize_parsed_answer(
    raw: str | None,
    qtype: str,
    opts: dict[str, str],
    had_numeric_labels: bool,
) -> str | None:
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    if qtype not in CHOICE_QTYPES:
        return s
    valid_keys = set(opts.keys())
    if "," in s or qtype == "multiple_correct":
        parts = [p.strip() for p in s.split(",") if p.strip()]
        mapped: list[str] = []
        for p in parts:
            if p.isdigit() and 1 <= int(p) <= 10:
                if not had_numeric_labels:
                    return None
                letter = OPTION_LETTERS[int(p) - 1]
            else:
                letter = p.upper()
            if valid_keys and letter not in valid_keys:
                return None
            mapped.append(letter)
        if not mapped:
            return None
        return ",".join(sorted(set(mapped), key=OPTION_LETTERS.index))
    if s.isdigit() and 1 <= int(s) <= 10:
        if not had_numeric_labels:
            return None
        letter = OPTION_LETTERS[int(s) - 1]
    else:
        letter = s.upper()
    if valid_keys and letter not in valid_keys:
        return None
    return letter


def _join_line_text(prev: str, nxt: str) -> str:
    """Append continuation line onto prev, repairing soft hyphenation across line breaks."""
    if not prev:
        return nxt
    if not nxt:
        return prev
    if re.search(r"[A-Za-z]{2,}-$", prev) and re.match(r"^[a-z]{2,}", nxt):
        return f"{prev[:-1]}{nxt}"
    return f"{prev}\n{nxt}".strip()


def _finalize_coverage_and_unassigned(
    raw_pages_lines: list[list[dict[str, Any]]],
    page_images: list[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Compute per-page & overall character coverage and group remaining unassigned text blocks."""
    per_page: list[dict[str, Any]] = []
    total_chars = 0
    assigned_chars = 0
    unassigned_recs: list[dict[str, Any]] = []

    for idx, recs in enumerate(raw_pages_lines):
        pnum = idx + 1
        p_tot = 0
        p_ass = 0
        for r in recs:
            c = len(re.sub(r"\s+", "", str(r.get("text") or "")))
            p_tot += c
            if r.get("_assigned"):
                p_ass += c
            elif c > 0:
                unassigned_recs.append(r)
        total_chars += p_tot
        assigned_chars += p_ass
        pct = round((p_ass / p_tot) * 100.0, 2) if p_tot > 0 else 100.0
        per_page.append(
            {
                "page": pnum,
                "assigned_chars": p_ass,
                "total_chars": p_tot,
                "pct": pct,
            }
        )

    overall_pct = round((assigned_chars / total_chars) * 100.0, 2) if total_chars > 0 else 100.0
    low_pages = [p["page"] for p in per_page if p["total_chars"] > 0 and p["pct"] < 90.0]
    below_threshold = (total_chars > 0 and overall_pct < 97.0) or bool(low_pages)

    # Group consecutive unassigned records on same page within vertical proximity
    unassigned_blocks: list[dict[str, Any]] = []
    cur_blk: dict[str, Any] | None = None
    for r in unassigned_recs:
        pnum = int(r.get("page") or 1)
        y0 = float(r.get("y0") or 0.0)
        y1 = float(r.get("y1") or y0)
        x0 = float(r.get("x0") or 0.0)
        x1 = float(r.get("x1") or x0)
        txt = str(r.get("text") or "").strip()
        if (
            cur_blk is not None
            and cur_blk["page"] == pnum
            and (y0 - cur_blk["y1"]) <= 28.0
            and abs(x0 - cur_blk["x0"]) <= 120.0
        ):
            cur_blk["text"] = _join_line_text(cur_blk["text"], txt)
            cur_blk["y1"] = max(cur_blk["y1"], y1)
            cur_blk["x1"] = max(cur_blk["x1"], x1)
            cur_blk["char_count"] += len(re.sub(r"\s+", "", txt))
        else:
            if cur_blk is not None:
                unassigned_blocks.append(cur_blk)
            pg_img = page_images[pnum - 1] if (page_images and 1 <= pnum <= len(page_images)) else None
            cur_blk = {
                "id": f"un_p{pnum}_{len(unassigned_blocks) + 1}",
                "page": pnum,
                "x0": round(x0, 1),
                "y0": round(y0, 1),
                "x1": round(x1, 1),
                "y1": round(y1, 1),
                "page_image_path": pg_img,
                "text": txt,
                "char_count": len(re.sub(r"\s+", "", txt)),
            }
    if cur_blk is not None:
        unassigned_blocks.append(cur_blk)

    coverage = {
        "overall_pct": overall_pct,
        "assigned_chars": assigned_chars,
        "total_chars": total_chars,
        "per_page": per_page,
        "low_coverage_pages": low_pages,
        "below_threshold": below_threshold,
    }
    return coverage, unassigned_blocks


def normalize_text(text: str) -> str:
    """Normalize ligatures, NFC, strip zero-width chars, repair isolated replacement hyphens, de-hyphenate newlines."""
    if not text:
        return ""
    for lig, rep in LIGATURE_MAP.items():
        text = text.replace(lig, rep)
    text = ZERO_WIDTH_RE.sub("", text)
    # Repair single U+FFFD replacement char sitting between letters (e.g. "well\ufffdpaid" -> "well-paid")
    text = re.sub(r"(?<=[A-Za-z])\ufffd(?=[A-Za-z])", "-", text)
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # De-hyphenate word broken across newline (e.g. "re-\nsult" -> "result")
    text = re.sub(r"([A-Za-z]{2,})-\n([a-z]{2,})", r"\1\2", text)
    # Collapse horizontal spaces/tabs per line, keep newlines intact
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def _extract_format_issues(text: str) -> tuple[str, list[str]]:
    """Extract '[FORMAT ISSUE: ...]' editorial notes across lines and return cleaned text + messages."""
    issues = [" ".join(m.group(1).split()) for m in FORMAT_ISSUE_RE.finditer(text) if m.group(1).strip()]
    cleaned = FORMAT_ISSUE_RE.sub("", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.split("\n")]
    out = "\n".join(ln for ln in lines if ln).strip()
    return out, issues


def _is_plausible_alpha_option(
    current_q: dict[str, Any],
    label: str,
    raw_line: str,
) -> bool:
    """Reject Roman numerals (I., II., i.) and far-jumped letters when they are stem prose rather than MCQ choices."""
    if current_q.get("opt_style") == "numeric":
        return label.upper() == "A"
    upper_label = label.upper()
    if upper_label not in OPTION_LETTERS:
        return False
    idx = OPTION_LETTERS.index(upper_label)
    opts = current_q.get("options") or {}
    present_idxs = [OPTION_LETTERS.index(k) for k in opts if str(opts.get(k, "")).strip()]

    # Lowercase or Roman 'I.' / '(i)' / 'I:' before any options reach H is always a Roman numeral statement, not Option I
    if upper_label == "I":
        if re.match(r"^\s*(?:\([Ii]\)|[Ii]\s*[.:])\s*", raw_line) and (not present_idxs or max(present_idxs) < 7):
            return False
        if not present_idxs or max(present_idxs) < 6:
            return False

    if not present_idxs:
        # First option of a block should start at A (or B only if A was lost, never C..J)
        if idx > 1:
            return False
        # Avoid bare lowercase "(b) " or "b. " mid-sentence without parentheses/punctuation cues? Keep lowercase "(a)" when it's first.
        return True

    max_idx = max(present_idxs)
    # Allow replacing an existing option (duplicate warning) or advancing 1..2 letters; reject huge forward jumps like D -> I
    if idx > max_idx + 2:
        return False
    return True


def is_garbled_text(text: str) -> bool:
    """Detect U+FFFD replacement chars or Private Use Area glyphs indicating broken font encoding."""
    if not text:
        return False
    bad = 0
    for ch in text:
        code = ord(ch)
        if ch == "\ufffd" or (0xE000 <= code <= 0xF8FF):
            bad += 1
    return bad >= 2 or (len(text) > 0 and bad / max(1, len(text)) > 0.05)


def _safe_get_pixmap(page: pymupdf.Page, dpi: int = 200, clip: pymupdf.Rect | None = None) -> pymupdf.Pixmap:
    """Render page or clip at requested DPI, capping total pixels at MAX_PIXMAP_PIXELS (~40 MP)."""
    rect = clip if clip is not None else page.rect
    w_pts = max(1.0, rect.width)
    h_pts = max(1.0, rect.height)
    scale = dpi / 72.0
    est_pixels = (w_pts * scale) * (h_pts * scale)
    if est_pixels > MAX_PIXMAP_PIXELS:
        factor = math.sqrt(MAX_PIXMAP_PIXELS / est_pixels)
        scale *= factor
    mat = pymupdf.Matrix(scale, scale)
    return page.get_pixmap(matrix=mat, clip=clip)


def validate_user_upload_path(upload_root: str | Path, user_id: int, rel_path: str | None) -> Path | None:
    """Validate rel_path is relative, has no '..', and resolves inside upload_root/<user_id>/."""
    if not rel_path:
        return None
    raw = str(rel_path).strip()
    if not raw:
        return None
    if raw.startswith(("/", "\\")) or ".." in Path(raw).parts or "\\" in raw:
        raise ValueError("Invalid file path.")
    user_root = (Path(upload_root) / str(user_id)).resolve()
    candidate = Path(upload_root) / raw
    if candidate.is_symlink():
        raise ValueError("Invalid file path.")
    resolved = candidate.resolve()
    try:
        resolved.relative_to(user_root)
    except ValueError as exc:
        raise ValueError("Access denied: file path outside your upload directory.") from exc
    return resolved


def validate_pdf_file(pdf_path: str | Path, max_pages: int = MAX_PDF_PAGES) -> Path:
    path = Path(pdf_path)
    if not path.exists() or not path.is_file():
        raise ValueError("Uploaded PDF file was not found on disk.")
    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files (.pdf) are supported.")
    size = path.stat().st_size
    if size == 0:
        raise ValueError("Uploaded PDF file is empty.")
    if size > MAX_PDF_SIZE_BYTES:
        raise ValueError("PDF exceeds the 25 MB maximum file size limit.")
    with path.open("rb") as fh:
        magic = fh.read(5)
    if magic != b"%PDF-":
        raise ValueError("Invalid PDF file: missing %PDF header.")
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        raise ValueError("This PDF appears to be damaged or unreadable.") from exc
    try:
        if len(doc) > max_pages:
            raise ValueError(f"PDF has {len(doc)} pages, exceeding the {max_pages}-page limit.")
    finally:
        doc.close()
    return path


def crop_page_region(
    upload_dir: str | Path, user_id: int, page_image_rel: str, x: float, y: float, w: float, h: float
) -> str:
    """Crop a normalized (0..1) rectangle from a user's rendered page image."""
    src = validate_user_upload_path(upload_dir, user_id, page_image_rel)
    if not src or not src.exists():
        raise ValueError("Source page image not found.")
    with Image.open(src) as img:
        iw, ih = img.size
        left = max(0, min(iw - 1, int(x * iw)))
        top = max(0, min(ih - 1, int(y * ih)))
        right = max(left + 10, min(iw, int((x + w) * iw)))
        bottom = max(top + 10, min(ih, int((y + h) * ih)))
        cropped = img.crop((left, top, right, bottom))
        out_name = f"crop_{uuid.uuid4().hex[:10]}.webp"
        out_path = src.parent / out_name
        cropped.save(str(out_path), format="WEBP", quality=85)
        rel = out_path.relative_to(Path(upload_dir).resolve())
        return str(rel).replace("\\", "/")


def _detect_question_type(text: str, opts: dict[str, str], has_passage: bool) -> str:
    low = text.lower()
    if has_passage:
        return "passage"
    if "assertion" in low and "reason" in low:
        return "assertion_reason"
    if "match" in low and ("column" in low or "list" in low or "following" in low):
        return "match_following"
    if "true or false" in low or (opts.get("A", "").lower() == "true" and opts.get("B", "").lower() == "false"):
        return "true_false"
    if "one or more" in low or "multiple correct" in low or "more than one" in low:
        return "multiple_correct"
    present = sum(1 for v in opts.values() if v.strip())
    # Only infer fill_blank or tita when fewer than 2 real options exist (MCQs with blanks stay choice MCQs!)
    if present < 2:
        if "____" in text or re.search(r"_{3,}", text) or "fill in the blank" in low or "fill in the blanks" in low or "[fill" in low:
            return "fill_blank"
        if any(
            kw in low
            for kw in (
                "integer",
                "numerical",
                "value of",
                "find ",
                "calculate",
                "tita",
                "type in the answer",
                "type your answer",
                "enter value",
                "nearest integer",
            )
        ):
            return "tita"
    return "single_correct"


def _build_typed_metadata(
    qtype: str,
    q_text: str,
    raw_ans: str | None,
) -> dict[str, Any]:
    """Build answer_kind, accepted_answers, abs_tol, rel_tol, blank_count, and normalized correct_option."""
    blank_count = max(1, len(re.findall(r"_{3,}", q_text or ""))) if qtype == "fill_blank" else 1
    low = (q_text or "").lower()
    numeric_hint = qtype == "tita" and any(
        kw in low for kw in ("integer", "numerical", "value of", "find ", "calculate", "how many", "number of")
    )
    hint_kind: str | None = "number" if numeric_hint else None
    if raw_ans and str(raw_ans).strip():
        parsed = parse_answer_key_expression(str(raw_ans), question_type=qtype, hint_answer_kind=hint_kind)
        return {
            "correct_option": parsed["correct_option"],
            "accepted_answers": parsed["accepted_answers"],
            "abs_tol": parsed["abs_tol"],
            "rel_tol": 0.0,
            "blank_count": max(blank_count, parsed["blank_count"]),
            "answer_kind": parsed["answer_kind"],
        }
    return {
        "correct_option": None,
        "accepted_answers": [],
        "abs_tol": 0.0,
        "rel_tol": 0.0,
        "blank_count": blank_count,
        "answer_kind": hint_kind or "text",
    }


def build_validation_report(questions: list[QuestionDict]) -> dict[str, Any]:
    total = len(questions)
    nums = [q["number"] for q in questions if isinstance(q.get("number"), int)]
    counts = Counter(nums)
    duplicates = sorted([n for n, c in counts.items() if c > 1])

    missing_numbers: list[int] = []
    if nums:
        min_n, max_n = min(nums), max(nums)
        if max_n - min_n < 400:
            existing = set(nums)
            missing_numbers = [n for n in range(1, max_n + 1) if n not in existing]

    incomplete_options = []
    for q in questions:
        if q.get("question_type") in CHOICE_QTYPES and not q.get("is_snapshot"):
            q_opts = q.get("options") or {}
            keys = [k for k in OPTION_LETTERS if str(q_opts.get(k, "")).strip()]
            if len(keys) < 2 or keys != list(OPTION_LETTERS[: len(keys)]):
                incomplete_options.append(q["number"])
    low_conf = [q["number"] for q in questions if float(q.get("confidence", 1.0)) < 0.7]
    snapshots = [q["number"] for q in questions if q.get("is_snapshot")]

    summary = f"Parsed {total} questions ({len(low_conf)} low-confidence, {len(snapshots)} snapshots)" if total else "No questions detected"
    issues: list[str] = []
    if duplicates:
        issues.append("duplicate question numbers: " + ", ".join(f"Q{n}" for n in duplicates[:8]))
    if missing_numbers:
        issues.append("missing question numbers: " + ", ".join(f"Q{n}" for n in missing_numbers[:8]))
    if issues:
        summary += " — " + "; ".join(issues)

    return {
        "total_parsed": total,
        "total_detected": total,
        "missing_numbers": missing_numbers[:50],
        "duplicate_numbers": duplicates,
        "incomplete_options": incomplete_options[:50],
        "low_confidence_numbers": low_conf[:50],
        "low_confidence_ids": low_conf[:50],
        "snapshot_numbers": snapshots[:50],
        "summary_banner": summary,
    }


def _split_inline_options(line: str, expected_style: str | None = None) -> list[tuple[str, str, str]]:
    """Split inline options on a line, including single-space ascending A->B->C->D."""
    # Try standard 2-space / tab inline first
    alpha_matches = list(INLINE_ALPHA_OPT_RE.finditer(line))
    if len(alpha_matches) >= 2 and expected_style != "numeric":
        out: list[tuple[str, str, str]] = []
        for idx, m in enumerate(alpha_matches):
            label = (m.group(1) or m.group(2)).upper()
            start = m.end()
            end = alpha_matches[idx + 1].start() if idx + 1 < len(alpha_matches) else len(line)
            out.append(("alpha", label, line[start:end].strip()))
        return out

    # Single-space ascending A -> B -> ... -> J (e.g. "A) 10 B) 20 C) 30 D) 40 E) 50")
    if expected_style != "numeric":
        single_re = re.compile(r"(?:^|\s)(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).])(?=\s+\S)")
        cand = list(single_re.finditer(line))
        if len(cand) >= 2:
            labels = [(m.group(1) or m.group(2)).upper() for m in cand]
            order = {ch: idx for idx, ch in enumerate(OPTION_LETTERS)}
            if all(order[labels[i]] < order[labels[i + 1]] for i in range(len(labels) - 1)) and labels[0] in {"A", "B"}:
                out = []
                for idx, m in enumerate(cand):
                    label = labels[idx]
                    start = m.end()
                    end = cand[idx + 1].start() if idx + 1 < len(cand) else len(line)
                    out.append(("alpha", label, line[start:end].strip()))
                return out

    num_matches = list(INLINE_NUM_OPT_RE.finditer(line))
    if len(num_matches) >= 2 and expected_style == "numeric":
        out = []
        for idx, m in enumerate(num_matches):
            label = _num_to_letter(m.group(1) or m.group(2))
            start = m.end()
            end = num_matches[idx + 1].start() if idx + 1 < len(num_matches) else len(line)
            out.append(("numeric", label, line[start:end].strip()))
        return out

    return []


def _parse_answer_lines(lines: list[str]) -> dict[int, str]:
    """Parse answer key lines strictly (B3) via unified ordered key parser."""
    return entries_to_map(parse_key_entries(lines))


def _page_has_ruling_lines(page: pymupdf.Page) -> bool:
    """Return True if the page contains horizontal or vertical ruling lines (likely a table)."""
    try:
        drawings = page.get_drawings()
    except Exception:
        return False
    horiz = 0
    vert = 0
    for d in drawings:
        rect = d.get("rect")
        if not rect:
            continue
        w = rect.width
        h = rect.height
        if w > 30 and h <= 3:
            horiz += 1
        elif h > 20 and w <= 3:
            vert += 1
        elif w > 30 and h > 20 and d.get("type") in {"s", "fs"}:
            horiz += 1
            vert += 1
    return horiz >= 2 and vert >= 2


def _cluster_vector_diagrams(
    page: pymupdf.Page, min_size: float = 24.0, gap: float = 18.0
) -> list[pymupdf.Rect]:
    """Cluster nearby vector drawings into diagram bounding boxes, ignoring page borders/lines."""
    try:
        drawings = page.get_drawings()
    except Exception:
        return []
    pw, ph = page.rect.width, page.rect.height
    rects: list[pymupdf.Rect] = []
    for d in drawings:
        r = d.get("rect")
        if not r:
            continue
        # Ignore full-page borders or thin ruling lines
        if r.width > pw * 0.88 and r.height > ph * 0.85:
            continue
        if r.width < 2 and r.height < 2:
            continue
        if (r.height <= 2.5 and r.width > pw * 0.5) or (r.width <= 2.5 and r.height > ph * 0.5):
            continue
        rects.append(pymupdf.Rect(r))

    if not rects:
        return []

    # Iterative union-find / merge of rects within `gap`
    merged: list[pymupdf.Rect] = []
    used = [False] * len(rects)
    for i, r in enumerate(rects):
        if used[i]:
            continue
        cur = pymupdf.Rect(r)
        used[i] = True
        changed = True
        while changed:
            changed = False
            expanded = pymupdf.Rect(cur.x0 - gap, cur.y0 - gap, cur.x1 + gap, cur.y1 + gap)
            for j, other in enumerate(rects):
                if not used[j] and expanded.intersects(other):
                    cur.include_rect(other)
                    used[j] = True
                    changed = True
        if cur.width >= min_size and cur.height >= min_size:
            merged.append(cur)
    return merged


def _detect_columns_x0(blocks: list[dict[str, Any]], page_width: float) -> str:
    """Detect 1col vs 2col using x0 histogram around page midpoint."""
    if not blocks or page_width <= 0:
        return "1col"
    mid = page_width * 0.5
    left_blocks = 0
    right_blocks = 0
    for b in blocks:
        x0, x1 = b["x0"], b["x1"]
        # Full-width blocks don't vote for 2-col
        if x0 < mid * 0.7 and x1 > mid * 1.25:
            continue
        if x1 <= mid * 1.08:
            left_blocks += 1
        elif x0 >= mid * 0.85:
            right_blocks += 1
    if left_blocks >= 2 and right_blocks >= 2:
        return "2col"
    return "1col"


def _order_blocks_column_aware(blocks: list[dict[str, Any]], page_width: float, mode: str) -> list[dict[str, Any]]:
    """Order blocks in reading order; in 2col keep full-width blocks at their vertical position."""
    if mode == "1col" or not blocks:
        return sorted(blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))

    mid = page_width * 0.5
    right_raw = [b for b in blocks if (b["x0"] + b["x1"]) / 2 > mid]
    # Partition blocks into full-width anchors (plus narrow section/key banners below right col) and column blocks
    full_width: list[dict[str, Any]] = []
    col_blocks: list[dict[str, Any]] = []
    for b in blocks:
        b_txt = " ".join(str(ln.get("text", "")) for ln in b.get("lines", [])).strip()
        is_key_or_sec_banner = bool(
            ANSWER_KEY_HEADER_RE.match(b_txt) or re.match(r"^(?:===|SECTION\s*:|EXAM\s+TITLE\s*:)", b_txt, re.I)
        )
        overlaps_right = any(rb["y1"] >= b["y0"] and rb["y0"] <= b["y1"] + 6 for rb in right_raw if rb is not b)
        if (b["x0"] < mid * 0.65 and b["x1"] > mid * 1.3) or (is_key_or_sec_banner and not overlaps_right):
            full_width.append(b)
        else:
            col_blocks.append(b)

    full_width.sort(key=lambda b: b["y0"])
    if not full_width:
        left = sorted([b for b in col_blocks if (b["x0"] + b["x1"]) / 2 <= mid], key=lambda b: b["y0"])
        right = sorted([b for b in col_blocks if (b["x0"] + b["x1"]) / 2 > mid], key=lambda b: b["y0"])
        return left + right

    # Segment vertically by full-width blocks so full-width headers/passages stay in vertical order
    ordered: list[dict[str, Any]] = []
    prev_y = -1e9
    for fw in full_width:
        band = [b for b in col_blocks if prev_y <= b["y0"] < fw["y0"]]
        left = sorted([b for b in band if (b["x0"] + b["x1"]) / 2 <= mid], key=lambda b: b["y0"])
        right = sorted([b for b in band if (b["x0"] + b["x1"]) / 2 > mid], key=lambda b: b["y0"])
        ordered.extend(left)
        ordered.extend(right)
        ordered.append(fw)
        prev_y = fw["y0"]
    tail = [b for b in col_blocks if b["y0"] >= prev_y]
    left = sorted([b for b in tail if (b["x0"] + b["x1"]) / 2 <= mid], key=lambda b: b["y0"])
    right = sorted([b for b in tail if (b["x0"] + b["x1"]) / 2 > mid], key=lambda b: b["y0"])
    ordered.extend(left)
    ordered.extend(right)
    return ordered


# ---------------------------------------------------------------------------
# Format V1 Detector & Parser
# ---------------------------------------------------------------------------


def is_format_v1(full_text: str) -> bool:
    """Detect Format V1/V1.1 by presence of 'EXAM TYPE:' (or 'FORMAT: V1.1') and a 'Q1.' line."""
    has_exam_type = False
    has_q1 = False
    for raw in full_text.splitlines():
        line = normalize_text(raw)
        if V1_HEADER_EXAM_TYPE_RE.match(line) or V1_HEADER_FORMAT_RE.match(line):
            has_exam_type = True
        if re.match(r"^Q1\.\s*", line):
            has_q1 = True
        if has_exam_type and has_q1:
            return True
    return False


def _map_exam_type(raw_val: str) -> str:
    low = raw_val.strip().lower()
    if "3" in low:
        return "3h"
    if "2" in low:
        return "2h"
    return "1h"


def parse_format_v1_lines(
    line_records: list[dict[str, Any]],
) -> tuple[list[QuestionDict], dict[str, Any]]:
    """Parse Format V1 from ordered normalized line records ({text, page, y0, y1, x0, x1})."""
    exam_meta: dict[str, Any] = {
        "title": None,
        "type": "1h",
        "total_questions": None,
        "marks_correct": 4.0,
        "marks_negative": 0.0,
    }
    questions: list[dict[str, Any]] = []
    key_map: dict[int, str] = {}
    sol_map: dict[int, tuple[str, str]] = {}

    section = "General"
    mode = "questions"  # questions | key | solutions
    uses_v1_1 = False
    in_legend = False
    tag_errors: list[str] = []
    current_q: dict[str, Any] | None = None
    current_opt: str | None = None
    active_passage_id: str | None = None
    active_passage_text: str | None = None
    active_passage_range: tuple[int, int] | None = None
    in_passage = False
    passage_lines: list[str] = []
    current_sol_num: int | None = None
    current_sol_ans: str = ""
    current_sol_lines: list[str] = []
    key_entries: list[dict[str, Any]] = []

    def _flush_sol() -> None:
        nonlocal current_sol_num, current_sol_ans, current_sol_lines
        if current_sol_num is not None:
            sol_map[current_sol_num] = (current_sol_ans, "\n".join(current_sol_lines).strip())
        current_sol_num = None
        current_sol_ans = ""
        current_sol_lines = []

    def _flush_passage() -> None:
        nonlocal in_passage, active_passage_text, active_passage_id
        if in_passage and passage_lines:
            active_passage_text = "\n".join(passage_lines).strip()
            active_passage_id = uuid.uuid4().hex[:10]
        in_passage = False

    def _flush_q() -> None:
        nonlocal current_q, current_opt
        if current_q is not None:
            questions.append(current_q)
        current_q = None
        current_opt = None

    for rec in line_records:
        line = rec["text"]
        if not line:
            continue

        if V1_KEY_MARKER_RE.match(line):
            _flush_passage()
            _flush_q()
            rec["_assigned"] = "header_footer"
            mode = "key"
            continue
        if V1_SOL_MARKER_RE.match(line):
            _flush_passage()
            _flush_q()
            rec["_assigned"] = "header_footer"
            mode = "solutions"
            continue

        if mode == "questions":
            # Header fields (before Q1 or anytime before questions)
            if current_q is None:
                if re.match(r"^\s*HOW\s+TO\s+WRITE\s+QUESTIONS\b", line, re.I):
                    in_legend = True
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_FORMAT_RE.match(line):
                    in_legend = False
                    ver = m.group(1).strip()
                    if ver != "1":
                        uses_v1_1 = True
                    rec["_assigned"] = "header_footer"
                    continue
                if in_legend:
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_TITLE_RE.match(line):
                    exam_meta["title"] = m.group(1).strip()
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_EXAM_TYPE_RE.match(line):
                    exam_meta["type"] = _map_exam_type(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_TOTAL_RE.match(line):
                    exam_meta["total_questions"] = int(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_MARKS_RE.match(line):
                    exam_meta["marks_correct"] = float(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_NEG_RE.match(line):
                    exam_meta["marks_negative"] = float(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_SUBMIT_UNLOCK_RE.match(line):
                    exam_meta["submit_unlock_minutes"] = max(0, int(m.group(1)))
                    rec["_assigned"] = "header_footer"
                    continue

            if m := V1_SECTION_RE.match(line):
                _flush_passage()
                _flush_q()
                section = m.group(1).strip() or "General"
                rec["_assigned"] = "header_footer"
                continue

            if pm := PASSAGE_HEADER_RE.match(line):
                _flush_q()
                in_passage = True
                passage_lines = []
                active_passage_range = None
                if rm := PASSAGE_RANGE_RE.search(line):
                    active_passage_range = (int(rm.group(1)), int(rm.group(2)))
                rest = (pm.group(1) or "").strip()
                if rest:
                    passage_lines.append(rest)
                rec["_assigned"] = "question"
                uses_v1_1 = True
                continue

            if m := V1_QUESTION_RE.match(line):
                _flush_passage()
                _flush_q()
                rec["_assigned"] = "question"
                q_num = int(m.group(1))
                raw_rest = (m.group(2) or "").strip()
                topic = "General"
                difficulty = None
                explicit_type = None
                q_marks_correct = None
                q_marks_negative = None

                for tm in V1_TAG_RE.finditer(raw_rest):
                    tag_key = tm.group(1).lower()
                    tag_val = tm.group(2).strip()
                    if tag_key == "topic":
                        topic = tag_val or "General"
                    elif tag_key == "difficulty":
                        diff_cap = tag_val.title()
                        if diff_cap in {"Easy", "Medium", "Hard"}:
                            difficulty = diff_cap
                        else:
                            tag_errors.append(f"Q{q_num} invalid difficulty '{tag_val}'")
                    elif tag_key == "type":
                        uses_v1_1 = True
                        mapped = V1_TYPE_ALIAS_MAP.get(tag_val.lower().replace("-", "_").replace(" ", "_"))
                        if mapped:
                            explicit_type = mapped
                        else:
                            tag_errors.append(f"Q{q_num} unknown question type tag '{tag_val}'")
                    elif tag_key == "marks":
                        uses_v1_1 = True
                        try:
                            mv = float(tag_val)
                            if mv < 0:
                                tag_errors.append(f"Q{q_num} negative Marks value ({mv})")
                            else:
                                q_marks_correct = mv
                        except ValueError:
                            tag_errors.append(f"Q{q_num} invalid Marks tag '{tag_val}'")
                    elif tag_key == "negative":
                        uses_v1_1 = True
                        try:
                            nv = float(tag_val)
                            if nv < 0:
                                tag_errors.append(f"Q{q_num} negative Negative tag ({nv})")
                            else:
                                q_marks_negative = nv
                        except ValueError:
                            tag_errors.append(f"Q{q_num} invalid Negative tag '{tag_val}'")

                q_text, fmt_issues = _extract_format_issues(V1_TAG_RE.sub("", raw_rest).strip())
                p_txt = None
                p_id = None
                if active_passage_text:
                    if active_passage_range is None or (active_passage_range[0] <= q_num <= active_passage_range[1]):
                        p_txt = active_passage_text
                        p_id = active_passage_id
                current_q = {
                    "number": q_num,
                    "source_number": q_num,
                    "subject": section,
                    "topic": topic,
                    "difficulty": difficulty,
                    "explicit_type": explicit_type,
                    "marks_correct": q_marks_correct,
                    "marks_negative": q_marks_negative,
                    "passage": p_txt,
                    "passage_id": p_id,
                    "text": q_text,
                    "options": {},
                    "dup_opts": set(),
                    "opt_style": "alpha",
                    "format_issues": fmt_issues,
                    "page_number": rec.get("page", 1),
                    "y0": rec.get("y0", 0.0),
                    "y1": rec.get("y1", 0.0),
                }
                current_opt = None
                continue

            if in_passage:
                passage_lines.append(line)
                rec["_assigned"] = "question"
                continue

            if current_q is not None:
                rec["_assigned"] = "question"
                clean_line, fmt_issues = _extract_format_issues(line)
                if fmt_issues:
                    current_q["format_issues"].extend(fmt_issues)
                if not clean_line:
                    continue
                if m := V1_OPTION_RE.match(clean_line):
                    opt_key = (m.group(1) or m.group(2)).upper()
                    if _is_plausible_alpha_option(current_q, opt_key, clean_line):
                        opt_val = m.group(3).strip()
                        if opt_key in current_q["options"]:
                            current_q["dup_opts"].add(opt_key)
                        current_q["options"][opt_key] = opt_val
                        current_opt = opt_key
                        current_q["y1"] = max(current_q["y1"], rec.get("y1", 0.0))
                        continue

                if current_opt is not None:
                    prev = current_q["options"].get(current_opt, "")
                    current_q["options"][current_opt] = _join_line_text(prev, clean_line)
                else:
                    prev = current_q["text"]
                    current_q["text"] = _join_line_text(prev, clean_line)
                current_q["y1"] = max(current_q["y1"], rec.get("y1", 0.0))

        elif mode == "key":
            parsed_line = parse_key_entries([line])
            if parsed_line:
                rec["_assigned"] = "key_solution"
                for ent in parsed_line:
                    knum = int(ent["key_num"])
                    kval = ent["raw_answer"]
                    if re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", kval):
                        parts = [p.strip().upper() for p in kval.split(",") if p.strip()]
                        kval = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                    key_map[knum] = kval
                    key_entries.append({"index": len(key_entries), "key_num": knum, "raw_answer": kval})
            elif m := V1_KEY_LINE_RE.match(line.strip()):
                rec["_assigned"] = "key_solution"
                key_raw = m.group(2).strip()
                if re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", key_raw):
                    parts = [p.strip().upper() for p in key_raw.split(",") if p.strip()]
                    key_raw = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                knum = int(m.group(1))
                key_map[knum] = key_raw
                key_entries.append({"index": len(key_entries), "key_num": knum, "raw_answer": key_raw})

        elif mode == "solutions":
            if m := V1_SOL_LINE_RE.match(line):
                _flush_sol()
                rec["_assigned"] = "key_solution"
                current_sol_num = int(m.group(1))
                sol_raw = m.group(2).strip()
                if re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", sol_raw):
                    parts = [p.strip().upper() for p in sol_raw.split(",") if p.strip()]
                    sol_raw = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                current_sol_ans = sol_raw
                rest = (m.group(3) or "").strip()
                if rest:
                    current_sol_lines.append(rest)
            elif current_sol_num is not None:
                rec["_assigned"] = "key_solution"
                current_sol_lines.append(line)

    _flush_passage()
    _flush_q()
    _flush_sol()

    # Validation
    errors: list[str] = list(tag_errors)
    expected_total = exam_meta.get("total_questions")
    if expected_total is not None and len(questions) != expected_total:
        errors.append(f"Expected {expected_total} questions, found {len(questions)}")

    q_nums = [q["number"] for q in questions]
    if q_nums:
        expected_seq = list(range(1, len(questions) + 1))
        if q_nums != expected_seq:
            missing = sorted(set(range(1, max(q_nums) + 1)) - set(q_nums))
            if missing:
                errors.append(f"Missing or non-continuous question numbers: {missing[:10]}")
            else:
                errors.append("Question numbering is not continuous starting at Q1")

    for q in questions:
        qn = q["number"]
        q_text_clean, stem_issues = _extract_format_issues(q["text"])
        q["text"] = q_text_clean
        if stem_issues:
            q.setdefault("format_issues", []).extend(stem_issues)
        for ok in list(q["options"].keys()):
            ok_clean, ok_issues = _extract_format_issues(q["options"][ok])
            q["options"][ok] = ok_clean
            if ok_issues:
                q.setdefault("format_issues", []).extend(ok_issues)
        opts, opt_warnings, opt_issue = _normalize_option_dict(q["options"], q.get("dup_opts"))
        qtype = q.get("explicit_type") or _detect_question_type(q["text"], opts, False)
        if qtype == "single_correct" and not opts and qn in key_map:
            if not re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", key_map[qn]):
                qtype = "tita"
        if qtype == "true_false" and len(opts) < 2:
            opts = {"A": "True", "B": "False"}
            opt_warnings, opt_issue = [], False
        if qtype not in CHOICE_QTYPES or len(opts) != 4:
            uses_v1_1 = True
        if qn in key_map and any(sym in key_map[qn] for sym in ("±", "+/-", "|", ";;")):
            uses_v1_1 = True
        q["_norm_opts"] = opts
        q["_qtype"] = qtype
        q["_warnings"] = opt_warnings
        q["_opt_issue"] = opt_issue
        if qtype in CHOICE_QTYPES and opt_issue:
            errors.extend(f"Q{qn} {w}" for w in opt_warnings)
        if qtype not in CHOICE_QTYPES and opts:
            errors.append(f"Q{qn} typed question should not define letter options ({', '.join(opts.keys())})")
        if qtype == "fill_blank" and qn in key_map:
            text_blanks = len(re.findall(r"_{3,}", q["text"]))
            parsed_fill = parse_answer_key_expression(key_map[qn], question_type="fill_blank")
            if not parsed_fill["accepted_answers"]:
                errors.append(f"Q{qn} missing valid fill_blank answer key")
            elif text_blanks > 1 and parsed_fill["blank_count"] != text_blanks:
                errors.append(f"Q{qn} fill_blank text has {text_blanks} blanks but answer key specifies {parsed_fill['blank_count']}")
        if qtype == "tita" and qn in key_map:
            parsed_tita = parse_answer_key_expression(key_map[qn], question_type="tita")
            if not parsed_tita["accepted_answers"]:
                errors.append(f"Q{qn} missing valid TITA answer key")
        if key_map and qn not in key_map:
            errors.append(f"Missing answer key for Q{qn}")
        elif qn in key_map and qtype in CHOICE_QTYPES:
            if _normalize_parsed_answer(key_map[qn], qtype, opts, had_numeric_labels=False) is None:
                errors.append(f"Q{qn} answer key ({key_map[qn]}) is outside question options ({', '.join(opts.keys())})")
        if sol_map and qn not in sol_map:
            errors.append(f"Missing solution for Q{qn}")
        if qn in key_map and qn in sol_map:
            sol_ans = sol_map[qn][0]
            cmp_key = (
                parse_answer_key_expression(key_map[qn], qtype)["correct_option"]
                if qtype not in CHOICE_QTYPES
                else key_map[qn]
            )
            cmp_sol = (
                parse_answer_key_expression(sol_ans, qtype)["correct_option"]
                if qtype not in CHOICE_QTYPES
                else sol_ans
            )
            if cmp_sol != cmp_key:
                errors.append(f"Q{qn} solution answer ({sol_ans}) mismatches answer key ({key_map[qn]})")

    if not key_map:
        errors.append("Missing === ANSWER KEY === entries")
    if not sol_map:
        errors.append("Missing === SOLUTIONS === entries")

    num_counts = Counter(q["number"] for q in questions)
    seen_stems: dict[str, int] = {}
    normalized_qs: list[QuestionDict] = []
    for q in questions:
        qn = q["number"]
        opts = q["_norm_opts"]
        qtype = q["_qtype"]
        raw_ans = key_map.get(qn) or (sol_map[qn][0] if qn in sol_map else None)
        if qtype in CHOICE_QTYPES:
            correct = _normalize_parsed_answer(raw_ans, qtype, opts, had_numeric_labels=False)
            typed_meta = {
                "answer_kind": "text",
                "accepted_answers": [],
                "abs_tol": 0.0,
                "rel_tol": 0.0,
                "blank_count": 1,
            }
        else:
            typed_meta = _build_typed_metadata(qtype, q["text"], raw_ans)
            correct = typed_meta["correct_option"]
        explanation = sol_map[qn][1] if qn in sol_map else ""
        opt_issue = q["_opt_issue"] and (qtype in CHOICE_QTYPES)
        q_warnings: list[str] = list(q["_warnings"]) if opt_issue else []
        for fi in q.get("format_issues") or []:
            if fi not in q_warnings:
                q_warnings.append(fi)
        dup_issue = False
        stem_fp = re.sub(r"\W+", "", q["text"].lower())
        if len(stem_fp) >= 24:
            if stem_fp in seen_stems:
                dup_issue = True
                q_warnings.append(f"Possible duplicate of Q{seen_stems[stem_fp]} (matching question text).")
            else:
                seen_stems[stem_fp] = qn
        if num_counts.get(qn, 0) > 1:
            dup_issue = True
            msg_dup = f"Duplicate question number Q{qn} in source PDF."
            if msg_dup not in q_warnings:
                q_warnings.append(msg_dup)
        low_conf = bool(opt_issue or dup_issue or (q.get("format_issues") or []))
        conf = 0.55 if (opt_issue or dup_issue) else (0.65 if low_conf else 1.0)
        normalized_qs.append(
            {
                "number": qn,
                "source_number": qn,
                "position": len(normalized_qs) + 1,
                "question_type": qtype,
                "text": q["text"],
                "options": opts if qtype in CHOICE_QTYPES else {},
                "option_label_style": "alpha",
                "correct_option": correct,
                "answer_source": "pdf_unverified" if correct else "manual",
                **typed_meta,
                "marks_correct": q.get("marks_correct"),
                "marks_negative": q.get("marks_negative"),
                "explanation": explanation,
                "subject": q["subject"],
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "passage": q.get("passage"),
                "passage_id": q.get("passage_id"),
                "confidence": conf,
                "image_path": None,
                "page_image_path": None,
                "page_thumb_path": None,
                "is_snapshot": False,
                "page_number": q["page_number"],
                "low_confidence": low_conf,
                "warnings": q_warnings,
                "parse_warnings": q_warnings,
            }
        )

    fmt_label = "v1.1" if uses_v1_1 else "v1"
    ok_banner = "Format V1.1 verified" if uses_v1_1 else "Format V1 verified"
    banner = ok_banner if not errors else "; ".join(errors[:8])
    meta = {
        "format": fmt_label,
        "exam_meta": exam_meta,
        "validation_banner": banner,
        "v1_errors": errors,
        "has_answer_key": bool(key_map),
        "has_solutions": bool(sol_map),
        "key_entries": key_entries,
    }
    return normalized_qs, meta


# ---------------------------------------------------------------------------
# Main Importer Class
# ---------------------------------------------------------------------------


class PdfImporter(BaseImporter):
    """Extracts MCQs, tables, images, passages, answer keys, and solutions from PDFs."""

    source_type = "pdf"

    def __init__(
        self,
        upload_dir: str | Path | None = None,
        job_id: str | None = None,
        user_id: int | None = None,
        ocr_lang: str = "eng",
        progress_cb: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        base_dir = Path(upload_dir) if upload_dir is not None else Path("uploads")
        self.upload_dir = base_dir.resolve()
        self.job_id = job_id or f"job_{uuid.uuid4().hex[:12]}"
        self.user_id = user_id
        self.ocr_lang = ocr_lang
        self.rel_prefix = f"{user_id}/{self.job_id}" if user_id is not None else self.job_id
        self.job_dir = self.upload_dir / self.rel_prefix
        self.job_dir.mkdir(parents=True, exist_ok=True)
        self.progress_cb = progress_cb
        self.last_metadata: dict[str, Any] = {}

    def _report(self, done: int, total: int, msg: str) -> None:
        if self.progress_cb:
            self.progress_cb({"pages_done": done, "total_pages": total, "message": msg})

    def _extract_page_lines(
        self,
        page: pymupdf.Page,
        page_num: int,
        force_mode: str | None = None,
    ) -> tuple[list[dict[str, Any]], str, bool, bool]:
        """Extract normalized line records from a PDF page with column awareness & OCR fallback."""
        pw, ph = page.rect.width, page.rect.height
        raw_dict = page.get_text("dict")
        blocks: list[dict[str, Any]] = []

        for b in raw_dict.get("blocks", []):
            if b.get("type") != 0:
                continue
            bx0, by0, bx1, by1 = b.get("bbox", (0, 0, pw, ph))
            block_lines: list[dict[str, Any]] = []
            for ln in b.get("lines", []):
                spans_text = "".join(s.get("text", "") for s in ln.get("spans", []))
                lx0, ly0, lx1, ly1 = ln.get("bbox", (bx0, by0, bx1, by1))
                norm = normalize_text(spans_text)
                if norm:
                    block_lines.append({"text": norm, "x0": lx0, "y0": ly0, "x1": lx1, "y1": ly1})
            if block_lines:
                blocks.append({"x0": bx0, "y0": by0, "x1": bx1, "x2": bx1, "y1": by1, "lines": block_lines})

        raw_joined = "\n".join(ln["text"] for b in blocks for ln in b["lines"])
        garbled = is_garbled_text(raw_joined)
        used_ocr = False

        if force_mode == "ocr" or (len(raw_joined.strip()) < 30 and _ocr_available()):
            try:
                pix = _safe_get_pixmap(page, dpi=220)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                ocr_txt = normalize_text(pytesseract.image_to_string(img) or "")
                if force_mode == "ocr" or len(ocr_txt.strip()) > len(raw_joined.strip()):
                    used_ocr = True
                    garbled = is_garbled_text(ocr_txt)
                    ocr_lines = [
                        {"text": ln, "page": page_num, "x0": 0.0, "y0": float(idx * 15), "x1": pw, "y1": float((idx + 1) * 15), "page_height": ph, "page_width": pw, "_assigned": None}
                        for idx, ln in enumerate(ocr_txt.splitlines())
                        if ln.strip()
                    ]
                    return ocr_lines, "1col", garbled, used_ocr, list(ocr_lines)
            except Exception as exc:
                logger.warning("OCR fallback failed on page %d: %s", page_num, exc)

        col_mode = force_mode if force_mode in {"1col", "2col"} else _detect_columns_x0(blocks, pw)
        ordered_blocks = _order_blocks_column_aware(blocks, pw, col_mode)

        lines_out: list[dict[str, Any]] = []
        raw_records: list[dict[str, Any]] = []
        for b in ordered_blocks:
            for ln in b["lines"]:
                txt = ln["text"]
                rec = {
                    "text": txt,
                    "page": page_num,
                    "x0": ln["x0"],
                    "y0": ln["y0"],
                    "x1": ln["x1"],
                    "y1": ln["y1"],
                    "page_height": ph,
                    "page_width": pw,
                    "_assigned": None,
                }
                raw_records.append(rec)
                # B1: Remove page numbers ONLY in top 6% or bottom 6% of the page
                in_margin = (ln["y0"] < ph * 0.06) or (ln["y1"] > ph * 0.94)
                if in_margin and PAGE_NOISE_RE.match(txt):
                    rec["_assigned"] = "header_footer"
                    continue
                lines_out.append(rec)
        return lines_out, col_mode, garbled, used_ocr, raw_records

    def _strip_repeated_headers_footers(self, pages_lines: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
        """B2: Remove repeated top/bottom 8% headers/footers and repeated watermark stamps."""
        if len(pages_lines) < 2:
            return pages_lines

        def _edge_fp(txt: str) -> str:
            return re.sub(r"\d+", "#", txt.lower()).strip()

        watermark_re = re.compile(r"^(?:DRAFT|CONFIDENTIAL|WATERMARK|SPECIMEN(?:\s+COPY)?|DO\s+NOT\s+DISTRIBUTE|SAMPLE\s+ONLY)$", re.I)

        counts: Counter[str] = Counter()
        wm_counts: Counter[str] = Counter()
        for page_recs in pages_lines:
            seen_on_page: set[str] = set()
            seen_wm: set[str] = set()
            for rec in page_recs:
                ph = rec.get("page_height", 800.0)
                if rec["y0"] < ph * 0.08 or rec["y1"] > ph * 0.92:
                    seen_on_page.add(_edge_fp(rec["text"]))
                if watermark_re.match(rec["text"].strip()):
                    seen_wm.add(rec["text"].strip().upper())
            for fp in seen_on_page:
                counts[fp] += 1
            for wm in seen_wm:
                wm_counts[wm] += 1

        min_repeat = 2 if len(pages_lines) <= 4 else max(2, int(len(pages_lines) * 0.4))
        repeated_fps = {fp for fp, c in counts.items() if c >= min_repeat}
        repeated_wms = {wm for wm, c in wm_counts.items() if c >= 2}
        if not repeated_fps and not repeated_wms:
            return pages_lines

        cleaned: list[list[dict[str, Any]]] = []
        for page_recs in pages_lines:
            out: list[dict[str, Any]] = []
            for rec in page_recs:
                txt = rec["text"]
                ph = rec.get("page_height", 800.0)
                in_edge = rec["y0"] < ph * 0.08 or rec["y1"] > ph * 0.92
                is_protected = bool(
                    QUESTION_START_RE.match(txt)
                    or ALPHA_OPT_LINE_RE.match(txt)
                    or NUM_OPT_LINE_RE.match(txt)
                    or V1_QUESTION_RE.match(txt)
                    or V1_OPTION_RE.match(txt)
                    or ANSWER_KEY_HEADER_RE.match(txt)
                    or V1_SOL_MARKER_RE.match(txt)
                )
                if (in_edge and _edge_fp(txt) in repeated_fps and not is_protected) or (
                    txt.strip().upper() in repeated_wms and not is_protected
                ):
                    rec["_assigned"] = "header_footer"
                    continue
                out.append(rec)
            cleaned.append(out)
        return cleaned

    def _save_page_images(self, doc: pymupdf.Document) -> tuple[list[str], list[str]]:
        page_images: list[str] = []
        page_thumbs: list[str] = []
        for idx, page in enumerate(doc):
            pnum = idx + 1
            pix = _safe_get_pixmap(page, dpi=115)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img_name = f"page_{pnum}.webp"
            img.save(str(self.job_dir / img_name), format="WEBP", quality=80)
            page_images.append(f"{self.rel_prefix}/{img_name}")

            thumb = img.copy()
            thumb.thumbnail((320, 440))
            thumb_name = f"thumb_{pnum}.webp"
            thumb.save(str(self.job_dir / thumb_name), format="WEBP", quality=75)
            page_thumbs.append(f"{self.rel_prefix}/{thumb_name}")
        return page_images, page_thumbs

    def _extract_page_diagrams(self, doc: pymupdf.Document) -> dict[int, list[dict[str, Any]]]:
        """Extract raster images (converted to PNG/WEBP) and vector diagram clusters per page."""
        diagrams_by_page: dict[int, list[dict[str, Any]]] = {}
        for idx, page in enumerate(doc):
            pnum = idx + 1
            items: list[dict[str, Any]] = []

            # 1. Raster images on page (convert jpx/jb2/etc. to PNG)
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                try:
                    rects = page.get_image_rects(xref)
                    if not rects:
                        continue
                    r = rects[0]
                    if r.width < 20 or r.height < 20:
                        continue
                    extracted = doc.extract_image(xref)
                    if not extracted or not extracted.get("image"):
                        continue
                    # Always normalize to PNG via Pillow (no raw jpx/jb2)
                    from io import BytesIO

                    with Image.open(BytesIO(extracted["image"])) as pil_img:
                        rgb = pil_img.convert("RGB") if pil_img.mode not in {"RGB", "RGBA"} else pil_img
                        out_name = f"diag_p{pnum}_x{xref}.png"
                        rgb.save(str(self.job_dir / out_name), format="PNG")
                        items.append(
                            {
                                "rel_path": f"{self.rel_prefix}/{out_name}",
                                "y0": float(r.y0),
                                "y1": float(r.y1),
                                "x0": float(r.x0),
                                "x1": float(r.x1),
                            }
                        )
                except Exception:
                    continue

            # 2. Vector diagram clusters (render crop at 200 DPI if no raster overlaps)
            for v_idx, vrect in enumerate(_cluster_vector_diagrams(page)):
                overlaps = any(
                    pymupdf.Rect(it["x0"], it["y0"], it["x1"], it["y1"]).intersects(vrect) for it in items
                )
                if overlaps:
                    continue
                try:
                    pix = _safe_get_pixmap(page, dpi=200, clip=vrect)
                    out_name = f"vec_p{pnum}_{v_idx}.png"
                    pix.save(str(self.job_dir / out_name))
                    items.append(
                        {
                            "rel_path": f"{self.rel_prefix}/{out_name}",
                            "y0": float(vrect.y0),
                            "y1": float(vrect.y1),
                            "x0": float(vrect.x0),
                            "x1": float(vrect.x1),
                        }
                    )
                except Exception:
                    continue

            if items:
                diagrams_by_page[pnum] = items
        return diagrams_by_page

    def _render_question_bbox_snapshot(
        self, page: pymupdf.Page, q_recs: list[dict[str, Any]], q_num: int, page_num: int
    ) -> str:
        """Render a 200 DPI crop of the question's own column-aware bounding box (never whole page)."""
        pw, ph = page.rect.width, page.rect.height
        if q_recs:
            x0 = max(0.0, min(r["x0"] for r in q_recs) - 10.0)
            y0 = max(0.0, min(r["y0"] for r in q_recs) - 8.0)
            x1 = min(pw, max(r["x1"] for r in q_recs) + 10.0)
            y1 = min(ph, max(r["y1"] for r in q_recs) + 10.0)
            clip = pymupdf.Rect(x0, y0, max(x0 + 40.0, x1), max(y0 + 30.0, y1))
        else:
            clip = pymupdf.Rect(0, 0, pw, min(ph, ph * 0.35))

        pix = _safe_get_pixmap(page, dpi=200, clip=clip)
        out_name = f"snap_p{page_num}_q{q_num}_{uuid.uuid4().hex[:6]}.webp"
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img.save(str(self.job_dir / out_name), format="WEBP", quality=85)
        return f"{self.rel_prefix}/{out_name}"

    def _parse_generic_lines(
        self,
        doc: pymupdf.Document,
        pages_lines: list[list[dict[str, Any]]],
        garbled_pages: set[int],
        page_images: list[str],
        page_thumbs: list[str],
        diagrams_by_page: dict[int, list[dict[str, Any]]],
    ) -> tuple[list[QuestionDict], dict[str, Any]]:
        """Parse non-V1 PDFs with section headers, Roman/sub-list guards, duplicate tracking, and bbox snapshots."""
        flat_lines = [rec for page_recs in pages_lines for rec in page_recs]

        # Extract embedded answer key & optional === SOLUTIONS === sections if present
        embedded_key: dict[int, str] = {}
        key_entries: list[dict[str, Any]] = []
        embedded_sols: dict[int, tuple[str, str]] = {}
        q_section_lines: list[dict[str, Any]] = []
        section_mode = "questions"  # questions | key | solutions
        key_rec_buf: list[dict[str, Any]] = []
        sol_rec_buf: list[dict[str, Any]] = []
        for rec in flat_lines:
            txt = rec["text"]
            if ANSWER_KEY_HEADER_RE.match(txt):
                section_mode = "key"
                rec["_assigned"] = "header_footer"
                continue
            if V1_SOL_MARKER_RE.match(txt):
                section_mode = "solutions"
                rec["_assigned"] = "header_footer"
                continue
            if section_mode == "key":
                key_rec_buf.append(rec)
            elif section_mode == "solutions":
                sol_rec_buf.append(rec)
            else:
                q_section_lines.append(rec)
        if key_rec_buf:
            key_lines_only: list[str] = []
            in_fmt_issue = False
            for krec in key_rec_buf:
                ktxt = krec["text"]
                if in_fmt_issue:
                    krec["_assigned"] = "header_footer"
                    if "]" in ktxt:
                        in_fmt_issue = False
                    continue
                if re.search(r"\[FORMAT\s+ISSUE\s*:", ktxt, re.I) and "]" not in ktxt:
                    krec["_assigned"] = "header_footer"
                    in_fmt_issue = True
                    continue
                clean_k, k_issues = _extract_format_issues(ktxt)
                if not clean_k and k_issues:
                    krec["_assigned"] = "header_footer"
                    continue
                entries_here = parse_key_entries([ktxt])
                if entries_here:
                    krec["_assigned"] = "key_solution"
                    key_lines_only.append(ktxt)
                elif k_issues:
                    krec["_assigned"] = "header_footer"
            key_entries = parse_key_entries(key_lines_only)
            embedded_key = entries_to_map(key_entries)
        if sol_rec_buf:
            cur_snum: int | None = None
            cur_sans = ""
            cur_slines: list[str] = []
            for srec in sol_rec_buf:
                sraw = srec["text"]
                sline, _ = _extract_format_issues(sraw)
                if not sline:
                    srec["_assigned"] = "header_footer"
                    continue
                if sm := V1_SOL_LINE_RE.match(sline):
                    if cur_snum is not None:
                        embedded_sols[cur_snum] = (cur_sans, "\n".join(cur_slines).strip())
                    srec["_assigned"] = "key_solution"
                    cur_snum = int(sm.group(1))
                    cur_sans = sm.group(2).strip()
                    rest_s = (sm.group(3) or "").strip()
                    cur_slines = [rest_s] if rest_s else []
                elif cur_snum is not None:
                    srec["_assigned"] = "key_solution"
                    cur_slines.append(sline)
            if cur_snum is not None:
                embedded_sols[cur_snum] = (cur_sans, "\n".join(cur_slines).strip())

        q_prefixed_count = sum(
            1
            for rec in q_section_lines
            if re.match(r"^\s*(?:Q\.?\s*(?:No\.?)?|Question\s*(?:No\.?)?)\s*\d{1,3}(?:[:.)\-]|\s+[A-Za-z\"'(])", rec["text"], re.I)
        )
        prefer_q_prefix = q_prefixed_count >= 3

        gen_exam_meta: dict[str, Any] = {
            "title": None,
            "type": "1h",
            "total_questions": None,
            "marks_correct": 4.0,
            "marks_negative": 0.0,
            "submit_unlock_minutes": None,
        }
        has_header_meta = False
        current_subject = "General"

        questions: list[dict[str, Any]] = []
        current_q: dict[str, Any] | None = None
        current_opt: str | None = None
        active_passage_id: str | None = None
        active_passage_text: str | None = None
        active_passage_range: tuple[int, int] | None = None
        in_passage = False
        passage_lines: list[str] = []

        def _flush_passage() -> None:
            nonlocal in_passage, active_passage_text, active_passage_id
            if in_passage:
                active_passage_text = "\n".join(passage_lines).strip() or None
                active_passage_id = f"p_{uuid.uuid4().hex[:8]}" if active_passage_text else None
                in_passage = False

        def _flush_q() -> None:
            nonlocal current_q, current_opt
            if current_q is not None:
                questions.append(current_q)
            current_q = None
            current_opt = None

        def _restore_numbered_list_to_question() -> None:
            nonlocal current_opt
            if current_q is None or current_q["opt_style"] != "numeric":
                return
            numbered_items = [
                f"{idx}. {current_q['options'][label].strip()}"
                for idx, label in enumerate(OPTION_LETTERS, start=1)
                if current_q["options"].get(label, "").strip()
            ]
            if not numbered_items:
                return
            current_q["text"] = "\n".join(
                part for part in (current_q["text"], *numbered_items) if part
            )
            current_q["options"] = {}
            current_q["dup_opts"] = set()
            current_q["opt_style"] = None
            current_opt = None

        for rec in q_section_lines:
            raw_line = rec["text"]
            pnum = rec["page"]

            if current_q is None and not in_passage:
                if V1_HEADER_FORMAT_RE.match(raw_line):
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_TITLE_RE.match(raw_line):
                    gen_exam_meta["title"] = hm.group(1).strip()
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_EXAM_TYPE_RE.match(raw_line):
                    gen_exam_meta["type"] = _map_exam_type(hm.group(1))
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_TOTAL_RE.match(raw_line):
                    gen_exam_meta["total_questions"] = int(hm.group(1))
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_MARKS_RE.match(raw_line):
                    gen_exam_meta["marks_correct"] = float(hm.group(1))
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_NEG_RE.match(raw_line):
                    gen_exam_meta["marks_negative"] = float(hm.group(1))
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue
                if hm := V1_HEADER_SUBMIT_UNLOCK_RE.match(raw_line):
                    gen_exam_meta["submit_unlock_minutes"] = max(0, int(hm.group(1)))
                    has_header_meta = True
                    rec["_assigned"] = "header_footer"
                    continue

            if sm := V1_SECTION_RE.match(raw_line):
                _flush_passage()
                _flush_q()
                current_subject = sm.group(1).strip() or "General"
                rec["_assigned"] = "header_footer"
                continue

            line, line_fmt_issues = _extract_format_issues(raw_line)
            if not line:
                if line_fmt_issues:
                    rec["_assigned"] = "header_footer"
                    if current_q is not None:
                        current_q["format_issues"].extend(line_fmt_issues)
                continue

            # B4: Strict PASSAGE_HEADER_RE
            if pm := PASSAGE_HEADER_RE.match(line):
                _flush_q()
                rec["_assigned"] = "question"
                in_passage = True
                passage_lines = []
                active_passage_range = None
                if rm := PASSAGE_RANGE_RE.search(line):
                    active_passage_range = (int(rm.group(1)), int(rm.group(2)))
                rest = (pm.group(1) or "").strip()
                if rest:
                    passage_lines.append(rest)
                continue

            # Question start check (check BEFORE numeric option if current_q uses alpha options -> B5)
            qm = QUESTION_START_RE.match(line)
            num_opt_m = NUM_OPT_LINE_RE.match(line)
            alpha_opt_m = ALPHA_OPT_LINE_RE.match(line)

            if alpha_opt_m and current_q is not None:
                cand_alpha_lbl = (alpha_opt_m.group(1) or alpha_opt_m.group(2)).upper()
                if not _is_plausible_alpha_option(current_q, cand_alpha_lbl, line):
                    alpha_opt_m = None

            # Reject bare numbered stem lists ("1. Juncture", "2. Justice") inside a Q-prefixed paper
            is_new_question = False
            if qm and not alpha_opt_m:
                explicit_q_prefix = bool(qm.group(1) or qm.group(2) or qm.group(3))
                if not (prefer_q_prefix and current_q is not None and not explicit_q_prefix):
                    is_new_question = True

            # B5: Disambiguate "2. ..." between numeric option vs new question
            treat_as_num_opt = False
            if num_opt_m and current_q is not None:
                raw_n = num_opt_m.group(1) or num_opt_m.group(2)
                cand_label = _num_to_letter(raw_n)
                if current_q["opt_style"] == "numeric":
                    if (
                        is_new_question
                        and len(current_q["options"]) >= 2
                        and cand_label in current_q["options"]
                        and int(raw_n) == current_q["number"] + 1
                    ):
                        treat_as_num_opt = False
                    else:
                        treat_as_num_opt = True
                elif prefer_q_prefix and not is_new_question:
                    treat_as_num_opt = False
                elif current_q["opt_style"] is None and not qm:
                    treat_as_num_opt = True
                elif current_q["opt_style"] is None and raw_n == "1" and not current_q["options"]:
                    treat_as_num_opt = True

            if is_new_question and not treat_as_num_opt:
                _flush_passage()
                _flush_q()
                rec["_assigned"] = "question"
                q_num_str = next((g for g in qm.groups()[:5] if g is not None), None)
                q_num = int(q_num_str) if q_num_str else (len(questions) + 1)
                raw_q_rest = (qm.group(6) or "").strip()

                q_topic = "General"
                q_diff = None
                q_explicit_type = None
                q_mc = None
                q_mn = None
                for tm in V1_TAG_RE.finditer(raw_q_rest):
                    tk = tm.group(1).lower()
                    tv = tm.group(2).strip()
                    if tk == "topic" and tv:
                        q_topic = tv
                    elif tk == "difficulty" and tv.title() in {"Easy", "Medium", "Hard"}:
                        q_diff = tv.title()
                    elif tk == "type":
                        q_explicit_type = V1_TYPE_ALIAS_MAP.get(tv.lower().replace("-", "_").replace(" ", "_"))
                    elif tk == "marks":
                        try:
                            val_m = float(tv)
                            if val_m >= 0:
                                q_mc = val_m
                        except ValueError:
                            pass
                    elif tk == "negative":
                        try:
                            val_n = float(tv)
                            if val_n >= 0:
                                q_mn = val_n
                        except ValueError:
                            pass
                q_text = V1_TAG_RE.sub("", raw_q_rest).strip()

                p_txt = None
                p_id = None
                if active_passage_text:
                    if active_passage_range is None or (
                        active_passage_range[0] <= q_num <= active_passage_range[1]
                    ):
                        p_txt = active_passage_text
                        p_id = active_passage_id

                current_q = {
                    "number": q_num,
                    "subject": current_subject,
                    "topic": q_topic,
                    "difficulty": q_diff,
                    "explicit_type": q_explicit_type,
                    "marks_correct": q_mc,
                    "marks_negative": q_mn,
                    "text": q_text,
                    "options": {},
                    "dup_opts": set(),
                    "opt_style": None,
                    "format_issues": list(line_fmt_issues),
                    "passage": p_txt,
                    "passage_id": p_id,
                    "page_number": pnum,
                    "recs": [rec],
                    "garbled": pnum in garbled_pages,
                }
                current_opt = None
                continue

            if in_passage:
                rec["_assigned"] = "question"
                passage_lines.append(line)
                continue

            if current_q is not None:
                rec["_assigned"] = "question"
                current_q["recs"].append(rec)
                if line_fmt_issues:
                    current_q["format_issues"].extend(line_fmt_issues)
                if (
                    alpha_opt_m
                    and current_q["opt_style"] == "numeric"
                    and (alpha_opt_m.group(1) or alpha_opt_m.group(2)).upper() == "A"
                ):
                    _restore_numbered_list_to_question()
                # Check inline options first
                inline = _split_inline_options(line, expected_style=current_q["opt_style"])
                if inline and any(
                    _is_plausible_alpha_option(current_q, lbl, line) if st == "alpha" else True
                    for st, lbl, _ in inline
                ):
                    for style, label, val in inline:
                        if style == "alpha" and not _is_plausible_alpha_option(current_q, label, line):
                            continue
                        if current_q["opt_style"] is None:
                            current_q["opt_style"] = style
                        if label in current_q["options"]:
                            current_q["dup_opts"].add(label)
                        current_q["options"][label] = val
                        current_opt = label
                    continue

                if alpha_opt_m and current_q["opt_style"] != "numeric":
                    current_q["opt_style"] = "alpha"
                    label = (alpha_opt_m.group(1) or alpha_opt_m.group(2)).upper()
                    if label in current_q["options"]:
                        current_q["dup_opts"].add(label)
                    current_q["options"][label] = (alpha_opt_m.group(3) or "").strip()
                    current_opt = label
                    continue

                if treat_as_num_opt and num_opt_m:
                    current_q["opt_style"] = "numeric"
                    label = _num_to_letter(num_opt_m.group(1) or num_opt_m.group(2))
                    if label in current_q["options"]:
                        current_q["dup_opts"].add(label)
                    current_q["options"][label] = (num_opt_m.group(3) or "").strip()
                    current_opt = label
                    continue

                if current_opt is not None:
                    prev = current_q["options"].get(current_opt, "")
                    current_q["options"][current_opt] = _join_line_text(prev, line)
                else:
                    prev = current_q["text"]
                    current_q["text"] = _join_line_text(prev, line)

        _flush_passage()
        _flush_q()

        # Table extraction ONLY on pages with ruling lines
        table_pages: list[int] = []
        for idx, page in enumerate(doc):
            if _page_has_ruling_lines(page):
                table_pages.append(idx + 1)
        if table_pages:
            try:
                with pdfplumber.open(str(doc.name)) as pdoc:
                    for pnum in table_pages:
                        if 1 <= pnum <= len(pdoc.pages):
                            _ = pdoc.pages[pnum - 1].extract_tables()
            except Exception:
                pass

        num_counts = Counter(q["number"] for q in questions)
        seen_stems: dict[str, int] = {}
        out_questions: list[QuestionDict] = []
        for q in questions:
            pnum = q["page_number"]
            page_obj = doc[pnum - 1]
            q_text_clean, stem_issues = _extract_format_issues(q["text"])
            q["text"] = q_text_clean
            if stem_issues:
                q.setdefault("format_issues", []).extend(stem_issues)
            for ok in list(q["options"].keys()):
                ok_clean, ok_issues = _extract_format_issues(q["options"][ok])
                q["options"][ok] = ok_clean
                if ok_issues:
                    q.setdefault("format_issues", []).extend(ok_issues)
            opts, opt_warnings, opt_issue = _normalize_option_dict(q["options"], q.get("dup_opts"))
            warnings: list[str] = []
            is_snap = False
            image_path: str | None = None

            # Attach nearby diagram on same page
            page_diags = diagrams_by_page.get(pnum, [])
            if page_diags and q["recs"]:
                qy0 = min(r["y0"] for r in q["recs"]) - 25.0
                qy1 = max(r["y1"] for r in q["recs"]) + 25.0
                for d in page_diags:
                    if not (d["y1"] < qy0 or d["y0"] > qy1):
                        image_path = d["rel_path"]
                        break

            # Garbled text auto-snapshot with warning
            if q["garbled"] or is_garbled_text(q["text"]):
                is_snap = True
                warnings.append("Garbled or unreadable font encoding detected; captured visual snapshot.")
                image_path = self._render_question_bbox_snapshot(page_obj, q["recs"], q["number"], pnum)

            qtype = q.get("explicit_type") or _detect_question_type(q["text"], opts, bool(q["passage"]))
            raw_ans = embedded_key.get(q["number"]) or (embedded_sols[q["number"]][0] if q["number"] in embedded_sols else None)
            if qtype == "single_correct" and not opts and raw_ans:
                if not re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", raw_ans.strip()):
                    qtype = "tita"
            if qtype == "true_false" and len(opts) < 2 and not is_snap:
                opts = {"A": "True", "B": "False"}
                opt_warnings, opt_issue = [], False

            conf = 1.0
            if is_snap:
                conf = 0.5
            elif qtype in CHOICE_QTYPES and opt_issue:
                conf = 0.55
                warnings.extend(opt_warnings)
                if not image_path:
                    image_path = self._render_question_bbox_snapshot(page_obj, q["recs"], q["number"], pnum)

            for fi in q.get("format_issues") or []:
                if fi not in warnings:
                    warnings.append(fi)
                conf = min(conf, 0.55 if any(k in fi.lower() for k in ("missing", "obscured", "truncated", "duplicate")) else 0.65)

            stem_fp = re.sub(r"\W+", "", q["text"].lower())
            if len(stem_fp) >= 24:
                if stem_fp in seen_stems:
                    warnings.append(f"Possible duplicate of Q{seen_stems[stem_fp]} (matching question text).")
                    conf = min(conf, 0.55)
                else:
                    seen_stems[stem_fp] = q["number"]

            if num_counts.get(q["number"], 0) > 1:
                dup_msg = f"Duplicate question number Q{q['number']} in source PDF."
                if dup_msg not in warnings:
                    warnings.append(dup_msg)
                conf = min(conf, 0.6)

            opt_style = "numeric" if q.get("opt_style") == "numeric" else "alpha"
            typed_meta = {
                "answer_kind": "text",
                "accepted_answers": [],
                "abs_tol": 0.0,
                "rel_tol": 0.0,
                "blank_count": 1,
            }
            if qtype not in CHOICE_QTYPES:
                typed_meta = _build_typed_metadata(qtype, q["text"], raw_ans)
                norm_ans = typed_meta["correct_option"]
            else:
                norm_ans = _normalize_parsed_answer(
                    raw_ans,
                    qtype,
                    opts,
                    had_numeric_labels=(opt_style == "numeric"),
                )

            explanation = embedded_sols[q["number"]][1] if q["number"] in embedded_sols else ""
            out_questions.append(
                {
                    "number": q["number"],
                    "source_number": q["number"],
                    "position": len(out_questions) + 1,
                    "question_type": qtype,
                    "text": q["text"],
                    "options": opts if qtype in CHOICE_QTYPES else {},
                    "option_label_style": opt_style,
                    "correct_option": norm_ans,
                    "answer_source": "pdf_unverified" if norm_ans else "manual",
                    **typed_meta,
                    "marks_correct": q.get("marks_correct"),
                    "marks_negative": q.get("marks_negative"),
                    "explanation": explanation,
                    "subject": q.get("subject", "General"),
                    "topic": q.get("topic", "General"),
                    "difficulty": q.get("difficulty"),
                    "passage": q["passage"],
                    "passage_id": q["passage_id"],
                    "confidence": conf,
                    "image_path": image_path,
                    "page_image_path": page_images[pnum - 1] if 1 <= pnum <= len(page_images) else None,
                    "page_thumb_path": page_thumbs[pnum - 1] if 1 <= pnum <= len(page_thumbs) else None,
                    "is_snapshot": is_snap,
                    "page_number": pnum,
                    "low_confidence": conf < 0.7,
                    "warnings": warnings,
                    "parse_warnings": warnings,
                }
            )

        # Fallback for scanned image-only pages (whole document OR individual image-only pages inside a mixed PDF)
        pages_with_questions = {int(oq["page_number"]) for oq in out_questions if oq.get("page_number")}
        pages_with_key_or_sol = {int(r.get("page") or 1) for r in (key_rec_buf + sol_rec_buf)}
        if len(doc) > 0:
            for idx, page in enumerate(doc):
                pnum = idx + 1
                is_whole_fallback = len(out_questions) == 0
                is_mixed_scanned = (
                    not is_whole_fallback
                    and pnum not in pages_with_questions
                    and pnum not in pages_with_key_or_sol
                    and len(pages_lines[idx] if idx < len(pages_lines) else []) == 0
                    and len(page.get_images(full=True)) > 0
                )
                if is_whole_fallback or is_mixed_scanned:
                    snap_path = self._render_question_bbox_snapshot(page, [], pnum, pnum)
                    out_questions.append(
                        {
                            "number": (len(out_questions) + 1) if is_mixed_scanned else pnum,
                            "source_number": (len(out_questions) + 1) if is_mixed_scanned else pnum,
                            "position": len(out_questions) + 1,
                            "question_type": "single_correct",
                            "text": f"[Visual Snapshot — Page {pnum}]",
                            "options": {"A": "", "B": "", "C": "", "D": ""},
                            "option_label_style": "alpha",
                            "correct_option": None,
                            "answer_source": "manual",
                            "answer_kind": "text",
                            "accepted_answers": [],
                            "abs_tol": 0.0,
                            "rel_tol": 0.0,
                            "blank_count": 1,
                            "explanation": "",
                            "subject": "General",
                            "topic": "General",
                            "difficulty": None,
                            "passage": None,
                            "passage_id": None,
                            "confidence": 0.4,
                            "image_path": snap_path,
                            "page_image_path": page_images[idx] if idx < len(page_images) else None,
                            "page_thumb_path": page_thumbs[idx] if idx < len(page_thumbs) else None,
                            "is_snapshot": True,
                            "page_number": pnum,
                            "low_confidence": True,
                            "warnings": ["No extractable text found; captured visual snapshot."],
                            "parse_warnings": ["No extractable text found; captured visual snapshot."],
                        }
                    )

        # Answer-key alignment (Part 1): detect BY_NUMBER vs POSITIONAL vs ASK_USER safely
        for idx, oq in enumerate(out_questions):
            oq["position"] = idx + 1
            oq.setdefault("source_number", int(oq["number"]))
        alignment = build_alignment_preview(
            out_questions,
            key_entries,
            key_embedded_in_pdf=bool(key_entries),
        )
        eff_strat = alignment["strategy"]
        for oq, row in zip(out_questions, alignment["rows"]):
            oq["key_status"] = row["status"]
            oq["proposed_answer"] = row["proposed_answer"]
            if eff_strat in {"BY_NUMBER", "POSITIONAL"}:
                raw_aligned = row["proposed_answer"]
                if oq["question_type"] in CHOICE_QTYPES:
                    if row["status"] == "ok":
                        oq["correct_option"] = raw_aligned
                    elif row["status"] == "letter not in options" and oq["low_confidence"] and raw_aligned:
                        oq["correct_option"] = raw_aligned
                        oq["key_may_not_be_scoreable"] = True
                    else:
                        oq["correct_option"] = None
                else:
                    tmeta = _build_typed_metadata(oq["question_type"], oq["text"], raw_aligned)
                    oq.update(tmeta)
                oq["answer_source"] = "pdf_unverified" if oq["correct_option"] else "manual"
                if eff_strat == "POSITIONAL" and row.get("lookup_key_num") in embedded_sols:
                    oq["explanation"] = embedded_sols[row["lookup_key_num"]][1]
            else:
                oq["correct_option"] = None
                oq["answer_source"] = "manual"

        meta = {
            "format": "generic",
            "exam_meta": gen_exam_meta if has_header_meta else None,
            "validation_banner": None,
            "has_answer_key": bool(embedded_key),
            "has_solutions": bool(embedded_sols),
            "key_entries": key_entries,
            "key_alignment": alignment,
        }
        return out_questions, meta

    def parse(self, source: str | Path, max_pages: int = MAX_PDF_PAGES) -> list[QuestionDict]:
        """Parse a PDF into normalized QuestionDicts and populate self.last_metadata."""
        path = validate_pdf_file(source, max_pages=max_pages)
        doc = pymupdf.open(str(path))
        try:
            total_pages = len(doc)
            self._report(0, total_pages, "Rendering page previews...")
            page_images, page_thumbs = self._save_page_images(doc)
            diagrams_by_page = self._extract_page_diagrams(doc)

            raw_pages_lines: list[list[dict[str, Any]]] = []
            pages_lines: list[list[dict[str, Any]]] = []
            garbled_pages: set[int] = set()
            for idx, page in enumerate(doc):
                pnum = idx + 1
                self._report(pnum, total_pages, f"Extracting page {pnum} of {total_pages}...")
                recs, _col_mode, garbled, _used_ocr, raw_recs = self._extract_page_lines(page, pnum)
                if garbled:
                    garbled_pages.add(pnum)
                pages_lines.append(recs)
                raw_pages_lines.append(raw_recs)

            pages_lines = self._strip_repeated_headers_footers(pages_lines)
            full_text = "\n".join(r["text"] for page_recs in pages_lines for r in page_recs)

            if is_format_v1(full_text):
                flat = [r for page_recs in pages_lines for r in page_recs]
                questions, v1_meta = parse_format_v1_lines(flat)
                for q in questions:
                    pnum = int(q.get("page_number") or 1)
                    if 1 <= pnum <= len(page_images):
                        q["page_image_path"] = page_images[pnum - 1]
                        q["page_thumb_path"] = page_thumbs[pnum - 1]
                coverage, unassigned_blocks = _finalize_coverage_and_unassigned(raw_pages_lines, page_images)
                v1_entries = v1_meta.get("key_entries") or []
                alignment = build_alignment_preview(questions, v1_entries, key_embedded_in_pdf=bool(v1_entries))
                report = build_validation_report(questions)
                report["coverage"] = coverage
                cov_warnings: list[str] = []
                if coverage["below_threshold"]:
                    msg = f"Text coverage {coverage['overall_pct']}% (low pages: {coverage['low_coverage_pages'] or 'none'})."
                    cov_warnings.append(msg)
                self.last_metadata = {
                    **v1_meta,
                    "parser_version": PARSER_VERSION,
                    "page_count": total_pages,
                    "page_images": page_images,
                    "page_thumbs": page_thumbs,
                    "validation": report,
                    "coverage": coverage,
                    "unassigned_blocks": unassigned_blocks,
                    "key_alignment": alignment,
                    "warnings": cov_warnings,
                }
                return questions

            questions, gen_meta = self._parse_generic_lines(
                doc, pages_lines, garbled_pages, page_images, page_thumbs, diagrams_by_page
            )
            coverage, unassigned_blocks = _finalize_coverage_and_unassigned(raw_pages_lines, page_images)
            report = build_validation_report(questions)
            report["coverage"] = coverage
            cov_warnings = []
            if coverage["below_threshold"]:
                cov_warnings.append(
                    f"Low text coverage ({coverage['overall_pct']}%; check unassigned text blocks)."
                )
            gen_align = gen_meta.get("key_alignment") or {}
            if gen_align.get("needs_alignment"):
                cov_warnings.append(gen_align.get("summary") or "Answer key needs alignment check.")
            self.last_metadata = {
                **gen_meta,
                "parser_version": PARSER_VERSION,
                "page_count": total_pages,
                "page_images": page_images,
                "page_thumbs": page_thumbs,
                "validation": report,
                "coverage": coverage,
                "unassigned_blocks": unassigned_blocks,
                "warnings": cov_warnings,
            }
            return questions
        finally:
            doc.close()

    def parse_single_page(self, pdf_path: str | Path, page_number: int, mode: str = "1col") -> list[QuestionDict]:
        """Re-parse a single page of a PDF using explicit '1col', '2col', or 'ocr' mode."""
        path = validate_pdf_file(pdf_path)
        doc = pymupdf.open(str(path))
        try:
            if page_number < 1 or page_number > len(doc):
                raise ValueError(f"Page {page_number} is out of range (1..{len(doc)}).")
            page = doc[page_number - 1]
            pix = _safe_get_pixmap(page, dpi=115)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img_name = f"reparse_p{page_number}_{mode}.webp"
            img.save(str(self.job_dir / img_name), format="WEBP", quality=80)
            page_rel = f"{self.rel_prefix}/{img_name}"

            recs, _col, garbled, _ocr, _raw = self._extract_page_lines(page, page_number, force_mode=mode)
            garbled_set = {page_number} if garbled else set()
            questions, _meta = self._parse_generic_lines(
                doc, [recs], garbled_set, [page_rel], [page_rel], {}
            )
            for q in questions:
                q["page_image_path"] = page_rel
                q["page_thumb_path"] = page_rel
            return questions
        finally:
            doc.close()

    @staticmethod
    def parse_answer_key_entries_pdf(
        pdf_path: str | Path, expected_count: int | None = None
    ) -> list[dict[str, Any]]:
        """Parse an Answer Key PDF into ordered entries preserving order and gaps."""
        path = validate_pdf_file(pdf_path)
        doc = pymupdf.open(str(path))
        full_lines: list[str] = []
        try:
            for page in doc:
                txt = normalize_text(page.get_text("text") or "")
                if len(txt.strip()) < 20 and _ocr_available():
                    try:
                        pix = _safe_get_pixmap(page, dpi=220)
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        ocr_txt = normalize_text(pytesseract.image_to_string(img) or "")
                        if len(ocr_txt.strip()) > len(txt.strip()):
                            txt = ocr_txt
                    except Exception:
                        pass
                full_lines.extend(txt.splitlines())
        finally:
            doc.close()

        in_v1_key = False
        v1_key_lines: list[str] = []
        for ln in full_lines:
            if V1_KEY_MARKER_RE.match(ln):
                in_v1_key = True
                continue
            if V1_SOL_MARKER_RE.match(ln):
                break
            if in_v1_key:
                v1_key_lines.append(ln)

        target_lines = v1_key_lines if v1_key_lines else full_lines
        entries = parse_key_entries(target_lines)

        if expected_count and expected_count > 0:
            coverage = len(entries) / expected_count
            if coverage < 0.5:
                raise ValueError(
                    f"Answer key coverage too low ({len(entries)}/{expected_count} questions, < 50%). "
                    "Please check the file format."
                )
        return entries

    @staticmethod
    def parse_answer_key_pdf(pdf_path: str | Path, expected_count: int | None = None) -> dict[int, str]:
        """Parse an Answer Key PDF into a dictionary mapping key_num -> answer."""
        return entries_to_map(PdfImporter.parse_answer_key_entries_pdf(pdf_path, expected_count=expected_count))

    @staticmethod
    def parse_solutions_pdf(
        pdf_path: str | Path, upload_dir: str | Path | None = None, job_id: str | None = None, user_id: int | None = None
    ) -> dict[str, Any]:
        """Parse a Solutions PDF (supports Format V1 and B6 guarded solution splitting)."""
        path = validate_pdf_file(pdf_path)
        job = job_id or f"sol_{uuid.uuid4().hex[:10]}"
        rel_prefix = f"{user_id}/{job}" if user_id is not None else job
        job_dir = (Path(upload_dir) / rel_prefix) if upload_dir else None
        if job_dir:
            job_dir.mkdir(parents=True, exist_ok=True)

        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:
            raise ValueError("This Solutions PDF appears to be damaged or unreadable.") from exc

        all_lines: list[str] = []
        page_images: list[str] = []
        try:
            for page_idx, page in enumerate(doc):
                page_num = page_idx + 1
                if job_dir:
                    pix = _safe_get_pixmap(page, dpi=115)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    img_name = f"sol_page_{page_num}.webp"
                    img.save(str(job_dir / img_name), format="WEBP", quality=80)
                    page_images.append(f"{rel_prefix}/{img_name}")

                txt = normalize_text(page.get_text("text") or "")
                if len(txt.strip()) < 25 and _ocr_available():
                    try:
                        ocr_pix = _safe_get_pixmap(page, dpi=220)
                        img = Image.frombytes("RGB", [ocr_pix.width, ocr_pix.height], ocr_pix.samples)
                        ocr_txt = normalize_text(pytesseract.image_to_string(img) or "")
                        if len(ocr_txt.strip()) > len(txt.strip()):
                            txt = ocr_txt
                    except Exception:
                        pass
                all_lines.extend(txt.splitlines())
        finally:
            doc.close()

        # Check for Format V1 === SOLUTIONS ===
        sol_start_idx = next((i for i, ln in enumerate(all_lines) if V1_SOL_MARKER_RE.match(ln)), None)
        if sol_start_idx is not None:
            all_lines = all_lines[sol_start_idx + 1 :]

        # B6: Detect if document uses explicit S/Sol/Solution prefixes
        has_prefixed = any(SOLUTION_PREFIXED_RE.match(ln.strip()) or V1_SOL_LINE_RE.match(ln.strip()) for ln in all_lines)

        solutions: dict[int, str] = {}
        current_q: int | None = None

        for raw_line in all_lines:
            line = raw_line.strip()
            if not line or PAGE_NOISE_RE.match(line):
                continue

            if vm := V1_SOL_LINE_RE.match(line):
                current_q = int(vm.group(1))
                solutions[current_q] = (vm.group(3) or "").strip()
                continue

            if pm := SOLUTION_PREFIXED_RE.match(line):
                q_num = int(pm.group(1) or pm.group(2))
                current_q = q_num
                solutions[current_q] = (pm.group(3) or "").strip()
                continue

            # Bare "2. ..." only starts a new solution if document does NOT use S/Sol prefixes
            # AND number equals expected next (current_q + 1, or 1 if none yet)
            if not has_prefixed:
                if bm := SOLUTION_BARE_NUM_RE.match(line):
                    num = int(bm.group(1))
                    expected_next = (current_q + 1) if current_q is not None else 1
                    if num == expected_next:
                        current_q = num
                        solutions[current_q] = (bm.group(2) or "").strip()
                        continue

            if current_q is not None:
                prev = solutions.get(current_q, "")
                solutions[current_q] = f"{prev}\n{line}".strip() if prev else line

        return {"solutions": solutions, "page_images": page_images}
