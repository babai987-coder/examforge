"""STEM PDF extraction helpers: monospace code blocks, sub/superscripts, pdfplumber GFM tables, and figure captions."""

from __future__ import annotations

import math
import re
import statistics
from typing import Any

_MONO_FONT_RE = re.compile(
    r"(?:mono|courier|consolas|fira\s*code|jetbrains|menlo|inconsolata|source\s*code|ubuntu\s*mono|typewriter|cmtt)",
    re.IGNORECASE,
)
_FIG_CAPTION_RE = re.compile(
    r"^\s*(?:Figure|Fig\.?|Diagram|Plot|Graph)\s*(\d+)\s*[:.\-—]?\s*(.*)$",
    re.IGNORECASE,
)
_FIG_REF_RE = re.compile(r"\b(?:Figure|Fig\.?)\s*(\d+)\b", re.IGNORECASE)

_GREEK_LATEX = {
    "∑": r"\sum ",
    "∏": r"\prod ",
    "∫": r"\int ",
    "∂": r"\partial ",
    "∇": r"\nabla ",
    "∞": r"\infty",
    "≈": r"\approx ",
    "≠": r"\neq ",
    "≤": r"\leq ",
    "≥": r"\geq ",
    "×": r"\times ",
    "÷": r"\div ",
    "α": r"\alpha",
    "β": r"\beta",
    "γ": r"\gamma",
    "δ": r"\delta",
    "ε": r"\epsilon",
    "θ": r"\theta",
    "λ": r"\lambda",
    "μ": r"\mu",
    "π": r"\pi",
    "σ": r"\sigma",
    "φ": r"\phi",
    "ω": r"\omega",
    "Δ": r"\Delta",
    "Σ": r"\Sigma",
    "Θ": r"\Theta",
}


def extract_underline_segments(page: Any) -> list[tuple[float, float, float]]:
    """Return thin horizontal vector segments (x0, x1, y_mid) used for PDF underlines and inline blanks."""
    segs: list[tuple[float, float, float]] = []
    try:
        pw = float(page.rect.width or 600.0)
        drawings = page.get_drawings() or []
    except Exception:
        return segs
    for d in drawings:
        rect = d.get("rect")
        if rect is None:
            continue
        x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
        w = x1 - x0
        h = abs(y1 - y0)
        if h <= 2.8 and 6.0 <= w < pw * 0.58:
            segs.append((x0, x1, (y0 + y1) / 2.0))
        for item in d.get("items") or ():
            if item and item[0] == "l" and len(item) >= 3:
                p1, p2 = item[1], item[2]
                lx0, lx1 = sorted((float(p1.x), float(p2.x)))
                ly0, ly1 = float(p1.y), float(p2.y)
                lw = lx1 - lx0
                lh = abs(ly1 - ly0)
                if lh <= 2.0 and 6.0 <= lw < pw * 0.58:
                    segs.append((lx0, lx1, (ly0 + ly1) / 2.0))
    # Deduplicate overlapping identical segments
    segs.sort(key=lambda t: (round(t[2], 1), round(t[0], 1)))
    return segs


