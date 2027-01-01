"""5-Stage PDF Importer for ExamForge (PyMuPDF + pdfplumber + pytesseract + Snapshot Mode)."""

from __future__ import annotations

import logging
import math
import os
import re
import shutil
import uuid
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    import pymupdf

from models import compute_asset_key
from services.importers.base import BaseImporter, QuestionDict
from services.takeaways import extract_author_takeaway
from services.importers.core import (
    BRACE_ATTR_BLOCK_RE,
    CHOICE_QTYPES,
    MAX_PDF_PAGES,
    OPTION_LETTERS,
    PASSAGE_HEADER_RE,
    PASSAGE_RANGE_RE,
    V1_HEADER_EXAM_TYPE_RE,
    V1_HEADER_FORMAT_RE,
    V1_HEADER_MARKS_RE,
    V1_HEADER_NEG_RE,
    V1_HEADER_SUBMIT_UNLOCK_RE,
    V1_HEADER_TITLE_RE,
    V1_HEADER_TOTAL_RE,
    V1_KEY_MARKER_RE,
    V1_OPTION_RE,
    V1_QUESTION_RE,
    V1_SECTION_RE,
    V1_SOL_LINE_RE,
    V1_SOL_MARKER_RE,
    V1_TAG_RE,
    _apply_kv_tag,
    _parse_brace_attrs,
    build_validation_report,
    detect_content_format,
    extract_pyq_metadata,
    normalize_text,
    parse_v1_structured_lines,
    validate_user_upload_path,
)
from services.importers.pdf_stem import (
    attach_captions_to_diagrams,
    coalesce_code_records,
    extract_pdfplumber_tables_by_page,
    extract_underline_segments,
    find_referenced_figure_nums,
    inspect_span_line,
)
from services.importers.core import build_typed_metadata as _build_typed_metadata
from services.importers.core import detect_question_type as _detect_question_type
from services.importers.core import extract_format_issues as _extract_format_issues
from services.importers.core import is_plausible_alpha_option as _is_plausible_alpha_option
from services.importers.core import map_exam_type as _map_exam_type
from services.importers.core import normalize_option_dict as _normalize_option_dict
from services.importers.core import normalize_parsed_answer as _normalize_parsed_answer
from services.key_alignment import (
    build_alignment_preview,
    entries_to_map,
    parse_key_entries,
)

logger = logging.getLogger("examforge.pdf_importer")

PARSER_VERSION = "3.1"
MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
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

# Non-V1 generic PDF regexes (shared V1/V1.1/V1.2 patterns live in services/importers/core.py)

ALPHA_OPT_LINE_RE = re.compile(r"^\s*(?:-\s*)?(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).:])\s*(.*)$")
NUM_OPT_LINE_RE = re.compile(r"^\s*(?:\((10|[1-9])\)|(10|[1-9])\s*[).:])\s*(.*)$")
INLINE_ALPHA_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).])(?=\s|$)")
INLINE_NUM_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\((10|[1-9])\)|(10|[1-9])\s*[).])(?=\s|$)")

# B1: Only matched inside top/bottom 6% of page by y-coordinate
PAGE_NOISE_RE = re.compile(
    r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|[-–—]\s*\d+\s*[-–—]|\d+\s*/\s*\d+|\d{1,4})\s*$",
    re.IGNORECASE,
)

# Shared PASSAGE_HEADER_RE, PASSAGE_RANGE_RE imported from core.py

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
        import pytesseract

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


def _num_to_letter(label: str) -> str:
    mapping = {str(i + 1): OPTION_LETTERS[i] for i in range(10)}
    upper = label.strip().upper()
    return mapping.get(upper, upper)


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
    import pymupdf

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


def validate_pdf_file(pdf_path: str | Path, max_pages: int = MAX_PDF_PAGES) -> Path:
    import pymupdf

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
    from PIL import Image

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


