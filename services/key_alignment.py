"""Ordered answer-key parsing, strategy detection, and alignment helpers."""

from __future__ import annotations

import re
from typing import Any

from services.grading import CHOICE_QUESTION_TYPES

OPTION_LETTERS = tuple("ABCDEFGHIJ")
_OPT_SET = frozenset(OPTION_LETTERS)

_SINGLE_CHOICE_PAIR_RE = re.compile(
    r"^\s*(?:Q\.?\s*)?(\d{1,3})\s*(?:[:.\-)\s])\s*"
    r"(?:\(([A-Ja-j1-9]|10)\)|([A-Ja-j](?:\s*,\s*[A-Ja-j])*|10|[1-9]))\s*$",
    re.IGNORECASE,
)
_COMPACT_PAIR_RE = re.compile(
    r"(?:^|(?<=[\s,;|]))(?:Q\.?\s*)?(\d{1,3})\s*[:.\-)\s]\s*"
    r"(?:\(([A-Ja-j1-9]|10)\)|([A-Ja-j](?:\s*,\s*[A-Ja-j])*|10|[1-9]))(?=$|[\s,;|])",
    re.IGNORECASE,
)
_TYPED_PAIR_RE = re.compile(
    r"^\s*(?:Q\.?\s*)?(\d{1,3})\s*[.):\-]\s*(.+?)\s*$",
    re.IGNORECASE,
)
_TYPED_VAL_RE = re.compile(
    r"^(?:[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*/\s*\d+)?%?"
    r"(?:\s*(?:±|\+/-)\s*\d+(?:\.\d+)?)?|"
    r"[^;\n|]{1,120}(?:\s*(?:\||;;)\s*[^;\n|]{1,120})+)$"
)
_FORMAT_ISSUE_INLINE_RE = re.compile(r"\[FORMAT\s+ISSUE\s*:[^\]]*\]", re.IGNORECASE)


def _clean_choice_token(raw_tok: str) -> str | None:
    tok = (raw_tok or "").strip().upper()
    if not tok:
        return None
    if "," in tok:
        parts = [p.strip().upper() for p in tok.split(",") if p.strip()]
        if parts and all(p in _OPT_SET for p in parts):
            return ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
        return None
    if tok in _OPT_SET:
        return tok
    if tok.isdigit() and 1 <= int(tok) <= 10:
        return tok
    return None


def parse_key_entries(lines: list[str]) -> list[dict[str, Any]]:
    """Parse answer key lines into ordered entries, supporting gaps and compact grids.

    Supports formats:
      - '1. C', '1-C', '1 C', 'Q1: C', 'Q.1) A, C', '1. (2)'
      - Compact tables on a line: '1-C 2-B 3-A', '1. A  2. B  3. C', '1 C 2 B 3 A'
      - Typed values: '42', '3.5 ±0.1', '0.75 | 3/4', 'alpha ;; beta | b'
    """
    ordered_map: dict[int, dict[str, Any]] = {}
    order_seq = 0

    def _record(q_num: int, val: str) -> None:
        nonlocal order_seq
        if q_num < 1 or q_num > 999 or not val:
            return
        if q_num not in ordered_map:
            ordered_map[q_num] = {"index": order_seq, "key_num": q_num, "raw_answer": val}
            order_seq += 1
        else:
            ordered_map[q_num]["raw_answer"] = val

    for raw_line in lines:
        line = _FORMAT_ISSUE_INLINE_RE.sub("", (raw_line or "")).strip()
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            continue

        # 1) Single-entry choice line ("1. C", "1-C", "1 C", "Q1: C")
        if len(line) <= 40:
            sm = _SINGLE_CHOICE_PAIR_RE.match(line)
            if sm:
                q_num = int(sm.group(1))
                tok = _clean_choice_token(sm.group(2) or sm.group(3) or "")
                if tok:
                    _record(q_num, tok)
                    continue

        # 2) Typed key line ("1. 42", "2. 3.5 ±0.1", "3. 0.75 | 3/4", "4. a ;; b")
        if len(line) <= 140:
            tm = _TYPED_PAIR_RE.match(line)
            if tm and not _SINGLE_CHOICE_PAIR_RE.match(line):
                rhs = tm.group(2).strip()
                if _TYPED_VAL_RE.match(rhs) and not re.match(r"^[A-Za-z]\s+and\s+", rhs, re.I):
                    _record(int(tm.group(1)), rhs)
                    continue

        # 3) Compact multi-pair grid ("1-C 2-B 3-A" or "1. A  2. B  3. C")
        pairs = list(_COMPACT_PAIR_RE.finditer(line))
        if len(pairs) >= 2:
            covered = sum(len(p.group(0)) for p in pairs)
            sep_chars = sum(line.count(ch) for ch in (" ", "\t", ",", ";", "|"))
            if covered + sep_chars >= len(line) - 3:
                for p in pairs:
                    q_num = int(p.group(1))
                    tok = _clean_choice_token(p.group(2) or p.group(3) or "")
                    if tok:
                        _record(q_num, tok)

    entries = sorted(ordered_map.values(), key=lambda e: e["index"])
    for idx, entry in enumerate(entries):
        entry["index"] = idx
    return entries