def inspect_span_line(
    ln: dict[str, Any],
    col_left_x0: float | None = None,
    underline_segs: list[tuple[float, float, float]] | None = None,
    line_words: list[tuple[float, float, float, float, str]] | None = None,
) -> dict[str, Any]:
    """Inspect spans in one PyMuPDF dict line for monospace code, sub/superscripts, underlines, blanks, and math operators."""
    spans = [s for s in (ln.get("spans") or []) if s.get("text")]
    if not spans:
        return {"text": "", "is_mono": False, "has_script_math": False, "has_tall_math": False, "has_underline": False, "indent": 0}

    sizes = [float(s.get("size") or 10.0) for s in spans if (s.get("text") or "").strip()]
    base_size = statistics.median(sizes) if sizes else 10.0
    base_heights = [float((s.get("bbox") or (0, 0, 0, base_size))[3] - (s.get("bbox") or (0, 0, 0, 0))[1]) for s in spans if (s.get("text") or "").strip()]
    max_span_h = max(base_heights) if base_heights else base_size

    mono_chars = 0
    total_chars = 0
    for s in spans:
        t = (s.get("text") or "").strip()
        total_chars += len(t)
        fname = str(s.get("font") or "")
        flags = int(s.get("flags") or 0)
        if _MONO_FONT_RE.search(fname) or (flags & 8):
            mono_chars += len(t)

    is_mono = total_chars >= 2 and (mono_chars / max(1, total_chars)) >= 0.75

    if is_mono:
        raw_txt = "".join(s.get("text", "") for s in spans)
        lx0 = float((ln.get("bbox") or (0, 0, 0, 0))[0])
        base_x = col_left_x0 if col_left_x0 is not None else lx0
        char_w = max(3.5, base_size * 0.56)
        spaces = max(0, int(round((lx0 - base_x) / char_w)))
        spaces = min(spaces, 24)
        return {
            "text": (" " * spaces) + raw_txt.rstrip(),
            "is_mono": True,
            "has_script_math": False,
            "has_tall_math": False,
            "indent": spaces,
        }

    # Regular / math span assembly with baseline-aware sub/superscript detection
    normal_origins = [
        float((s.get("origin") or (0.0, 0.0))[1])
        for s in spans
        if (s.get("text") or "").strip() and float(s.get("size") or base_size) > base_size * 0.85
    ]
    base_origin_y = statistics.median(normal_origins) if normal_origins else None
    ly0 = float((ln.get("bbox") or (0, 0, 0, base_size))[1])
    ly1 = float((ln.get("bbox") or (0, 0, 0, base_size))[3])
    line_mid_y = (ly0 + ly1) / 2.0

    parts: list[str] = []
    has_script_math = False
    has_underline = False
    prev_end_x: float | None = None
    in_ul = False

    def _span_has_underline(sb_rect: tuple[float, float, float, float], span_txt: str) -> bool:
        if not underline_segs or not span_txt.strip():
            return False
        sx0, _, sx1, sy1 = float(sb_rect[0]), float(sb_rect[1]), float(sb_rect[2]), float(sb_rect[3])
        sw = max(1.0, sx1 - sx0)
        min_ov = min(6.0, sw * 0.45)
        for ux0, ux1, uy in underline_segs:
            if (sy1 - 2.2) <= uy <= (sy1 + 4.5):
                ov = min(sx1, ux1) - max(sx0, ux0)
                if ov >= min_ov:
                    return True
        return False

    def _underline_partial_span(stxt: str, sb_rect: tuple[float, float, float, float]) -> str | None:
        """If only a sub-slice of a merged PyMuPDF span sits above an underline stroke, wrap only those words."""
        if not underline_segs or not stxt.strip():
            return None
        sx0, _, sx1, sy1 = float(sb_rect[0]), float(sb_rect[1]), float(sb_rect[2]), float(sb_rect[3])
        # Check if underline covers nearly all of the span cleanly
        full_cov = any(
            (sy1 - 2.2) <= uy <= (sy1 + 4.5) and ux0 <= sx0 + 3.0 and ux1 >= sx1 - 3.0
            for ux0, ux1, uy in underline_segs
        )
        if full_cov or not line_words:
            return None
        in_span_words = [
            w for w in line_words
            if w[0] >= sx0 - 2.0 and w[2] <= sx1 + 2.5
        ]
        if not in_span_words:
            return None
        ul_flags: list[bool] = []
        for wx0, _, wx1, wy1, _ in in_span_words:
            ww = max(1.0, wx1 - wx0)
            w_ul = any(
                (wy1 - 2.5) <= uy <= (wy1 + 4.5) and (min(wx1, ux1) - max(wx0, ux0)) >= min(4.0, ww * 0.45)
                for ux0, ux1, uy in underline_segs
            )
            ul_flags.append(w_ul)
        if not any(ul_flags) or all(ul_flags):
            return None
        # Reconstruct span wrapping contiguous underlined words
        out_pieces: list[str] = []
        pos = 0
        open_u = False
        for (_, _, _, _, wtxt), w_ul in zip(in_span_words, ul_flags):
            idx = stxt.find(wtxt, pos)
            if idx < 0:
                return None
            gap = stxt[pos:idx]
            if w_ul:
                if not open_u:
                    out_pieces.append(gap)
                    out_pieces.append("<u>")
                    open_u = True
                else:
                    out_pieces.append(gap)
                out_pieces.append(wtxt)
            else:
                if open_u:
                    out_pieces.append("</u>")
                    open_u = False
                out_pieces.append(gap)
                out_pieces.append(wtxt)
            pos = idx + len(wtxt)
        if open_u:
            out_pieces.append("</u>")
        out_pieces.append(stxt[pos:])
        return "".join(out_pieces)

    line_blanks: list[tuple[float, float]] = []
    if underline_segs:
        for ux0, ux1, uy in underline_segs:
            if (ly0 + 1.0) <= uy <= (ly1 + 4.5) and (ux1 - ux0) >= 16.0:
                overlaps_text = any(
                    (s.get("text") or "").strip()
                    and (min(float((s.get("bbox") or (0, 0, 0, 0))[2]), ux1) - max(float((s.get("bbox") or (0, 0, 0, 0))[0]), ux0)) >= 4.0
                    for s in spans
                )
                if not overlaps_text:
                    line_blanks.append((ux0, ux1))

    for s in spans:
        stxt = s.get("text", "")
        ssz = float(s.get("size") or base_size)
        sb = s.get("bbox") or (0, ly0, 0, ly1)
        sx0, sx1 = float(sb[0]), float(sb[2])
        if line_blanks and prev_end_x is not None:
            for bx0, bx1 in line_blanks:
                if bx0 >= prev_end_x - 4.0 and bx1 <= sx0 + 4.0:
                    if in_ul:
                        parts.append("</u>")
                        in_ul = False
                    parts.append(" ______ ")
        smid_y = (float(sb[1]) + float(sb[3])) / 2.0
        s_orig_y = float((s.get("origin") or (0.0, smid_y))[1])
        clean_sub = stxt.strip()
        thresh = max(1.0, base_size * 0.12)
        if base_origin_y is not None and s.get("origin"):
            delta_y = s_orig_y - base_origin_y  # negative => raised superscript, positive => lowered subscript
        else:
            delta_y = smid_y - line_mid_y

        span_ul = _span_has_underline(sb, stxt)
        partial_ul_txt = _underline_partial_span(stxt, sb) if span_ul else None
        if span_ul:
            has_underline = True

        if clean_sub and ssz <= base_size * 0.82 and abs(delta_y) >= thresh:
            if in_ul:
                parts.append("</u>")
                in_ul = False
            has_script_math = True
            # Drop single synthetic space separating base symbol from its sub/superscript
            if parts and parts[-1] == " ":
                parts.pop()
            elif parts and parts[-1].endswith(" ") and not parts[-1].endswith("  "):
                parts[-1] = parts[-1][:-1]
            if delta_y < 0:
                parts.append(f"^{{{clean_sub}}}" if len(clean_sub) > 1 else f"^{clean_sub}")
            else:
                parts.append(f"_{{{clean_sub}}}" if len(clean_sub) > 1 else f"_{clean_sub}")
        elif partial_ul_txt is not None:
            if in_ul:
                parts.append("</u>")
                in_ul = False
            parts.append(partial_ul_txt)
        else:
            if span_ul and not in_ul:
                lead_ws = len(stxt) - len(stxt.lstrip())
                if lead_ws:
                    parts.append(stxt[:lead_ws])
                parts.append("<u>")
                parts.append(stxt.lstrip())
                in_ul = True
            elif not span_ul and in_ul:
                if parts and parts[-1].endswith(" "):
                    parts[-1] = parts[-1].rstrip() + "</u> "
                else:
                    parts.append("</u>")
                in_ul = False
                parts.append(stxt)
            else:
                parts.append(stxt)
        prev_end_x = sx1

    if in_ul:
        if parts and parts[-1].endswith(" "):
            parts[-1] = parts[-1].rstrip() + "</u>"
        else:
            parts.append("</u>")
    # Also check for trailing vector blank right at end of line
    if line_blanks and prev_end_x is not None:
        for bx0, _ in line_blanks:
            if bx0 >= prev_end_x - 4.0:
                parts.append(" ______")

    joined = "".join(parts)
    # Normalize spaced PDF underscore blanks ("_ _ _ _") into standard "______"
    joined = re.sub(r"(?<![A-Za-z0-9])(?:_\s+){2,}_(?![A-Za-z0-9])", "______", joined)
    if has_script_math:
        for sym, tex in _GREEK_LATEX.items():
            if sym in joined:
                joined = joined.replace(sym, tex)
        if "$" not in joined:
            joined = re.sub(
                r"(?<![A-Za-z0-9_$])([A-Za-z0-9\\]+(?:\^\{[^}]+\}|\^[A-Za-z0-9]+|_\{[^}]+\}|_[A-Za-z0-9]+)+)",
                r"$\1$",
                joined,
            )

    has_tall_math = max_span_h >= max(18.0, base_size * 1.75) and any(
        ch in joined for ch in ("(", "[", "{", "∑", "∏", "∫", "\\sum", "\\int")
    )
    return {
        "text": joined,
        "is_mono": False,
        "has_script_math": has_script_math,
        "has_tall_math": has_tall_math,
        "has_underline": has_underline,
        "indent": 0,
    }