def _split_inline_options(line: str, expected_style: str | None = None) -> list[tuple[str, str, str]]:
    """Split inline options on a line while refusing prose statements like 'Two statements (A) and (B)...'."""
    def _prefix_allows_inline(pos: int) -> bool:
        prefix = line[:pos].strip()
        if not prefix or prefix in {"-", "*", "•"}:
            return True
        if prefix.endswith(("?", ":")):
            return True
        return False

    def _looks_like_connector_only(items: list[tuple[str, str, str]]) -> bool:
        if len(items) == 2:
            vals = [v.strip().lower() for _, _, v in items]
            if any(v in {"and", "or", "&", "vs", "to", "with", ""} for v in vals):
                return True
        return False

    # Try standard 2-space / tab inline first
    alpha_matches = list(INLINE_ALPHA_OPT_RE.finditer(line))
    if len(alpha_matches) >= 2 and expected_style != "numeric" and _prefix_allows_inline(alpha_matches[0].start()):
        out: list[tuple[str, str, str]] = []
        for idx, m in enumerate(alpha_matches):
            label = (m.group(1) or m.group(2)).upper()
            start = m.end()
            end = alpha_matches[idx + 1].start() if idx + 1 < len(alpha_matches) else len(line)
            out.append(("alpha", label, line[start:end].strip()))
        if not _looks_like_connector_only(out):
            return out

    # Single-space ascending A -> B -> ... -> J (e.g. "A) 10 B) 20 C) 30 D) 40 E) 50")
    if expected_style != "numeric":
        single_re = re.compile(r"(?:^|\s)(?:\(([A-Ja-j])\)|([A-Ja-j])\s*[).])(?=\s+\S)")
        cand = list(single_re.finditer(line))
        if len(cand) >= 2 and _prefix_allows_inline(cand[0].start()):
            labels = [(m.group(1) or m.group(2)).upper() for m in cand]
            order = {ch: idx for idx, ch in enumerate(OPTION_LETTERS)}
            if all(order[labels[i]] < order[labels[i + 1]] for i in range(len(labels) - 1)) and labels[0] == "A":
                out = []
                for idx, m in enumerate(cand):
                    label = labels[idx]
                    start = m.end()
                    end = cand[idx + 1].start() if idx + 1 < len(cand) else len(line)
                    out.append(("alpha", label, line[start:end].strip()))
                if not _looks_like_connector_only(out):
                    return out

    num_matches = list(INLINE_NUM_OPT_RE.finditer(line))
    if len(num_matches) >= 2 and expected_style == "numeric" and _prefix_allows_inline(num_matches[0].start()):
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
    page: pymupdf.Page, min_size: float = 24.0, gap: float = 26.0
) -> list[pymupdf.Rect]:
    """Cluster nearby vector drawings into diagram bounding boxes, ignoring page borders/lines."""
    import pymupdf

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
        cluster_rects = [r]
        used[i] = True
        changed = True
        while changed:
            changed = False
            expanded = pymupdf.Rect(cur.x0 - gap, cur.y0 - gap, cur.x1 + gap, cur.y1 + gap)
            for j, other in enumerate(rects):
                if not used[j] and expanded.intersects(other):
                    cur.include_rect(other)
                    cluster_rects.append(other)
                    used[j] = True
                    changed = True
        # Ignore clusters built solely out of flat underline/blank horizontal strokes
        if cur.width >= min_size and cur.height >= min_size and any(cr.height > 2.8 for cr in cluster_rects):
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