def entries_to_map(entries: list[dict[str, Any]]) -> dict[int, str]:
    """Convert ordered entries back to {key_num: raw_answer} dictionary."""
    return {int(e["key_num"]): str(e["raw_answer"]) for e in entries if e.get("key_num")}


def detect_key_strategy(
    questions: list[dict[str, Any]],
    key_entries: list[dict[str, Any]],
    key_embedded_in_pdf: bool = False,
) -> dict[str, Any]:
    """Recommend BY_NUMBER, POSITIONAL, or None (ask user) and decide if Alignment step is needed."""
    n = len(questions)
    printed_nums = [int(q.get("source_number") or q.get("number") or (idx + 1)) for idx, q in enumerate(questions)]
    is_exact_1_to_n = n > 0 and printed_nums == list(range(1, n + 1))
    has_dups = len(set(printed_nums)) < len(printed_nums)
    has_gaps = bool(printed_nums) and set(printed_nums) != set(range(1, n + 1))
    irregular = has_dups or has_gaps

    key_count = len(key_entries)
    max_key = max((int(e["key_num"]) for e in key_entries), default=0)

    if not key_entries:
        return {
            "recommended": "BY_NUMBER",
            "confidence": "none",
            "irregular_numbering": irregular,
            "needs_alignment": False,
            "reason": "No key entries loaded yet.",
        }

    if is_exact_1_to_n:
        needs = key_count != n
        return {
            "recommended": "BY_NUMBER",
            "confidence": "exact",
            "irregular_numbering": False,
            "needs_alignment": needs,
            "reason": "Questions numbered cleanly 1..N." if not needs else f"Key has {key_count} entries for {n} questions.",
        }

    if irregular and n > 0 and (max_key == n or key_count >= max(1, n - 2)):
        return {
            "recommended": "POSITIONAL",
            "confidence": "recommended",
            "irregular_numbering": True,
            "needs_alignment": True,
            "reason": (
                f"Source numbering is irregular (duplicates/gaps), while key spans {key_count} entries "
                f"(max #{max_key} vs {n} questions); POSITIONAL alignment recommended."
            ),
        }

    return {
        "recommended": None,
        "confidence": "ambiguous",
        "irregular_numbering": irregular,
        "needs_alignment": True,
        "reason": (
            f"Source numbering is irregular ({n} questions) and key has {key_count} entries "
            f"(max #{max_key}); please choose BY_NUMBER or POSITIONAL alignment."
        ),
    }


def _normalize_row_answer(
    raw_val: str | None,
    question: dict[str, Any],
) -> tuple[str | None, str]:
    """Return (display_answer, status) where status is 'ok', 'no key', or 'letter not in options'."""
    if raw_val is None or not str(raw_val).strip():
        return None, "no key"
    val = str(raw_val).strip()
    qtype = str(question.get("question_type") or "single_correct")
    if qtype not in CHOICE_QUESTION_TYPES:
        return val, "ok"

    opts = question.get("options") or {}
    visible_opts = {k for k, v in opts.items() if str(v or "").strip()}
    valid_pool = visible_opts if visible_opts else set(opts.keys())
    had_num = question.get("option_label_style") == "numeric"

    if qtype == "multiple_correct":
        parts = [p.strip() for p in val.split(",") if p.strip()]
        letters: list[str] = []
        for p in parts:
            if p.isdigit() and 1 <= int(p) <= 10 and had_num:
                letters.append(OPTION_LETTERS[int(p) - 1])
            elif p.upper() in _OPT_SET:
                letters.append(p.upper())
            else:
                return val, "letter not in options"
        norm = ",".join(sorted(set(letters), key=OPTION_LETTERS.index))
        if not valid_pool or any(lt not in valid_pool for lt in letters):
            return norm, "letter not in options"
        return norm, "ok"

    if val.isdigit() and 1 <= int(val) <= 10:
        if had_num:
            letter = OPTION_LETTERS[int(val) - 1]
        else:
            return val, "letter not in options"
    elif val.upper() in _OPT_SET:
        letter = val.upper()
    else:
        return val, "letter not in options"

    if not valid_pool or letter not in valid_pool:
        return letter, "letter not in options"
    return letter, "ok"