def _guess_code_lang(lines: list[str]) -> str:
    joined = "\n".join(lines)
    if re.search(r"\b(?:def |import |from |torch\.|nn\.|np\.|print\(|self\.)", joined):
        return "python"
    if re.search(r"\b(?:SELECT |FROM |WHERE |JOIN |GROUP BY)\b", joined, re.I):
        return "sql"
    if re.search(r"\b(?:function |const |let |=>|console\.log)\b", joined):
        return "javascript"
    if re.search(r"#include\s*<|std::|int\s+main\s*\(", joined):
        return "cpp"
    return ""


def coalesce_code_records(recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse consecutive monospace records cleanly into Markdown fenced code block records."""
    out: list[dict[str, Any]] = []
    buf: list[dict[str, Any]] = []

    def _flush_buf() -> None:
        if not buf:
            return
        if len(buf) >= 2 or (len(buf) == 1 and re.search(r"\b(?:def |import |return |for |while |class |SELECT )", buf[0]["text"])):
            code_lines = [b["text"] for b in buf]
            lang = _guess_code_lang(code_lines)
            fenced = f"```{lang}\n" + "\n".join(code_lines) + "\n```"
            out.append(
                {
                    **buf[0],
                    "text": fenced,
                    "y1": max(b["y1"] for b in buf),
                    "x1": max(b["x1"] for b in buf),
                    "has_code_block": True,
                }
            )
        else:
            for b in buf:
                b["text"] = b["text"].strip()
                if b["text"]:
                    out.append(b)
        buf.clear()

    for r in recs:
        if r.get("_is_mono"):
            if buf and (buf[-1]["page"] != r["page"] or (r["y0"] - buf[-1]["y1"]) > 24.0):
                _flush_buf()
            buf.append(r)
        else:
            _flush_buf()
            out.append(r)
    _flush_buf()
    return out


def format_gfm_table(rows: list[list[str | None]]) -> tuple[str, bool]:
    """Convert raw extracted pdfplumber rows into GFM Markdown table; return (md_str, is_uncertain)."""
    cleaned_rows: list[list[str]] = []
    col_counts: list[int] = []
    for row in rows or []:
        if not isinstance(row, list):
            continue
        cells = [re.sub(r"\s+", " ", str(c or "")).strip().replace("|", "\\|") for c in row]
        if any(cells):
            cleaned_rows.append(cells)
            col_counts.append(len(cells))

    if len(cleaned_rows) < 2 or not col_counts:
        return "", True

    max_cols = max(col_counts)
    if max_cols < 2:
        return "", True

    # Detect uncertain structural mismatches (varying widths or >65% empty cells)
    norm_rows = [r + [""] * (max_cols - len(r)) for r in cleaned_rows]
    non_empty = sum(1 for r in norm_rows for c in r if c)
    total_cells = len(norm_rows) * max_cols
    jagged = len(set(col_counts)) > 1
    sparse = (non_empty / max(1, total_cells)) < 0.45
    uncertain = bool(jagged or sparse)

    hdr = "| " + " | ".join(norm_rows[0]) + " |"
    sep = "| " + " | ".join("---" for _ in range(max_cols)) + " |"
    body = ["| " + " | ".join(r) + " |" for r in norm_rows[1:]]
    return "\n".join([hdr, sep, *body]), uncertain


def extract_pdfplumber_tables_by_page(pdf_path: str, page_nums: list[int]) -> dict[int, list[dict[str, Any]]]:
    """Extract tables with bboxes & GFM Markdown per requested page."""
    import pdfplumber

    by_page: dict[int, list[dict[str, Any]]] = {}
    if not page_nums:
        return by_page
    try:
        with pdfplumber.open(pdf_path) as pdoc:
            for pnum in sorted(set(page_nums)):
                if not (1 <= pnum <= len(pdoc.pages)):
                    continue
                ppage = pdoc.pages[pnum - 1]
                found = ppage.find_tables() or []
                items: list[dict[str, Any]] = []
                for tbl in found:
                    rows = tbl.extract() or []
                    md, uncertain = format_gfm_table(rows)
                    if md:
                        bbox = tbl.bbox  # (x0, top, x1, bottom)
                        items.append(
                            {
                                "page": pnum,
                                "x0": float(bbox[0]),
                                "y0": float(bbox[1]),
                                "x1": float(bbox[2]),
                                "y1": float(bbox[3]),
                                "markdown": md,
                                "uncertain": uncertain,
                            }
                        )
                if items:
                    by_page[pnum] = items
    except Exception:
        return by_page
    return by_page


def attach_captions_to_diagrams(
    diagrams: list[dict[str, Any]], page_recs: list[dict[str, Any]]
) -> None:
    """Find 'Figure N: ...' caption lines near diagram bboxes and attach alt/caption/figure_num."""
    for diag in diagrams:
        dx0, dy0, dx1, dy1 = diag["x0"], diag["y0"], diag["x1"], diag["y1"]
        best_cap: tuple[float, int | None, str, dict[str, Any]] | None = None
        for r in page_recs:
            txt = (r.get("text") or "").strip()
            if not txt:
                continue
            m = _FIG_CAPTION_RE.match(txt)
            if not m:
                continue
            rx_mid = (float(r["x0"]) + float(r["x1"])) / 2.0
            if rx_mid < dx0 - 80 or rx_mid > dx1 + 80:
                continue
            # Caption usually sits slightly below (0..45pt) or just above diagram (-30..0pt)
            dy_below = float(r["y0"]) - dy1
            dy_above = dy0 - float(r["y1"])
            dist = None
            if -8 <= dy_below <= 48:
                dist = abs(dy_below)
            elif -8 <= dy_above <= 32:
                dist = abs(dy_above) + 10.0
            if dist is not None:
                if best_cap is None or dist < best_cap[0]:
                    fnum = int(m.group(1))
                    cap_txt = txt
                    best_cap = (dist, fnum, cap_txt, r)
        if best_cap:
            diag["figure_num"] = best_cap[1]
            diag["caption"] = best_cap[2]
            diag["alt"] = best_cap[2]
            best_cap[3]["_assigned"] = "question"


def find_referenced_figure_nums(text: str) -> list[int]:
    return [int(m.group(1)) for m in _FIG_REF_RE.finditer(text or "") if math.isfinite(int(m.group(1)))]