def parse_format_v1_lines(
    line_records: list[dict[str, Any]],
) -> tuple[list[QuestionDict], dict[str, Any]]:
    """Parse Format V1/V1.1/V1.2 PDF lines via the shared structured parsing core."""
    return parse_v1_structured_lines(line_records, source="pdf")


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
        underline_segs = extract_underline_segments(page)
        page_words = [
            (float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4]))
            for w in (page.get_text("words") or [])
        ] if underline_segs else []
        blocks: list[dict[str, Any]] = []

        raw_blocks = [b for b in raw_dict.get("blocks", []) if b.get("type") == 0]
        mono_x0s = [
            float(s.get("bbox", (bx0,))[0])
            for b in raw_blocks
            for bx0 in [(b.get("bbox") or (0,))[0]]
            for ln in b.get("lines", [])
            for s in ln.get("spans", [])
            if (s.get("text") or "").strip()
            and ("mono" in str(s.get("font") or "").lower() or "cour" in str(s.get("font") or "").lower() or (int(s.get("flags") or 0) & 8))
        ]
        mono_col_left = min(mono_x0s) if mono_x0s else None

        for b in raw_blocks:
            bx0, by0, bx1, by1 = b.get("bbox", (0, 0, pw, ph))
            block_lines: list[dict[str, Any]] = []
            for ln in b.get("lines", []):
                lx0, ly0, lx1, ly1 = ln.get("bbox", (bx0, by0, bx1, by1))
                col_base = mono_col_left if (mono_col_left is not None and lx0 >= mono_col_left - 2 and lx0 < pw * 0.52) else bx0
                ln_words = [
                    w for w in page_words
                    if w[1] <= ly1 + 2.5 and w[3] >= ly0 - 2.5
                ] if page_words else None
                info = inspect_span_line(ln, col_left_x0=col_base, underline_segs=underline_segs, line_words=ln_words)
                if info["is_mono"]:
                    norm = info["text"]
                else:
                    norm = normalize_text(info["text"])
                if norm.strip():
                    block_lines.append(
                        {
                            "text": norm,
                            "x0": lx0,
                            "y0": ly0,
                            "x1": lx1,
                            "y1": ly1,
                            "_is_mono": bool(info["is_mono"]),
                            "has_script_math": bool(info["has_script_math"]),
                            "has_tall_math": bool(info["has_tall_math"]),
                        }
                    )
            if block_lines:
                blocks.append({"x0": bx0, "y0": by0, "x1": bx1, "x2": bx1, "y1": by1, "lines": block_lines})

        raw_joined = "\n".join(ln["text"] for b in blocks for ln in b["lines"])
        garbled = is_garbled_text(raw_joined)
        used_ocr = False

        if force_mode == "ocr" or (len(raw_joined.strip()) < 30 and _ocr_available()):
            try:
                import pytesseract
                from PIL import Image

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
                    "_is_mono": bool(ln.get("_is_mono")),
                    "has_script_math": bool(ln.get("has_script_math")),
                    "has_tall_math": bool(ln.get("has_tall_math")),
                    "_assigned": None,
                }
                raw_records.append(rec)
                # B1: Remove page numbers ONLY in top 6% or bottom 6% of the page
                in_margin = (ln["y0"] < ph * 0.06) or (ln["y1"] > ph * 0.94)
                if in_margin and PAGE_NOISE_RE.match(txt.strip()):
                    rec["_assigned"] = "header_footer"
                    continue
                lines_out.append(rec)
        lines_out = coalesce_code_records(lines_out)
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
        from PIL import Image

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
        import pymupdf
        from PIL import Image

        diagrams_by_page: dict[int, list[dict[str, Any]]] = {}
        for idx, page in enumerate(doc):
            pnum = idx + 1
            items: list[dict[str, Any]] = []

            # 1. Raster images on page (convert jpx/jb2/etc. to PNG; emit each unique placement rect)
            seen_xrefs: set[int] = set()
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    rects = page.get_image_rects(xref)
                    if not rects:
                        continue
                    valid_rects = [r for r in rects if r.width >= 20 and r.height >= 20]
                    if not valid_rects:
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
                        rel_p = f"{self.rel_prefix}/{out_name}"
                        akey = compute_asset_key(self.user_id, rel_p) if self.user_id else None
                        for r in valid_rects:
                            items.append(
                                {
                                    "rel_path": rel_p,
                                    "asset_key": akey,
                                    "y0": float(r.y0),
                                    "y1": float(r.y1),
                                    "x0": float(r.x0),
                                    "x1": float(r.x1),
                                    "kind": "raster",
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
                    rel_p = f"{self.rel_prefix}/{out_name}"
                    items.append(
                        {
                            "rel_path": rel_p,
                            "asset_key": compute_asset_key(self.user_id, rel_p) if self.user_id else None,
                            "y0": float(vrect.y0),
                            "y1": float(vrect.y1),
                            "x0": float(vrect.x0),
                            "x1": float(vrect.x1),
                            "kind": "vector",
                        }
                    )
                except Exception:
                    continue

            if items:
                diagrams_by_page[pnum] = items
        return diagrams_by_page

    @staticmethod
    def _match_stem_diagrams(
        q_num: int,
        q_text: str,
        qy0: float,
        qy1: float,
        next_qy0: float | None,
        page_diags: list[dict[str, Any]],
        opt_y_map: dict[str, tuple[float, float]] | None = None,
        opts: dict[str, str] | None = None,
    ) -> tuple[bool, str | None, list[dict[str, Any]]]:
        """Match nearby, captioned, or referenced page diagrams and option images cleanly for a question."""
        ref_figs = find_referenced_figure_nums(q_text)
        matched_ref = False
        first_image: str | None = None
        q_figures: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        hi_y = (next_qy0 - 4.0) if (next_qy0 is not None and next_qy0 > qy0) else (qy1 + 260.0)
        lo_y = qy0 - 12.0

        for d in page_diags:
            d_cy = (d["y0"] + d["y1"]) / 2.0
            if opt_y_map and opts is not None:
                matched_opt_keys = [
                    opt_k
                    for opt_k, (oy0, oy1) in opt_y_map.items()
                    if (oy0 - 4.0) <= d_cy <= (oy1 + 4.0) and opt_k in opts
                ]
                if (
                    len(matched_opt_keys) == 1
                    and (d["y1"] - d["y0"]) <= 95.0
                    and (d["x1"] - d["x0"]) <= 240.0
                    and not d.get("caption")
                ):
                    opt_k = matched_opt_keys[0]
                    akey = d.get("asset_key") or d["rel_path"]
                    if akey not in seen_keys:
                        seen_keys.add(akey)
                        q_figures.append({"asset_key": akey, "alt": f"Option {opt_k}", "caption": "", "scope": "option", "option_key": opt_k})
                    if f"fig:{akey}" not in opts[opt_k]:
                        opts[opt_k] = f"{opts[opt_k]} ![Option {opt_k}](fig:{akey})".strip()
                    continue

            fnum = d.get("figure_num")
            is_ref_hit = bool(ref_figs and fnum in ref_figs)
            is_y_hit = bool(qy1 >= qy0 and not (d["y1"] < lo_y or d["y0"] > hi_y))
            if is_ref_hit or is_y_hit:
                if is_ref_hit:
                    matched_ref = True
                if not first_image:
                    first_image = d["rel_path"]
                akey = d.get("asset_key") or d["rel_path"]
                if akey not in seen_keys:
                    seen_keys.add(akey)
                    q_figures.append({
                        "asset_key": akey,
                        "alt": d.get("alt") or f"Figure for Q{q_num}",
                        "caption": d.get("caption") or "",
                        "scope": "stem",
                    })
        return matched_ref, first_image, q_figures

    def _render_question_bbox_snapshot(
        self, page: pymupdf.Page, q_recs: list[dict[str, Any]], q_num: int, page_num: int
    ) -> str:
        """Render a 200 DPI crop of the question's own column-aware bounding box (never whole page)."""
        import pymupdf
        from PIL import Image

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
                    cur_sans = (sm.group(2) or "").strip()
                    rest_s = ((sm.group(3) if sm.group(2) is not None else sm.group(4)) or "").strip()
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

            # Reject bare numbered stem lists ("1. Juncture", "(1) ...", "2. ...") inside an open stem before options
            is_new_question = False
            if qm and not alpha_opt_m:
                explicit_q_prefix = bool(qm.group(1) or qm.group(2) or qm.group(3))
                cand_qnum_str = next((g for g in qm.groups()[:5] if g is not None), None)
                cand_qnum = int(cand_qnum_str) if cand_qnum_str else 0
                is_quarter_label = bool(
                    current_q is not None
                    and not current_q["options"]
                    and cand_qnum < current_q["number"]
                    and cand_qnum <= 4
                    and re.match(r"^\s*Q\d{1,2}\s*:", line, re.IGNORECASE)
                    and re.search(r"\bQ[1-3]\s*:", current_q.get("text") or "", re.IGNORECASE)
                )
                is_inner_stem_num = bool(
                    not explicit_q_prefix
                    and current_q is not None
                    and not current_q["options"]
                    and (
                        cand_qnum <= current_q["number"]
                        or bool(re.search(r"(?:^|\n)\s*(?:1\.|\(1\))\s+", current_q.get("text") or ""))
                    )
                )
                if not is_quarter_label and not is_inner_stem_num and not (prefer_q_prefix and current_q is not None and not explicit_q_prefix):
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

                meta_pdf: dict[str, Any] = {
                    "topic": "General",
                    "topic_path": None,
                    "tags": [],
                    "year": None,
                    "source": None,
                    "word_min": None,
                    "word_max": None,
                    "answer_kind": None,
                    "explicit_format": None,
                    "difficulty": None,
                    "explicit_type": None,
                    "marks_correct": None,
                    "marks_negative": None,
                }
                u11_ref, u12_ref, t_errs = [False], [False], []
                for tm in V1_TAG_RE.finditer(raw_q_rest):
                    _apply_kv_tag(meta_pdf, tm.group(1), tm.group(2), q_num, t_errs, u11_ref, u12_ref)
                q_text = V1_TAG_RE.sub("", raw_q_rest).strip()
                q_text = _parse_brace_attrs(q_text, meta_pdf, q_num, t_errs, u11_ref, u12_ref)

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
                    "topic": meta_pdf["topic"],
                    "topic_path": meta_pdf["topic_path"],
                    "tags": meta_pdf["tags"],
                    "year": meta_pdf["year"],
                    "source": meta_pdf["source"],
                    "word_min": meta_pdf["word_min"],
                    "word_max": meta_pdf["word_max"],
                    "answer_kind": meta_pdf["answer_kind"],
                    "explicit_format": meta_pdf["explicit_format"],
                    "difficulty": meta_pdf["difficulty"],
                    "explicit_type": meta_pdf["explicit_type"],
                    "marks_correct": meta_pdf["marks_correct"],
                    "marks_negative": meta_pdf["marks_negative"],
                    "text": q_text,
                    "options": {},
                    "opt_raw_lines": [],
                    "opt_has_lower": False,
                    "option_y": {},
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
                if not current_opt and (BRACE_ATTR_BLOCK_RE.search(line) or V1_TAG_RE.search(line)):
                    u11_c, u12_c, t_errs_c = [False], [False], []
                    for tm in V1_TAG_RE.finditer(line):
                        _apply_kv_tag(current_q, tm.group(1), tm.group(2), current_q["number"], t_errs_c, u11_c, u12_c)
                    line = V1_TAG_RE.sub("", line).strip()
                    line = _parse_brace_attrs(line, current_q, current_q["number"], t_errs_c, u11_c, u12_c)
                    if not line:
                        continue
                # Check inline options first
                inline = _split_inline_options(line, expected_style=current_q["opt_style"])
                if inline and any(
                    _is_plausible_alpha_option(current_q, lbl, line) if st == "alpha" else True
                    for st, lbl, _ in inline
                ):
                    first_st, first_lbl, first_val = inline[0]
                    if (
                        first_st == "alpha"
                        and first_lbl in current_q["options"]
                        and len(current_q["options"]) >= 2
                        and current_q.get("opt_raw_lines")
                        and (
                            current_q.get("opt_has_lower")
                            or (
                                first_lbl == "A"
                                and re.match(
                                    r"^(?:[a-j]\s*$|\([a-j]\)\s*$|\([A-J]\)|"
                                    r"(?:statement|option|sentence|part|conclusion|assumption)s?\s+\(?[a-jA-J0-9]\)?|"
                                    r"(?:only|both|neither|either)\b|none\b|"
                                    r"\(?[A-Ja-j]\)?\s*(?:,|&|and|or|/|followed\s+by)\s*\(?[A-Ja-j]\)?)",
                                    first_val,
                                    re.IGNORECASE,
                                )
                            )
                        )
                    ):
                        demoted = "\n".join(current_q["opt_raw_lines"]).strip()
                        if demoted:
                            current_q["text"] = _join_line_text(current_q["text"], demoted)
                        current_q["options"] = {}
                        current_q["opt_raw_lines"] = []
                        current_q["opt_has_lower"] = False
                        current_q["option_y"] = {}
                        current_q["dup_opts"] = set()
                        current_opt = None
                    for style, label, val in inline:
                        if style == "alpha" and not _is_plausible_alpha_option(current_q, label, line):
                            continue
                        if current_q["opt_style"] is None:
                            current_q["opt_style"] = style
                        if label in current_q["options"]:
                            current_q["dup_opts"].add(label)
                        current_q["options"][label] = val
                        current_q["option_y"][label] = (float(rec.get("y0") or 0.0), float(rec.get("y1") or 0.0))
                        current_opt = label
                    current_q.setdefault("opt_raw_lines", []).append(line)
                    continue

                if alpha_opt_m and current_q["opt_style"] != "numeric":
                    current_q["opt_style"] = "alpha"
                    raw_alpha_lbl = alpha_opt_m.group(1) or alpha_opt_m.group(2)
                    is_lower_opt = bool(raw_alpha_lbl and raw_alpha_lbl.islower())
                    label = raw_alpha_lbl.upper()
                    opt_val = (alpha_opt_m.group(3) or "").strip()
                    if label in current_q["options"] and len(current_q["options"]) >= 2 and current_q.get("opt_raw_lines"):
                        should_demote = False
                        if current_q.get("opt_has_lower") and not is_lower_opt:
                            should_demote = True
                        elif not is_lower_opt and label == "A" and re.match(
                            r"^(?:[a-j]\s*$|\([a-j]\)\s*$|\([A-J]\)|"
                            r"(?:statement|option|sentence|part|conclusion|assumption)s?\s+\(?[a-jA-J0-9]\)?|"
                            r"(?:only|both|neither|either)\b|none\b|"
                            r"\(?[A-Ja-j]\)?\s*(?:,|&|and|or|/|followed\s+by)\s*\(?[A-Ja-j]\)?)",
                            opt_val,
                            re.IGNORECASE,
                        ):
                            should_demote = True
                        if should_demote:
                            demoted = "\n".join(current_q["opt_raw_lines"]).strip()
                            if demoted:
                                current_q["text"] = _join_line_text(current_q["text"], demoted)
                            current_q["options"] = {}
                            current_q["opt_raw_lines"] = []
                            current_q["opt_has_lower"] = False
                            current_q["option_y"] = {}
                            current_q["dup_opts"] = set()
                            current_opt = None
                    if label in current_q["options"]:
                        current_q["dup_opts"].add(label)
                    current_q["options"][label] = opt_val
                    current_q.setdefault("opt_raw_lines", []).append(line)
                    if is_lower_opt:
                        current_q["opt_has_lower"] = True
                    current_q["option_y"][label] = (float(rec.get("y0") or 0.0), float(rec.get("y1") or 0.0))
                    current_opt = label
                    continue

                if treat_as_num_opt and num_opt_m:
                    current_q["opt_style"] = "numeric"
                    label = _num_to_letter(num_opt_m.group(1) or num_opt_m.group(2))
                    if label in current_q["options"]:
                        current_q["dup_opts"].add(label)
                    current_q["options"][label] = (num_opt_m.group(3) or "").strip()
                    current_q["option_y"][label] = (float(rec.get("y0") or 0.0), float(rec.get("y1") or 0.0))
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
        tables_by_page = extract_pdfplumber_tables_by_page(str(doc.name), table_pages) if table_pages else {}

        # Attach diagram captions per page
        for p_idx, pg_recs in enumerate(pages_lines):
            p_num_c = p_idx + 1
            if p_num_c in diagrams_by_page:
                attach_captions_to_diagrams(diagrams_by_page[p_num_c], pg_recs)

        num_counts = Counter(q["number"] for q in questions)
        seen_stems: dict[str, int] = {}
        groups_by_id: dict[str, dict[str, Any]] = {}
        out_questions: list[QuestionDict] = []
        for idx_raw_q, q in enumerate(questions):
            pnum = q["page_number"]
            page_obj = doc[pnum - 1]
            q_text_clean, stem_issues = _extract_format_issues(q["text"])
            q_text_clean, ext_yr, ext_src = extract_pyq_metadata(q_text_clean, q.get("year"), q.get("source"))
            q["year"] = ext_yr
            q["source"] = ext_src
            q["text"] = q_text_clean
            if stem_issues:
                q.setdefault("format_issues", []).extend(stem_issues)
            ok_list = list(q["options"].keys())
            for idx_ok, ok in enumerate(ok_list):
                ok_clean, ok_issues = _extract_format_issues(q["options"][ok])
                if idx_ok == len(ok_list) - 1:
                    ok_clean, opt_yr, opt_src = extract_pyq_metadata(ok_clean, q.get("year"), q.get("source"))
                    q["year"] = opt_yr
                    q["source"] = opt_src
                q["options"][ok] = ok_clean
                if ok_issues:
                    q.setdefault("format_issues", []).extend(ok_issues)
            opts, opt_warnings, opt_issue = _normalize_option_dict(q["options"], q.get("dup_opts"))
            warnings: list[str] = []
            q_figures: list[dict[str, Any]] = []
            is_snap = False
            image_path: str | None = None
            conf = 1.0

            qy0 = min(r["y0"] for r in q["recs"]) if q["recs"] else 0.0
            qy1 = max(r["y1"] for r in q["recs"]) if q["recs"] else 0.0

            # Attach tables overlapping question vertical range cleanly as GFM Markdown
            for tbl in tables_by_page.get(pnum, []):
                if not (tbl["y1"] < qy0 - 20.0 or tbl["y0"] > qy1 + 20.0):
                    if tbl["markdown"] and tbl["markdown"] not in q["text"]:
                        q["text"] = f"{q['text']}\n\n{tbl['markdown']}".strip()
                    if tbl.get("uncertain"):
                        conf = min(conf, 0.60)
                        warnings.append("Table structure uncertain; verify cropped table image.")
                        if not image_path:
                            import pymupdf

                            trect = pymupdf.Rect(max(0.0, tbl["x0"] - 4), max(0.0, tbl["y0"] - 4), tbl["x1"] + 4, tbl["y1"] + 4)
                            pix = _safe_get_pixmap(page_obj, dpi=200, clip=trect)
                            tname = f"tbl_p{pnum}_q{q['number']}.png"
                            pix.save(str(self.job_dir / tname))
                            image_path = f"{self.rel_prefix}/{tname}"

            # Link captioned & nearby diagrams + per-option images
            page_diags = diagrams_by_page.get(pnum, [])
            opt_y_map = q.get("option_y") or {}
            ref_figs = find_referenced_figure_nums(q["text"])
            next_qy0 = next(
                (min(r["y0"] for r in nq["recs"]) for nq in questions[idx_raw_q + 1:] if nq["page_number"] == pnum and nq.get("recs")),
                None,
            )
            matched_ref, diag_img, diag_figs = self._match_stem_diagrams(
                q["number"], q["text"], qy0, qy1, next_qy0, page_diags, opt_y_map=opt_y_map, opts=opts,
            )
            if diag_img and not image_path:
                image_path = diag_img
            q_figures.extend(diag_figs)

            if ref_figs and not matched_ref and not page_diags:
                conf = min(conf, 0.60)
                warnings.append(f"Referenced Figure {', '.join(str(x) for x in ref_figs[:3])} could not be matched automatically.")

            # Garbled or complex tall fraction/matrix math auto-crop (200 DPI)
            if q["garbled"] or is_garbled_text(q["text"]):
                is_snap = True
                warnings.append("Garbled or unreadable font encoding detected; captured visual snapshot.")
                image_path = self._render_question_bbox_snapshot(page_obj, q["recs"], q["number"], pnum)
            elif any(r.get("has_tall_math") for r in q["recs"]) and not image_path:
                image_path = self._render_question_bbox_snapshot(page_obj, q["recs"], q["number"], pnum)
                warnings.append("Complex formula layout captured as reference crop.")

            qtype = q.get("explicit_type") or _detect_question_type(q["text"], opts, bool(q["passage"]))
            raw_ans = embedded_key.get(q["number"]) or (embedded_sols[q["number"]][0] if q["number"] in embedded_sols else None)
            if qtype == "single_correct" and not opts and raw_ans:
                if not re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", raw_ans.strip()):
                    qtype = "tita"
            if qtype == "true_false" and len(opts) < 2 and not is_snap:
                opts = {"A": "True", "B": "False"}
                opt_warnings, opt_issue = [], False

            if is_snap:
                conf = min(conf, 0.5)
            elif qtype in CHOICE_QTYPES and opt_issue:
                conf = min(conf, 0.55)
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
            if q["passage_id"] and q["passage"] and q["passage_id"] not in groups_by_id:
                groups_by_id[q["passage_id"]] = {
                    "group_id": q["passage_id"],
                    "title": "",
                    "content": q["passage"],
                    "content_format": detect_content_format([q["passage"]], source="pdf"),
                    "figures": [],
                }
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
                    "takeaway": extract_author_takeaway(explanation),
                    "subject": q.get("subject", "General"),
                    "topic": q.get("topic", "General"),
                    "topic_path": q.get("topic_path"),
                    "tags": q.get("tags") or [],
                    "year": q.get("year"),
                    "source": q.get("source"),
                    "content_format": detect_content_format([q["text"], explanation, *opts.values()], source="pdf", explicit_format=q.get("explicit_format")),
                    "model_answer": "",
                    "rubric": [],
                    "word_min": q.get("word_min"),
                    "word_max": q.get("word_max"),
                    "figures": q_figures,
                    "group_id": q["passage_id"],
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
                    oq["takeaway"] = extract_author_takeaway(oq["explanation"])
            else:
                oq["correct_option"] = None
                oq["answer_source"] = "manual"

        meta = {
            "format": "generic",
            "exam_meta": gen_exam_meta if has_header_meta else None,
            "groups": list(groups_by_id.values()),
            "validation_banner": None,
            "has_answer_key": bool(embedded_key),
            "has_solutions": bool(embedded_sols),
            "key_entries": key_entries,
            "key_alignment": alignment,
        }
        return out_questions, meta

    def parse(self, source: str | Path, max_pages: int = MAX_PDF_PAGES) -> list[QuestionDict]:
        """Parse a PDF into normalized QuestionDicts and populate self.last_metadata."""
        import pymupdf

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
                for p_num_c, pg_recs in enumerate(pages_lines, start=1):
                    if p_num_c in diagrams_by_page:
                        attach_captions_to_diagrams(diagrams_by_page[p_num_c], pg_recs)
                q_bounds = v1_meta.pop("question_bounds", None) or []
                for idx_q, q in enumerate(questions):
                    pnum = int(q.get("page_number") or 1)
                    if 1 <= pnum <= len(page_images):
                        q["page_image_path"] = page_images[pnum - 1]
                        q["page_thumb_path"] = page_thumbs[pnum - 1]
                    page_diags = diagrams_by_page.get(pnum, [])
                    if page_diags and not q.get("image_path"):
                        b = q_bounds[idx_q] if idx_q < len(q_bounds) else {"y0": 0.0, "y1": 0.0}
                        qy0, qy1 = float(b.get("y0", 0.0)), float(b.get("y1", 0.0))
                        next_qy0 = next(
                            (
                                float(q_bounds[nxt_idx].get("y0", 0.0))
                                for nxt_idx in range(idx_q + 1, len(questions))
                                if int(questions[nxt_idx].get("page_number") or 1) == pnum and nxt_idx < len(q_bounds)
                            ),
                            None,
                        )
                        _mref, diag_img, diag_figs = self._match_stem_diagrams(
                            q["number"], q.get("text") or "", qy0, qy1, next_qy0, page_diags,
                        )
                        if diag_img:
                            q["image_path"] = diag_img
                        if diag_figs:
                            existing = {fg.get("asset_key") for fg in (q.get("figures") or [])}
                            q["figures"] = list(q.get("figures") or []) + [fg for fg in diag_figs if fg.get("asset_key") not in existing]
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
        import pymupdf
        from PIL import Image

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
        import pymupdf
        import pytesseract
        from PIL import Image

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
        import pymupdf
        import pytesseract
        from PIL import Image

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