def build_alignment_preview(
    questions: list[dict[str, Any]],
    key_entries: list[dict[str, Any]],
    strategy: str | None = None,
    global_shift: int = 0,
    range_shifts: list[dict[str, int]] | None = None,
    overrides: dict[int | str, str | None] | None = None,
    key_embedded_in_pdf: bool = False,
) -> dict[str, Any]:
    """Compute alignment table, live summary, and statuses without mutating questions."""
    detection = detect_key_strategy(questions, key_entries, key_embedded_in_pdf=key_embedded_in_pdf)
    eff_strategy = strategy if strategy in {"BY_NUMBER", "POSITIONAL"} else detection["recommended"]
    key_by_num = entries_to_map(key_entries)
    ov_norm: dict[int, str | None] = {}
    for k, v in (overrides or {}).items():
        try:
            ov_norm[int(k)] = v
        except (ValueError, TypeError):
            continue

    rows: list[dict[str, Any]] = []
    for idx, q in enumerate(questions):
        pos = idx + 1
        printed = int(q.get("source_number") or q.get("number") or pos)
        eff_shift = int(global_shift or 0)
        for rs in range_shifts or []:
            try:
                if int(rs.get("start", 0)) <= pos <= int(rs.get("end", 0)):
                    eff_shift += int(rs.get("shift", 0))
            except (ValueError, TypeError):
                continue

        if pos in ov_norm:
            raw_ans = ov_norm[pos]
            lookup_num = None
        elif eff_strategy is None:
            raw_ans = None
            lookup_num = None
        else:
            base = pos if eff_strategy == "POSITIONAL" else printed
            lookup_num = base + eff_shift
            raw_ans = key_by_num.get(lookup_num)

        norm_ans, status = _normalize_row_answer(raw_ans, q)
        stem = re.sub(r"\s+", " ", str(q.get("text") or "")).strip()
        rows.append(
            {
                "position": pos,
                "source_number": printed,
                "subject": q.get("subject") or "General",
                "stem_preview": stem[:80],
                "lookup_key_num": lookup_num,
                "proposed_answer": norm_ans,
                "status": status,
                "page_number": q.get("page_number") or 1,
                "page_image_path": q.get("page_image_path"),
            }
        )

    total = len(rows)
    covered = sum(1 for r in rows if r["status"] != "no key")
    missing_rows = [r for r in rows if r["status"] == "no key"]
    bad_letter_rows = [r for r in rows if r["status"] == "letter not in options"]

    summary_parts = [f"Key covers {covered} of {total} questions"]
    if len(missing_rows) == 1:
        mr = missing_rows[0]
        summary_parts.append(f"position {mr['position']} (printed Q{mr['source_number']}) has no key.")
    elif len(missing_rows) > 1:
        preview = ", ".join(f"{r['position']} (Q{r['source_number']})" for r in missing_rows[:5])
        suffix = f" (+{len(missing_rows) - 5} more)" if len(missing_rows) > 5 else ""
        summary_parts.append(f"positions {preview}{suffix} have no key.")
    elif eff_strategy is None and key_entries:
        summary_parts = [f"Strategy selection needed before applying {len(key_entries)} key entries to {total} questions."]
    else:
        summary_parts = [f"Key covers {covered} of {total} questions; all aligned."]

    if bad_letter_rows:
        summary_parts.append(f"{len(bad_letter_rows)} answer(s) outside visible options.")

    return {
        "strategy": eff_strategy,
        "recommended_strategy": detection["recommended"],
        "confidence": detection["confidence"],
        "irregular_numbering": detection["irregular_numbering"],
        "needs_alignment": detection["needs_alignment"],
        "reason": detection["reason"],
        "key_entries": key_entries,
        "key_count": len(key_entries),
        "question_count": total,
        "covered_count": covered,
        "missing_positions": [r["position"] for r in missing_rows],
        "bad_letter_positions": [r["position"] for r in bad_letter_rows],
        "summary": "; ".join(summary_parts[:2]) if len(summary_parts) > 1 and not summary_parts[0].endswith(".") else " ".join(summary_parts),
        "rows": rows,
    }

