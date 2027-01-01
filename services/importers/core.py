"""Shared structured parsing core for PDF and Markdown importers (Format V1, V1.1, V1.2)."""

from __future__ import annotations

import json
import re
import unicodedata
import uuid
from collections import Counter
from typing import Any

from services.grading import OPEN_QUESTION_TYPES, parse_answer_key_expression
from services.importers.base import QuestionDict
from services.key_alignment import parse_key_entries
from services.takeaways import AUTHOR_TAKEAWAY_RE, extract_author_takeaway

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

# ---------------------------------------------------------------------------
# Regexes shared by PDF and Markdown pipelines
# ---------------------------------------------------------------------------

FORMAT_ISSUE_RE = re.compile(r"\[FORMAT\s+ISSUE\s*:\s*([^\]]+)\]", re.IGNORECASE)

V1_HEADER_FORMAT_RE = re.compile(r"^\s*FORMAT(?:\s+VERSION)?\s*:\s*V?(1(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_EXAM_TYPE_RE = re.compile(r"^\s*EXAM\s+TYPE\s*:\s*(.+)$", re.IGNORECASE)
V1_HEADER_TITLE_RE = re.compile(r"^\s*EXAM\s+TITLE\s*:\s*(.+)$", re.IGNORECASE)
V1_HEADER_TOTAL_RE = re.compile(r"^\s*TOTAL\s+QUESTIONS\s*:\s*(\d+)\s*$", re.IGNORECASE)
V1_HEADER_MARKS_RE = re.compile(r"^\s*MARKS\s+PER\s+CORRECT\s*:\s*([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_NEG_RE = re.compile(r"^\s*NEGATIVE\s+MARKING\s*:\s*([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
V1_HEADER_SUBMIT_UNLOCK_RE = re.compile(r"^\s*SUBMIT\s+UNLOCK\s*:\s*(\d+)\s*(?:min(?:utes?)?)?\s*$", re.IGNORECASE)

V1_SECTION_RE = re.compile(r"^\s*SECTION\s*:\s*(.+?)\s*$", re.IGNORECASE)
MD_HEADING_RE = re.compile(r"^\s*(#{1,4})\s+(.+?)\s*$")
V1_QUESTION_RE = re.compile(
    r"^(?:[-*]\s+)?(?:\*{1,2})?(?:Q\.?\s*(\d+)|Question\s*(?:No\.?)?\s*(\d+))\s*[.):](?:\*{1,2})?\s*(.*)$",
    re.IGNORECASE,
)
BARE_NUM_QUESTION_RE = re.compile(r"^(\d{1,3})\s*[.)]\s+(.*)$")

V1_TAG_RE = re.compile(
    r"\[\s*(Topic|TopicPath|Difficulty|Type|Marks|Negative|Tags|Year|Source|WordMin|WordMax|AnswerKind|Format)\s*:\s*([^\]]+?)\s*\]",
    re.IGNORECASE,
)
BRACE_ATTR_BLOCK_RE = re.compile(
    r"\{((?:[a-z_]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s}]+)(?:\s+|(?=\})))+)\}",
    re.IGNORECASE,
)
BRACE_KV_RE = re.compile(r"([a-z_]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s}]+))", re.IGNORECASE)

PYQ_CITATION_RE = re.compile(
    r"(?:(?<=^)|(?<=\s))(?:\(|\[)\s*"
    r"((?:PYQ|Previous\s+Year(?:\s+Q(?:uestion)?s?)?|SNAP|XAT|CAT|IIFT|NMAT|CMAT|MAT|GMAT|GRE|"
    r"GATE(?:\s+[A-Z]{2,4})?|JEE(?:\s+(?:Main|Advanced|Adv\.?))?|NEET|UPSC(?:\s+(?:CSE|PRE|CDS))?|"
    r"SSC(?:\s+(?:CGL|CHSL|MTS|CPO))?|CDS|NDA|AFCAT|CLAT|CUET|CSAT|IBPS|SBI|RBI|UGC\s*NET|CSIR\s*NET|SET)"
    r"\b[^)\]]{0,42}?\b((?:19|20)\d{2})\b[^)\]]{0,24})\s*(?:\)|\])"
    r"(?=$|\s*[.,;:]?\s*$|\s+(?=[A-Z]))",
    re.IGNORECASE,
)

V1_TYPE_ALIAS_MAP = {
    "mcq": "single_correct",
    "single": "single_correct",
    "single_correct": "single_correct",
    "multi": "multiple_correct",
    "msq": "multiple_correct",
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
    "short": "short_answer",
    "short_answer": "short_answer",
    "long": "long_answer",
    "long_answer": "long_answer",
    "essay": "long_answer",
    "written": "long_answer",
}

V1_OPTION_RE = re.compile(r"^(?:[-*]\s+)?(?:\*{1,2})?(?:([A-J])\)|\(([a-jA-J])\))(?:\*{1,2})?\s+(.+)$")
V1_KEY_MARKER_RE = re.compile(
    r"^\s*(?:===\s*ANSWER\s+KEY\s*===|##+\s*ANSWER\s+KEY\s*|ANSWER\s+KEY\s*:?)\s*$",
    re.IGNORECASE,
)
V1_SOL_MARKER_RE = re.compile(
    r"^\s*(?:===\s*SOLUTIONS\s*===|##+\s*SOLUTIONS\s*|SOLUTIONS\s*:?)\s*$",
    re.IGNORECASE,
)
V1_KEY_LINE_RE = re.compile(r"^(\d+)\.\s*(.+)$")
V1_SOL_LINE_RE = re.compile(
    r"^(?:\*{0,2})(?:S\.?\s*|Q\.?\s*|Sol(?:ution)?\.?\s*|Ans(?:wer)?\.?\s*)(\d+)\s*[.):](?:\*{0,2})\s*"
    r"(?:Answer\s*:\s*(.+?)(?:(?:\.(?:\s+(.*)|$))|$)|(.*)$)",
    re.IGNORECASE,
)
PASSAGE_HEADER_RE = re.compile(
    r"^\s*(?:(?:Passage|Comprehension|Shared\s+Context)\s*(?:\d+\s*)?(?:\(\s*Q[^)]*\)\s*:?|\[[^\]]*\]\s*:?|:)|Directions(?:\s*\([^)]*\))?\s*:)\s*(.*)$",
    re.IGNORECASE,
)
PASSAGE_RANGE_RE = re.compile(r"(?:Q\.?\s*(?:Nos?\.?)?\s*)?(\d{1,3})\s*(?:to|[-–])\s*(\d{1,3})", re.IGNORECASE)
GROUP_FENCE_START_RE = re.compile(r"^\s*:::\s*group(?:\s+(.*))?$", re.IGNORECASE)
GROUP_FENCE_END_RE = re.compile(r"^\s*:::\s*(?:endgroup\s*)?$", re.IGNORECASE)

MODEL_ANSWER_HDR_RE = re.compile(r"^\s*(?:\*{0,2}Model\s+[Aa]nswer\*{0,2}\s*:)\s*(.*)$", re.IGNORECASE)
RUBRIC_HDR_RE = re.compile(r"^\s*(?:\*{0,2}Rubric\*{0,2}\s*:)\s*(.*)$", re.IGNORECASE)
EXPLANATION_HDR_RE = re.compile(r"^\s*(?:\*{0,2}Explanation\*{0,2}\s*:)\s*(.*)$", re.IGNORECASE)
FIG_LINK_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")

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


def normalize_text(text: str) -> str:
    """Normalize ligatures, NFC, strip zero-width chars, repair isolated replacement hyphens, de-hyphenate newlines."""
    if not text:
        return ""
    for lig, rep in LIGATURE_MAP.items():
        text = text.replace(lig, rep)
    text = ZERO_WIDTH_RE.sub("", text)
    text = re.sub(r"(?<=[A-Za-z])\ufffd(?=[A-Za-z])", "-", text)
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"([A-Za-z]{2,})-\n([a-z]{2,})", r"\1\2", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def normalize_markdown_line(line: str) -> str:
    """Normalize unicode/ligatures on a Markdown line WITHOUT destroying leading code indentation."""
    if not line:
        return ""
    for lig, rep in LIGATURE_MAP.items():
        line = line.replace(lig, rep)
    line = ZERO_WIDTH_RE.sub("", line)
    return unicodedata.normalize("NFC", line).rstrip("\r\n")


def extract_format_issues(text: str) -> tuple[str, list[str]]:
    """Extract '[FORMAT ISSUE: ...]' editorial notes while preserving code block indentation."""
    issues = [" ".join(m.group(1).split()) for m in FORMAT_ISSUE_RE.finditer(text) if m.group(1).strip()]
    cleaned = FORMAT_ISSUE_RE.sub("", text)
    if "```" in cleaned:
        out_lines: list[str] = []
        in_fence = False
        for ln in cleaned.split("\n"):
            if ln.strip().startswith("```"):
                in_fence = not in_fence
                out_lines.append(ln.strip())
            elif in_fence:
                out_lines.append(ln.rstrip())
            else:
                s = re.sub(r"[ \t]+", " ", ln).strip()
                if s:
                    out_lines.append(s)
        return "\n".join(out_lines).strip(), issues
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.split("\n")]
    out = "\n".join(ln for ln in lines if ln).strip()
    return out, issues


def map_exam_type(raw_val: str) -> str:
    low = raw_val.strip().lower()
    if "3" in low:
        return "3h"
    if "2" in low:
        return "2h"
    return "1h"


def has_markdown_markers(text: str) -> bool:
    """Detect whether PDF/plain text clearly contains Markdown or LaTeX math (keeps '5 * 5' & 'snake_case' plain)."""
    if not text:
        return False
    if "```" in text or "\\[" in text or "\\(" in text or "$$" in text:
        return True
    if re.search(r"<u>[^<\n]{1,300}</u>", text, re.I):
        return True
    if re.search(r"(?<![A-Za-z0-9\\])__[^\s_][^_\n]{0,200}__(?![A-Za-z0-9])", text):
        return True
    if re.search(r"(?<![\\0-9])\$(?!\s)[^$\n]{1,120}(?<!\s)\$(?!\d)", text):
        return True
    if re.search(r"^\|[^|\n]+\|[^|\n]+\|\s*\n\|(?:\s*:?-+:?\s*\|)+", text, re.M):
        return True
    if FIG_LINK_RE.search(text):
        return True
    return False


def extract_pyq_metadata(
    text: str,
    existing_year: int | None = None,
    existing_source: str | None = None,
) -> tuple[str, int | None, str | None]:
    """Extract leading/trailing exam+year PYQ citations (e.g. [SNAP 2013 Q94], (GATE 2022)) cleanly without merging into text."""
    if not text:
        return text, existing_year, existing_source
    out = text
    yr = existing_year
    src = existing_source

    # Peel trailing PYQ citations first, then leading PYQ citations
    for _ in range(3):
        stripped = out.rstrip()
        m_end = None
        for cand in PYQ_CITATION_RE.finditer(stripped):
            if cand.end() >= len(stripped) - 2 and re.match(r"^[.,;:\s]*$", stripped[cand.end():]):
                m_end = cand
        if not m_end:
            break
        cite_txt = " ".join(m_end.group(1).split()).strip(" -–—:")
        cite_yr = int(m_end.group(2))
        if yr is None and 1900 <= cite_yr <= 2100:
            yr = cite_yr
        if not src and cite_txt:
            src = cite_txt[:200]
        tail_punct = stripped[m_end.end():].strip()
        prefix = stripped[: m_end.start()].rstrip()
        out = f"{prefix}{tail_punct}" if tail_punct and prefix and not prefix.endswith((".", "?", "!", ":", ";")) else prefix

    for _ in range(2):
        stripped = out.lstrip()
        m_start = PYQ_CITATION_RE.match(stripped)
        if not m_start:
            break
        cite_txt = " ".join(m_start.group(1).split()).strip(" -–—:")
        cite_yr = int(m_start.group(2))
        if yr is None and 1900 <= cite_yr <= 2100:
            yr = cite_yr
        if not src and cite_txt:
            src = cite_txt[:200]
        out = stripped[m_start.end():].lstrip(" \t-–—:")

    if "\n" in out:
        first_nl = out.index("\n")
        line1 = out[:first_nl].rstrip()
        rest_lines = out[first_nl + 1 :]
        m_l1 = None
        for cand in PYQ_CITATION_RE.finditer(line1):
            if cand.end() >= len(line1) - 2 and re.match(r"^[.,;:\s]*$", line1[cand.end():]):
                m_l1 = cand
        if m_l1:
            cite_txt = " ".join(m_l1.group(1).split()).strip(" -–—:")
            cite_yr = int(m_l1.group(2))
            if yr is None and 1900 <= cite_yr <= 2100:
                yr = cite_yr
            if not src and cite_txt:
                src = cite_txt[:200]
            clean_l1 = line1[: m_l1.start()].rstrip()
            out = f"{clean_l1}\n{rest_lines}".strip() if clean_l1 else rest_lines.strip()

    return out.strip(), yr, src


def detect_content_format(text_chunks: list[str], source: str = "pdf", explicit_format: str | None = None) -> str:
    if explicit_format in {"plain", "md"}:
        return explicit_format
    if source in {"markdown", "json", "zip", "ipynb"}:
        return "md"
    joined = "\n".join(str(c or "") for c in text_chunks if c)
    return "md" if has_markdown_markers(joined) else "plain"


def normalize_option_dict(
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


def normalize_parsed_answer(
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
            if letter not in OPTION_LETTERS:
                return None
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


def is_plausible_alpha_option(current_q: dict[str, Any], label: str, raw_line: str) -> bool:
    """Reject Roman numerals (I., II., i.) and far-jumped letters when they are stem prose rather than MCQ choices."""
    if current_q.get("opt_style") == "numeric":
        return label.upper() == "A"
    upper_label = label.upper()
    if upper_label not in OPTION_LETTERS:
        return False
    idx = OPTION_LETTERS.index(upper_label)
    opts = current_q.get("options") or {}
    present_idxs = [OPTION_LETTERS.index(k) for k in opts if str(opts.get(k, "")).strip()]

    if upper_label == "I":
        if re.match(r"^\s*(?:\([Ii]\)|[Ii]\s*[.:])\s*", raw_line) and (not present_idxs or max(present_idxs) < 7):
            return False
        if not present_idxs or max(present_idxs) < 6:
            return False

    if not present_idxs:
        if idx == 0:
            return True
        if idx == 1:
            stem_tail = str(current_q.get("text") or "").rstrip()
            if re.search(r"(?:\b(?:and|or|vs|between|with|both)|\(A\)|,|&)\s*$", stem_tail, re.IGNORECASE):
                return False
            # Never start option list at (B) unless explicit uppercase B) follows complete stem
            return bool(re.match(r"^\s*(?:[-*]\s+)?(?:\*{1,2})?B\)(?:\*{1,2})?\s+\S", raw_line))
        return False

    max_idx = max(present_idxs)
    if idx > max_idx + 2:
        return False
    return True


def detect_question_type(text: str, opts: dict[str, str], has_passage: bool) -> str:
    low = text.lower()
    present = sum(1 for v in opts.values() if str(v or "").strip())
    if has_passage and present >= 2:
        return "passage"
    if "assertion" in low and "reason" in low:
        return "assertion_reason"
    if re.search(r"\bmatch\s+(?:the\s+)?(?:following|columns?|lists?|pairs?|items?)\b", low) or re.search(
        r"\bcolumn\s*(?:i|1|a)\b[\s\S]{0,120}\bcolumn\s*(?:ii|2|b)\b", low
    ):
        return "match_following"
    if "true or false" in low or (opts.get("A", "").lower() == "true" and opts.get("B", "").lower() == "false"):
        return "true_false"
    if re.search(
        r"\b(?:one\s+or\s+more\s+(?:of\s+the\s+)?(?:options?|choices?|answers?|correct)|"
        r"more\s+than\s+one\s+(?:option|choice|answer|correct|is\s+correct|are\s+correct)|"
        r"multiple\s+correct|select\s+all\s+that\s+apply|choose\s+(?:all|more\s+than\s+one))\b",
        low,
    ):
        return "multiple_correct"
    present = sum(1 for v in opts.values() if v.strip())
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


def build_typed_metadata(
    qtype: str,
    q_text: str,
    raw_ans: str | None,
    explicit_kind: str | None = None,
) -> dict[str, Any]:
    """Build answer_kind, accepted_answers, abs_tol, rel_tol, blank_count, and normalized correct_option."""
    if qtype in OPEN_QUESTION_TYPES:
        return {
            "correct_option": None,
            "accepted_answers": [],
            "abs_tol": 0.0,
            "rel_tol": 0.0,
            "blank_count": 1,
            "answer_kind": "text",
        }
    blank_count = max(1, len(re.findall(r"_{3,}", q_text or ""))) if qtype == "fill_blank" else 1
    low = (q_text or "").lower()
    numeric_hint = qtype == "tita" and any(
        kw in low for kw in ("integer", "numerical", "value of", "find ", "calculate", "how many", "number of")
    )
    hint_kind: str | None = explicit_kind or ("number" if numeric_hint else None)
    if raw_ans and str(raw_ans).strip():
        parsed = parse_answer_key_expression(str(raw_ans), question_type=qtype, hint_answer_kind=hint_kind)
        return {
            "correct_option": parsed["correct_option"],
            "accepted_answers": parsed["accepted_answers"],
            "abs_tol": parsed["abs_tol"],
            "rel_tol": 0.0,
            "blank_count": max(blank_count, parsed["blank_count"]),
            "answer_kind": explicit_kind or parsed["answer_kind"],
        }
    return {
        "correct_option": None,
        "accepted_answers": [],
        "abs_tol": 0.0,
        "rel_tol": 0.0,
        "blank_count": blank_count,
        "answer_kind": hint_kind or "text",
    }


def parse_rubric_lines(lines: list[str]) -> list[dict[str, Any]]:
    """Parse Markdown rubric bullet lines into [{text, marks, keywords}]."""
    out: list[dict[str, Any]] = []
    for raw in lines:
        s = re.sub(r"^\s*[-*•]\s*", "", raw).strip()
        if not s:
            continue
        marks = 1.0
        keywords: list[str] = []
        if m_kw := re.search(r"(?:\[\s*keywords?\s*:\s*([^\]]+)\]|keywords?\s*:\s*([^\]\n]+))$", s, re.I):
            kw_raw = m_kw.group(1) or m_kw.group(2) or ""
            keywords = [k.strip() for k in re.split(r"[,;|]", kw_raw) if k.strip()]
            s = s[: m_kw.start()].strip(" -|;:")
        if m_mk := re.search(r"(?:^\[\s*(\d+(?:\.\d+)?)\s*(?:m|pts?|marks?)?\s*\]|\(\s*(\d+(?:\.\d+)?)\s*(?:m|pts?|marks?)\s*\)\s*$)", s, re.I):
            marks = float(m_mk.group(1) or m_mk.group(2))
            s = (s[: m_mk.start()] + " " + s[m_mk.end() :]).strip()
        elif m_tail_mk := re.search(r"(\d+(?:\.\d+)?)\s*(?:marks?|pts?|m)\s*$", s, re.I):
            marks = float(m_tail_mk.group(1))
            s = s[: m_tail_mk.start()].strip(" -:()")
        if s:
            out.append({"text": s, "marks": marks, "keywords": keywords[:30]})
    return out


def extract_figures_from_text(text: str, scope: str = "stem") -> list[dict[str, Any]]:
    """Extract ![alt](fig:KEY "caption") metadata entries cleanly."""
    figs: list[dict[str, Any]] = []
    for m in FIG_LINK_RE.finditer(text or ""):
        alt = (m.group(1) or "").strip()
        href = (m.group(2) or "").strip()
        caption = (m.group(3) or "").strip()
        key = href[4:].strip() if href.startswith("fig:") else href
        if key:
            figs.append({"asset_key": key, "alt": alt, "caption": caption, "scope": scope})
    return figs


def _apply_kv_tag(
    meta: dict[str, Any],
    key: str,
    val: str,
    q_num: int,
    errors: list[str],
    uses_v1_1_ref: list[bool],
    uses_v1_2_ref: list[bool],
) -> None:
    k = key.lower().strip()
    v = val.strip()
    if k in {"topic", "topic_path", "topicpath"}:
        if "/" in v:
            meta["topic_path"] = v[:300]
            meta["topic"] = v.split("/")[-1].strip()[:100] or "General"
            uses_v1_2_ref[0] = True
        else:
            meta["topic"] = v or "General"
    elif k == "difficulty":
        dc = v.title()
        if dc in {"Easy", "Medium", "Hard"}:
            meta["difficulty"] = dc
        else:
            errors.append(f"Q{q_num} invalid difficulty '{v}'")
    elif k == "type":
        uses_v1_1_ref[0] = True
        mapped = V1_TYPE_ALIAS_MAP.get(v.lower().replace("-", "_").replace(" ", "_"))
        if mapped:
            meta["explicit_type"] = mapped
            if mapped in OPEN_QUESTION_TYPES:
                uses_v1_2_ref[0] = True
        else:
            errors.append(f"Q{q_num} unknown question type tag '{v}'")
    elif k == "marks":
        uses_v1_1_ref[0] = True
        try:
            mv = float(v)
            if mv < 0:
                errors.append(f"Q{q_num} negative Marks value ({mv})")
            else:
                meta["marks_correct"] = mv
        except ValueError:
            errors.append(f"Q{q_num} invalid Marks tag '{v}'")
    elif k == "negative":
        uses_v1_1_ref[0] = True
        try:
            nv = float(v)
            if nv < 0:
                errors.append(f"Q{q_num} negative Negative tag ({nv})")
            else:
                meta["marks_negative"] = nv
        except ValueError:
            errors.append(f"Q{q_num} invalid Negative tag '{v}'")
    elif k == "tags":
        uses_v1_2_ref[0] = True
        meta["tags"] = [t.strip()[:60] for t in v.split(",") if t.strip()][:30]
    elif k == "year":
        uses_v1_2_ref[0] = True
        try:
            yr = int(v)
            if 1900 <= yr <= 2100:
                meta["year"] = yr
        except ValueError:
            errors.append(f"Q{q_num} invalid Year '{v}'")
    elif k == "source":
        uses_v1_2_ref[0] = True
        meta["source"] = v[:200] or None
    elif k in {"word_min", "wordmin"}:
        uses_v1_2_ref[0] = True
        try:
            meta["word_min"] = max(0, int(v))
        except ValueError:
            errors.append(f"Q{q_num} invalid WordMin '{v}'")
    elif k in {"word_max", "wordmax"}:
        uses_v1_2_ref[0] = True
        try:
            meta["word_max"] = max(1, int(v))
        except ValueError:
            errors.append(f"Q{q_num} invalid WordMax '{v}'")
    elif k in {"answer_kind", "answerkind"}:
        uses_v1_2_ref[0] = True
        ak = v.lower()
        if ak in {"number", "text", "tuple", "set", "matrix"}:
            meta["answer_kind"] = ak
        else:
            errors.append(f"Q{q_num} unknown AnswerKind '{v}'")
    elif k in {"format", "content_format"}:
        uses_v1_2_ref[0] = True
        if v.lower() in {"plain", "md"}:
            meta["explicit_format"] = v.lower()


def _parse_brace_attrs(raw_rest: str, meta: dict[str, Any], q_num: int, errors: list[str], u11: list[bool], u12: list[bool]) -> str:
    matches = list(BRACE_ATTR_BLOCK_RE.finditer(raw_rest))
    if not matches:
        return raw_rest
    for m in matches:
        block = m.group(1)
        for kv in BRACE_KV_RE.finditer(block):
            val = kv.group(2) if kv.group(2) is not None else (kv.group(3) if kv.group(3) is not None else (kv.group(4) or ""))
            _apply_kv_tag(meta, kv.group(1), val, q_num, errors, u11, u12)
    cleaned = BRACE_ATTR_BLOCK_RE.sub("", raw_rest)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return cleaned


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
        "total": total,
        "total_parsed": total,
        "total_detected": total,
        "duplicates": duplicates,
        "duplicate_numbers": duplicates,
        "missing_numbers": missing_numbers[:50],
        "incomplete_options": incomplete_options[:50],
        "incomplete_option_ids": incomplete_options[:50],
        "low_confidence_ids": low_conf[:50],
        "low_confidence_numbers": low_conf[:50],
        "snapshots": snapshots[:50],
        "snapshot_numbers": snapshots[:50],
        "summary_banner": summary,
        "has_issues": bool(duplicates or missing_numbers or incomplete_options or low_conf),
    }


def _update_fence_state(line: str, in_code_fence: str | None, in_math_fence: bool) -> tuple[str | None, bool, bool]:
    """Track fenced code blocks (``` or ~~~) and display math $$...$$ so internal lines aren't parsed as headers."""
    stripped = line.strip()
    is_fence_toggle = False
    if in_math_fence:
        if stripped.startswith("$$") or stripped.endswith("$$"):
            return in_code_fence, False, True
        return in_code_fence, True, False
    if in_code_fence:
        if stripped.startswith(in_code_fence):
            return None, in_math_fence, True
        return in_code_fence, in_math_fence, False
    if stripped.startswith("```"):
        return "```", in_math_fence, True
    if stripped.startswith("~~~"):
        return "~~~", in_math_fence, True
    if stripped.startswith("$$") and (len(stripped) == 2 or not stripped.endswith("$$")):
        return None, True, True
    return None, False, is_fence_toggle


def parse_v1_structured_lines(
    line_records: list[dict[str, Any]],
    source: str = "pdf",
    default_content_format: str | None = None,
) -> tuple[list[QuestionDict], dict[str, Any]]:
    """Shared structured parser core for V1, V1.1, and V1.2 across both PDF and Markdown inputs."""
    exam_meta: dict[str, Any] = {
        "title": None,
        "type": "1h",
        "total_questions": None,
        "marks_correct": 4.0,
        "marks_negative": 0.0,
    }
    questions: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    key_map: dict[int, str] = {}
    sol_map: dict[int, dict[str, Any]] = {}
    diagnostics: list[dict[str, Any]] = []

    section_stack: list[str] = ["General"]
    mode = "questions"  # questions | key | solutions
    uses_v1_1_ref = [False]
    uses_v1_2_ref = [False]
    in_legend = False
    tag_errors: list[str] = []

    current_q: dict[str, Any] | None = None
    current_opt: str | None = None
    q_submode: str = "body"  # body | option | model_answer | rubric | explanation

    active_group: dict[str, Any] | None = None
    active_group_range: tuple[int, int] | None = None
    in_passage = False
    in_group_fence = False
    passage_lines: list[str] = []
    group_title = ""
    group_q_range: tuple[int, int] | None = None

    current_sol_num: int | None = None
    current_sol_ans: str = ""
    current_sol_lines: list[str] = []
    current_sol_model: list[str] = []
    current_sol_rubric: list[str] = []
    current_sol_takeaway: str | None = None
    sol_submode: str = "exp"
    key_entries: list[dict[str, Any]] = []

    in_code_fence: str | None = None
    in_math_fence = False
    used_q_prefix = any(V1_QUESTION_RE.match(str(r.get("text") or "").strip()) for r in line_records)

    def _cur_subject() -> str:
        return section_stack[0] if section_stack else "General"

    def _cur_topic_path() -> str | None:
        clean = [s for s in section_stack if s and s != "General"]
        return " / ".join(clean) if len(clean) >= 2 else None

    def _cur_topic(default_val: str = "General") -> str:
        clean = [s for s in section_stack if s and s != "General"]
        return clean[-1] if len(clean) >= 2 else default_val

    def _flush_sol() -> None:
        nonlocal current_sol_num, current_sol_ans, current_sol_lines, current_sol_model, current_sol_rubric, current_sol_takeaway, sol_submode
        if current_sol_num is not None:
            sol_map[current_sol_num] = {
                "answer": current_sol_ans,
                "explanation": "\n".join(current_sol_lines).strip(),
                "model_answer": "\n".join(current_sol_model).strip() or None,
                "rubric": parse_rubric_lines(current_sol_rubric),
                "takeaway": current_sol_takeaway,
            }
        current_sol_num = None
        current_sol_ans = ""
        current_sol_lines = []
        current_sol_model = []
        current_sol_rubric = []
        current_sol_takeaway = None
        sol_submode = "exp"

    def _flush_group(title_override: str = "", explicit_range: tuple[int, int] | None = None) -> None:
        nonlocal in_passage, in_group_fence, active_group, active_group_range, passage_lines, group_title, group_q_range
        if (in_passage or in_group_fence) and passage_lines:
            content = "\n".join(passage_lines).strip()
            gid = f"grp_{len(groups) + 1}_{uuid.uuid4().hex[:6]}"
            fmt = detect_content_format([content], source=source)
            grp = {
                "group_id": gid,
                "title": (title_override or group_title or "").strip()[:200],
                "content": content,
                "content_format": fmt,
                "figures": extract_figures_from_text(content, scope="group"),
            }
            groups.append(grp)
            active_group = grp
            active_group_range = explicit_range or group_q_range
        in_passage = False
        in_group_fence = False
        passage_lines = []
        group_title = ""
        group_q_range = None

    def _flush_q() -> None:
        nonlocal current_q, current_opt, q_submode
        if current_q is not None:
            questions.append(current_q)
        current_q = None
        current_opt = None
        q_submode = "body"

    for rec in line_records:
        raw_line = str(rec.get("text") or "")
        line_no = int(rec.get("line_no") or 0)
        line = normalize_markdown_line(raw_line) if source != "pdf" else raw_line

        was_in_fence = bool(in_code_fence or in_math_fence)
        new_cf, new_mf, toggled = _update_fence_state(line, in_code_fence, in_math_fence)

        # Preserve inside fenced code/math blocks verbatim!
        if was_in_fence:
            in_code_fence, in_math_fence = new_cf, new_mf
            if mode == "questions":
                if in_passage or in_group_fence:
                    passage_lines.append(line)
                    rec["_assigned"] = "question"
                elif current_q is not None:
                    rec["_assigned"] = "question"
                    if q_submode == "model_answer":
                        current_q["model_answer_lines"].append(line)
                    elif current_opt is not None:
                        prev = current_q["options"].get(current_opt, "")
                        current_q["options"][current_opt] = f"{prev}\n{line}" if prev else line
                    else:
                        prev = current_q["text"]
                        current_q["text"] = f"{prev}\n{line}" if prev else line
            elif mode == "solutions" and current_sol_num is not None:
                rec["_assigned"] = "key_solution"
                if sol_submode == "model":
                    current_sol_model.append(line)
                else:
                    current_sol_lines.append(line)
            continue

        if toggled and (new_cf or new_mf):
            in_code_fence, in_math_fence = new_cf, new_mf
            if mode == "questions":
                if in_passage or in_group_fence:
                    passage_lines.append(line)
                    rec["_assigned"] = "question"
                elif current_q is not None:
                    rec["_assigned"] = "question"
                    if q_submode == "model_answer":
                        current_q["model_answer_lines"].append(line)
                    elif current_opt is not None:
                        prev = current_q["options"].get(current_opt, "")
                        current_q["options"][current_opt] = f"{prev}\n{line}" if prev else line
                    else:
                        prev = current_q["text"]
                        current_q["text"] = f"{prev}\n{line}" if prev else line
            elif mode == "solutions" and current_sol_num is not None:
                rec["_assigned"] = "key_solution"
                if sol_submode == "model":
                    current_sol_model.append(line)
                else:
                    current_sol_lines.append(line)
            continue

        stripped = line.strip()
        if not stripped:
            # Keep blank lines cleanly inside multi-paragraph solutions, model answers, groups, or stem paragraphs
            if mode == "questions":
                if (in_passage or in_group_fence) and passage_lines:
                    passage_lines.append("")
                elif current_q is not None and q_submode == "model_answer":
                    current_q["model_answer_lines"].append("")
                elif current_q is not None and current_opt is None and current_q["text"]:
                    current_q["text"] += "\n"
            elif mode == "solutions" and current_sol_num is not None:
                if sol_submode == "model" and current_sol_model:
                    current_sol_model.append("")
                elif sol_submode == "exp" and current_sol_lines:
                    current_sol_lines.append("")
            continue

        # Section switches for Answer Key & Solutions
        if V1_KEY_MARKER_RE.match(stripped):
            _flush_group()
            _flush_q()
            rec["_assigned"] = "header_footer"
            mode = "key"
            continue
        if V1_SOL_MARKER_RE.match(stripped):
            _flush_group()
            _flush_q()
            rec["_assigned"] = "header_footer"
            mode = "solutions"
            continue

        if mode == "questions":
            if source != "pdf" and re.match(r"^(?:---+|\*\*\*+|===+)\s*$", stripped):
                if current_q is not None and current_opt is not None:
                    current_opt = None
                rec["_assigned"] = "header_footer"
                continue
            if current_q is None and not in_group_fence and not in_passage:
                if re.match(r"^\s*HOW\s+TO\s+WRITE\s+QUESTIONS\b", stripped, re.I):
                    in_legend = True
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_FORMAT_RE.match(stripped):
                    in_legend = False
                    ver = m.group(1).strip()
                    if ver == "1.2":
                        uses_v1_2_ref[0] = True
                    elif ver != "1":
                        uses_v1_1_ref[0] = True
                    rec["_assigned"] = "header_footer"
                    continue
                if in_legend:
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_TITLE_RE.match(stripped):
                    exam_meta["title"] = m.group(1).strip()
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_EXAM_TYPE_RE.match(stripped):
                    exam_meta["type"] = map_exam_type(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_TOTAL_RE.match(stripped):
                    exam_meta["total_questions"] = int(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_MARKS_RE.match(stripped):
                    exam_meta["marks_correct"] = float(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_NEG_RE.match(stripped):
                    exam_meta["marks_negative"] = float(m.group(1))
                    rec["_assigned"] = "header_footer"
                    continue
                if m := V1_HEADER_SUBMIT_UNLOCK_RE.match(stripped):
                    exam_meta["submit_unlock_minutes"] = max(0, int(m.group(1)))
                    rec["_assigned"] = "header_footer"
                    continue

            # :::group ... :::
            if in_group_fence and GROUP_FENCE_END_RE.match(stripped):
                _flush_group()
                rec["_assigned"] = "question"
                continue
            if gm := GROUP_FENCE_START_RE.match(stripped):
                _flush_group()
                _flush_q()
                uses_v1_2_ref[0] = True
                in_group_fence = True
                passage_lines = []
                active_group = None
                group_q_range = None
                attr_str = (gm.group(1) or "").strip()
                t_m = re.search(r"title\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|(\S+))", attr_str, re.I)
                group_title = (t_m.group(1) or t_m.group(2) or t_m.group(3) or "").strip() if t_m else attr_str
                if rm := PASSAGE_RANGE_RE.search(attr_str):
                    group_q_range = (int(rm.group(1)), int(rm.group(2)))
                rec["_assigned"] = "question"
                continue

            # Markdown headings & SECTION: lines
            if m := V1_SECTION_RE.match(stripped):
                _flush_group()
                _flush_q()
                active_group = None
                section_stack = [m.group(1).strip() or "General"]
                rec["_assigned"] = "header_footer"
                continue

            if source != "pdf" and (hm := MD_HEADING_RE.match(stripped)):
                level = len(hm.group(1))
                hd_text = hm.group(2).strip()
                if level == 1 and not exam_meta["title"] and current_q is None:
                    exam_meta["title"] = hd_text
                    rec["_assigned"] = "header_footer"
                    continue
                _flush_group()
                _flush_q()
                active_group = None
                if level <= 2:
                    section_stack = [hd_text or "General"]
                elif level == 3:
                    section_stack = [section_stack[0] if section_stack else "General", hd_text]
                    uses_v1_2_ref[0] = True
                else:
                    base = section_stack[:2] if len(section_stack) >= 2 else [section_stack[0] if section_stack else "General", "General"]
                    section_stack = base + [hd_text]
                    uses_v1_2_ref[0] = True
                rec["_assigned"] = "header_footer"
                continue

            if pm := PASSAGE_HEADER_RE.match(stripped):
                _flush_q()
                in_passage = True
                passage_lines = []
                active_group = None
                group_title = ""
                group_q_range = None
                if rm := PASSAGE_RANGE_RE.search(stripped):
                    group_q_range = (int(rm.group(1)), int(rm.group(2)))
                rest = (pm.group(1) or "").strip()
                if rest:
                    passage_lines.append(rest)
                rec["_assigned"] = "question"
                uses_v1_1_ref[0] = True
                continue

            qm = V1_QUESTION_RE.match(stripped)
            # Do not split DI quarter labels like "Q4: 80." wrapped to start of a line mid-stem
            if (
                qm
                and current_q is not None
                and current_opt is None
                and re.match(r"^Q\d{1,2}\s*:", stripped, re.IGNORECASE)
            ):
                cand_q = int(qm.group(1) or qm.group(2))
                prev_stem = current_q.get("text") or ""
                if cand_q < current_q["number"] and cand_q <= 4 and re.search(r"\bQ[1-3]\s*:", prev_stem, re.IGNORECASE):
                    qm = None
            if not qm and not used_q_prefix and (bm := BARE_NUM_QUESTION_RE.match(stripped)):
                bnum = int(bm.group(1))
                # Do not split inner numbered sub-statements (e.g. 1. / 2. / 3. inside a stem before options)
                is_inner_stem_num = (
                    current_q is not None
                    and current_opt is None
                    and (
                        bnum <= current_q["number"]
                        or (bnum > current_q["number"] and bool(re.search(r"(?:^|\n)\s*(?:1\.|\(1\))\s+", current_q.get("text") or "")))
                    )
                )
                if not is_inner_stem_num and (
                    current_q is None
                    or bnum == current_q["number"] + 1
                    or (bnum > current_q["number"] and current_opt is not None)
                ):
                    qm = bm
            if qm:
                _flush_group()
                _flush_q()
                rec["_assigned"] = "question"
                if qm.re is BARE_NUM_QUESTION_RE:
                    q_num = int(qm.group(1))
                    raw_rest = (qm.group(2) or "").strip()
                else:
                    q_num = int(qm.group(1) or qm.group(2))
                    raw_rest = (qm.group(3) or "").strip()

                meta_q: dict[str, Any] = {
                    "topic": _cur_topic("General"),
                    "topic_path": _cur_topic_path(),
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
                for tm in V1_TAG_RE.finditer(raw_rest):
                    _apply_kv_tag(meta_q, tm.group(1), tm.group(2), q_num, tag_errors, uses_v1_1_ref, uses_v1_2_ref)
                cleaned_rest = V1_TAG_RE.sub("", raw_rest).strip()
                cleaned_rest = _parse_brace_attrs(cleaned_rest, meta_q, q_num, tag_errors, uses_v1_1_ref, uses_v1_2_ref)
                q_text, fmt_issues = extract_format_issues(cleaned_rest)

                g_id = None
                p_txt = None
                p_id = None
                if active_group:
                    if active_group_range is None or (active_group_range[0] <= q_num <= active_group_range[1]):
                        g_id = active_group["group_id"]
                        p_txt = active_group["content"]
                        p_id = g_id

                current_q = {
                    "number": q_num,
                    "source_number": q_num,
                    "subject": _cur_subject(),
                    "topic": meta_q["topic"],
                    "topic_path": meta_q["topic_path"],
                    "tags": meta_q["tags"],
                    "year": meta_q["year"],
                    "source": meta_q["source"],
                    "word_min": meta_q["word_min"],
                    "word_max": meta_q["word_max"],
                    "answer_kind": meta_q["answer_kind"],
                    "explicit_format": meta_q["explicit_format"],
                    "difficulty": meta_q["difficulty"],
                    "explicit_type": meta_q["explicit_type"],
                    "marks_correct": meta_q["marks_correct"],
                    "marks_negative": meta_q["marks_negative"],
                    "passage": p_txt,
                    "passage_id": p_id,
                    "group_id": g_id,
                    "text": q_text,
                    "options": {},
                    "opt_raw_lines": [],
                    "opt_has_lower": False,
                    "dup_opts": set(),
                    "opt_style": "alpha",
                    "model_answer_lines": [],
                    "rubric_lines": [],
                    "inline_explanation_lines": [],
                    "takeaway": None,
                    "inline_answer": None,
                    "format_issues": fmt_issues,
                    "page_number": rec.get("page", 1),
                    "line_no": line_no,
                    "y0": rec.get("y0", 0.0),
                    "y1": rec.get("y1", 0.0),
                }
                current_opt = None
                q_submode = "body"
                continue

            if in_passage or in_group_fence:
                passage_lines.append(line if source != "pdf" else stripped)
                rec["_assigned"] = "question"
                continue

            if current_q is not None:
                rec["_assigned"] = "question"
                clean_line, fmt_issues = extract_format_issues(stripped)
                if fmt_issues:
                    current_q["format_issues"].extend(fmt_issues)
                if not clean_line:
                    continue

                if ma := MODEL_ANSWER_HDR_RE.match(clean_line):
                    q_submode = "model_answer"
                    current_opt = None
                    uses_v1_2_ref[0] = True
                    if ma.group(1).strip():
                        current_q["model_answer_lines"].append(ma.group(1).strip())
                    continue
                if rb := RUBRIC_HDR_RE.match(clean_line):
                    q_submode = "rubric"
                    current_opt = None
                    uses_v1_2_ref[0] = True
                    if rb.group(1).strip():
                        current_q["rubric_lines"].append(rb.group(1).strip())
                    continue
                if exm := EXPLANATION_HDR_RE.match(clean_line):
                    q_submode = "explanation"
                    current_opt = None
                    if exm.group(1).strip():
                        current_q["inline_explanation_lines"].append(exm.group(1).strip())
                    continue

                if q_submode == "model_answer":
                    current_q["model_answer_lines"].append(line if source != "pdf" else clean_line)
                    continue
                if q_submode == "rubric":
                    current_q["rubric_lines"].append(clean_line)
                    continue
                if q_submode == "explanation":
                    exp_line = line if source != "pdf" else clean_line
                    current_q["inline_explanation_lines"].append(exp_line)
                    if not current_q.get("takeaway") and (tkm := AUTHOR_TAKEAWAY_RE.match(clean_line)):
                        current_q["takeaway"] = re.sub(r"\s+", " ", (tkm.group(2) or "").strip())[:300] or None
                    continue
                if tkm := AUTHOR_TAKEAWAY_RE.match(clean_line):
                    q_submode = "explanation"
                    current_opt = None
                    current_q["inline_explanation_lines"].append(line if source != "pdf" else clean_line)
                    if not current_q.get("takeaway"):
                        current_q["takeaway"] = extract_author_takeaway(clean_line)
                    continue

                if current_opt is None and (BRACE_ATTR_BLOCK_RE.search(clean_line) or V1_TAG_RE.search(clean_line)):
                    meta_cont = {
                        "topic": current_q["topic"],
                        "topic_path": current_q["topic_path"],
                        "tags": list(current_q["tags"]),
                        "year": current_q["year"],
                        "source": current_q["source"],
                        "word_min": current_q["word_min"],
                        "word_max": current_q["word_max"],
                        "answer_kind": current_q["answer_kind"],
                        "explicit_format": current_q["explicit_format"],
                        "difficulty": current_q["difficulty"],
                        "explicit_type": current_q["explicit_type"],
                        "marks_correct": current_q["marks_correct"],
                        "marks_negative": current_q["marks_negative"],
                    }
                    for tm in V1_TAG_RE.finditer(clean_line):
                        _apply_kv_tag(meta_cont, tm.group(1), tm.group(2), current_q["number"], tag_errors, uses_v1_1_ref, uses_v1_2_ref)
                    clean_line = V1_TAG_RE.sub("", clean_line).strip()
                    clean_line = _parse_brace_attrs(clean_line, meta_cont, current_q["number"], tag_errors, uses_v1_1_ref, uses_v1_2_ref)
                    for mk in ("topic", "topic_path", "tags", "year", "source", "word_min", "word_max", "answer_kind", "explicit_format", "difficulty", "explicit_type", "marks_correct", "marks_negative"):
                        current_q[mk] = meta_cont[mk]
                    if not clean_line:
                        continue

                if m := V1_OPTION_RE.match(clean_line):
                    opt_key = (m.group(1) or m.group(2)).upper()
                    is_lower_opt = bool(m.group(2) and m.group(2).islower())
                    if is_plausible_alpha_option(current_q, opt_key, clean_line):
                        opt_val = m.group(3).strip()
                        # If stem parts/statements were tentatively parsed as options (e.g. (a)..(d) sentence chunks)
                        # and real uppercase options (A) a, B) b) begin below, fold prior lines cleanly back into stem!
                        should_demote = False
                        if opt_key in current_q["options"] and len(current_q["options"]) >= 2 and current_q.get("opt_raw_lines"):
                            if current_q.get("opt_has_lower") and not is_lower_opt:
                                should_demote = True
                            elif not is_lower_opt and opt_key == "A" and re.match(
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
                                prev_t = current_q["text"]
                                current_q["text"] = f"{prev_t}\n{demoted}".strip() if prev_t else demoted
                            current_q["options"] = {}
                            current_q["opt_raw_lines"] = []
                            current_q["opt_has_lower"] = False
                            current_q["dup_opts"] = set()
                            current_opt = None
                        if opt_key in current_q["options"]:
                            current_q["dup_opts"].add(opt_key)
                        current_q["options"][opt_key] = opt_val
                        current_q.setdefault("opt_raw_lines", []).append(clean_line)
                        if is_lower_opt:
                            current_q["opt_has_lower"] = True
                        current_opt = opt_key
                        q_submode = "option"
                        current_q["y1"] = max(current_q["y1"], rec.get("y1", 0.0))
                        continue

                if current_opt is not None:
                    prev = current_q["options"].get(current_opt, "")
                    current_q["options"][current_opt] = f"{prev}\n{clean_line}".strip()
                    current_q.setdefault("opt_raw_lines", []).append(clean_line)
                else:
                    prev = current_q["text"]
                    current_q["text"] = f"{prev}\n{clean_line}".strip() if prev else clean_line
                current_q["y1"] = max(current_q["y1"], rec.get("y1", 0.0))

        elif mode == "key":
            parsed_line = parse_key_entries([stripped])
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
            elif m := V1_KEY_LINE_RE.match(stripped):
                rec["_assigned"] = "key_solution"
                key_raw = m.group(2).strip()
                if re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", key_raw):
                    parts = [p.strip().upper() for p in key_raw.split(",") if p.strip()]
                    key_raw = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                knum = int(m.group(1))
                key_map[knum] = key_raw
                key_entries.append({"index": len(key_entries), "key_num": knum, "raw_answer": key_raw})

        elif mode == "solutions":
            if m := V1_SOL_LINE_RE.match(stripped):
                _flush_sol()
                rec["_assigned"] = "key_solution"
                current_sol_num = int(m.group(1))
                if m.group(2) is not None:
                    sol_raw = m.group(2).strip()
                    if re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", sol_raw):
                        parts = [p.strip().upper() for p in sol_raw.split(",") if p.strip()]
                        sol_raw = ",".join(sorted(set(parts), key=OPTION_LETTERS.index))
                    current_sol_ans = sol_raw
                    rest = (m.group(3) or "").strip()
                    if rest:
                        current_sol_lines.append(rest)
                else:
                    rest = (m.group(4) or "").strip()
                    if rest:
                        current_sol_lines.append(rest)
            elif current_sol_num is not None:
                rec["_assigned"] = "key_solution"
                if ma := MODEL_ANSWER_HDR_RE.match(stripped):
                    sol_submode = "model"
                    uses_v1_2_ref[0] = True
                    if ma.group(1).strip():
                        current_sol_model.append(ma.group(1).strip())
                elif rb := RUBRIC_HDR_RE.match(stripped):
                    sol_submode = "rubric"
                    uses_v1_2_ref[0] = True
                    if rb.group(1).strip():
                        current_sol_rubric.append(rb.group(1).strip())
                elif sol_submode == "model":
                    current_sol_model.append(line if source != "pdf" else stripped)
                elif sol_submode == "rubric":
                    current_sol_rubric.append(stripped)
                else:
                    if not current_sol_takeaway and (tkm := AUTHOR_TAKEAWAY_RE.match(stripped)):
                        current_sol_takeaway = extract_author_takeaway(stripped)
                    current_sol_lines.append(line if source != "pdf" else stripped)

    _flush_group()
    _flush_q()
    _flush_sol()

    if in_code_fence:
        diagnostics.append({"line": len(line_records), "severity": "error", "message": f"Unclosed code fence ({in_code_fence})."})
    if in_math_fence:
        diagnostics.append({"line": len(line_records), "severity": "error", "message": "Unclosed $$ display math block."})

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

    uses_v1_1 = uses_v1_1_ref[0]
    uses_v1_2 = uses_v1_2_ref[0]

    for q in questions:
        qn = q["number"]
        qlno = q.get("line_no") or 1
        q_text_clean, stem_issues = extract_format_issues(q["text"].rstrip())
        q_text_clean, ext_yr, ext_src = extract_pyq_metadata(q_text_clean, q.get("year"), q.get("source"))
        q["year"] = ext_yr
        q["source"] = ext_src
        q["text"] = q_text_clean
        if stem_issues:
            q.setdefault("format_issues", []).extend(stem_issues)
        opt_keys_list = list(q["options"].keys())
        for idx_ok, ok in enumerate(opt_keys_list):
            ok_clean, ok_issues = extract_format_issues(q["options"][ok])
            if idx_ok == len(opt_keys_list) - 1:
                ok_clean, opt_yr, opt_src = extract_pyq_metadata(ok_clean, q.get("year"), q.get("source"))
                q["year"] = opt_yr
                q["source"] = opt_src
            q["options"][ok] = ok_clean
            if ok_issues:
                q.setdefault("format_issues", []).extend(ok_issues)

        opts, opt_warnings, opt_issue = normalize_option_dict(q["options"], q.get("dup_opts"))
        explicit_t = q.get("explicit_type")
        qtype = explicit_t or detect_question_type(q["text"], opts, bool(q.get("group_id")))
        if qtype == "single_correct" and not opts:
            if q.get("model_answer_lines") or q.get("rubric_lines") or (qn in sol_map and (sol_map[qn].get("model_answer") or sol_map[qn].get("rubric"))):
                qtype = "long_answer" if (q.get("word_min") or 0) >= 50 else "short_answer"
                uses_v1_2 = True
            elif qn in key_map and not re.match(r"^[A-Ja-j](?:\s*,\s*[A-Ja-j])*$", key_map[qn]):
                qtype = "tita"
        if qtype == "true_false" and len(opts) < 2:
            opts = {"A": "True", "B": "False"}
            opt_warnings, opt_issue = [], False
        if qtype not in CHOICE_QTYPES or len(opts) != 4:
            uses_v1_1 = True
        if qn in key_map and any(sym in key_map[qn] for sym in ("±", "+/-", "|", ";;", ";unordered", "[SigFigs:")):
            uses_v1_1 = True

        q["_norm_opts"] = opts
        q["_qtype"] = qtype
        q["_warnings"] = opt_warnings
        q["_opt_issue"] = opt_issue
        if qtype in CHOICE_QTYPES and opt_issue:
            msg = f"Q{qn} {'; '.join(opt_warnings)}"
            errors.extend(f"Q{qn} {w}" for w in opt_warnings)
            diagnostics.append({"line": qlno, "severity": "error", "message": msg})
        if qtype not in CHOICE_QTYPES and opts:
            msg = f"Q{qn} {qtype} question should not define letter options ({', '.join(opts.keys())})"
            errors.append(msg)
            diagnostics.append({"line": qlno, "severity": "error", "message": msg})

        if qtype == "fill_blank" and qn in key_map:
            text_blanks = len(re.findall(r"_{3,}", q["text"]))
            parsed_fill = parse_answer_key_expression(key_map[qn], question_type="fill_blank")
            if not parsed_fill["accepted_answers"]:
                errors.append(f"Q{qn} missing valid fill_blank answer key")
            elif text_blanks > 1 and parsed_fill["blank_count"] != text_blanks:
                errors.append(f"Q{qn} fill_blank text has {text_blanks} blanks but answer key specifies {parsed_fill['blank_count']}")
        if qtype == "tita" and qn in key_map:
            parsed_tita = parse_answer_key_expression(key_map[qn], question_type="tita", hint_answer_kind=q.get("answer_kind"))
            if not parsed_tita["accepted_answers"]:
                errors.append(f"Q{qn} missing valid TITA answer key")
        if key_map and qn not in key_map and qtype not in OPEN_QUESTION_TYPES:
            errors.append(f"Missing answer key for Q{qn}")
        elif qn in key_map and qtype in CHOICE_QTYPES:
            if normalize_parsed_answer(key_map[qn], qtype, opts, had_numeric_labels=False) is None:
                errors.append(f"Q{qn} answer key ({key_map[qn]}) is outside question options ({', '.join(opts.keys())})")
        if sol_map and qn not in sol_map and not q.get("inline_explanation_lines") and not q.get("model_answer_lines"):
            errors.append(f"Missing solution for Q{qn}")
        if qn in key_map and qn in sol_map and sol_map[qn].get("answer") and qtype not in OPEN_QUESTION_TYPES:
            sol_ans = sol_map[qn]["answer"]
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

        # Validate alt text & JSON specs for diagnostics
        for fg in extract_figures_from_text(q["text"], "stem"):
            if not fg["alt"]:
                diagnostics.append({"line": qlno, "severity": "warning", "message": f"Q{qn} figure '{fg['asset_key']}' is missing alt text."})
        for blk_kind, raw_spec in re.findall(r"```(chart|graph|confusion)\s*\n([\s\S]*?)```", q["text"]):
            try:
                parsed_json = json.loads(raw_spec)
                if blk_kind == "chart" and len(parsed_json.get("datasets", [{}])[0].get("data", [])) > 2000:
                    diagnostics.append({"line": qlno, "severity": "error", "message": f"Q{qn} chart exceeds 2,000 points limit."})
            except Exception as exc:
                diagnostics.append({"line": qlno, "severity": "error", "message": f"Q{qn} malformed {blk_kind} JSON: {exc}"})

    # For pure Markdown without explicit === ANSWER KEY ===/=== SOLUTIONS === sections, missing key_map/sol_map is warning not fatal V1 error
    if source == "pdf":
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
        sol_entry = sol_map.get(qn, {})
        raw_ans = key_map.get(qn) or (sol_entry.get("answer") or None)

        if qtype in CHOICE_QTYPES:
            correct = normalize_parsed_answer(raw_ans, qtype, opts, had_numeric_labels=False)
            typed_meta = {
                "answer_kind": "text",
                "accepted_answers": [],
                "abs_tol": 0.0,
                "rel_tol": 0.0,
                "blank_count": 1,
            }
        else:
            typed_meta = build_typed_metadata(qtype, q["text"], raw_ans, explicit_kind=q.get("answer_kind"))
            correct = typed_meta["correct_option"]

        explanation = "\n".join(q.get("inline_explanation_lines") or []).strip() or (sol_entry.get("explanation") or "")
        model_answer = "\n".join(q.get("model_answer_lines") or []).strip() or sol_entry.get("model_answer") or None
        takeaway = (
            (q.get("takeaway") or "").strip()
            or (sol_entry.get("takeaway") or "").strip()
            or extract_author_takeaway(explanation)
            or extract_author_takeaway(model_answer or "")
            or extract_author_takeaway(q["text"])
            or ""
        )[:300] or None
        rubric = parse_rubric_lines(q.get("rubric_lines") or []) or (sol_entry.get("rubric") or [])

        marks_c = q.get("marks_correct")
        if marks_c is None and rubric:
            rub_sum = round(sum(float(r.get("marks") or 0.0) for r in rubric), 4)
            if rub_sum > 0:
                marks_c = rub_sum

        cfmt = detect_content_format(
            [q["text"], explanation, model_answer or "", *opts.values()],
            source=source,
            explicit_format=default_content_format or q.get("explicit_format"),
        )

        figs = (
            extract_figures_from_text(q["text"], "stem")
            + extract_figures_from_text(explanation, "explanation")
            + extract_figures_from_text(model_answer or "", "model_answer")
        )
        for ok_k, ok_v in opts.items():
            for fg in extract_figures_from_text(ok_v, "option"):
                fg["option_key"] = ok_k
                figs.append(fg)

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
            msg_dup = f"Duplicate question number Q{qn} in source document."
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
                "answer_source": ("pdf_unverified" if (correct and source == "pdf") else ("verified" if correct else "manual")),
                **typed_meta,
                "marks_correct": marks_c,
                "marks_negative": q.get("marks_negative"),
                "explanation": explanation,
                "takeaway": takeaway,
                "subject": q["subject"],
                "topic": q["topic"],
                "topic_path": q.get("topic_path"),
                "tags": q.get("tags") or [],
                "year": q.get("year"),
                "source": q.get("source"),
                "content_format": cfmt,
                "model_answer": model_answer or "",
                "rubric": rubric,
                "word_min": q.get("word_min"),
                "word_max": q.get("word_max"),
                "figures": figs,
                "group_id": q.get("group_id"),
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

    fmt_label = "v1.2" if uses_v1_2 else ("v1.1" if uses_v1_1 else "v1")
    ok_banner = "Format V1.2 verified" if uses_v1_2 else ("Format V1.1 verified" if uses_v1_1 else "Format V1 verified")
    banner = ok_banner if not errors else "; ".join(errors[:8])
    meta = {
        "format": fmt_label,
        "exam_meta": exam_meta,
        "groups": groups,
        "validation_banner": banner,
        "v1_errors": errors,
        "diagnostics": diagnostics,
        "has_answer_key": bool(key_map) or any(bool(q.get("model_answer") or q.get("rubric")) for q in normalized_qs),
        "has_solutions": bool(sol_map) or any(bool(q.get("explanation") or q.get("model_answer")) for q in normalized_qs),
        "key_entries": key_entries,
        "question_bounds": [
            {"number": q["number"], "page": q.get("page_number", 1), "y0": q.get("y0", 0.0), "y1": q.get("y1", 0.0)}
            for q in questions
        ],
    }
    return normalized_qs, meta


def check_markdown_diagnostics(markdown_text: str) -> dict[str, Any]:
    """Run live validation check on Markdown/V1.2 paper returning line-numbered errors & warnings."""
    raw_lines = str(markdown_text or "").splitlines()
    recs = [
        {"text": ln, "line_no": idx + 1, "page": 1, "x0": 0.0, "y0": float(idx * 14), "x1": 500.0, "y1": float(idx * 14 + 12)}
        for idx, ln in enumerate(raw_lines)
    ]
    questions, meta = parse_v1_structured_lines(recs, source="markdown")
    diags = list(meta.get("diagnostics") or [])
    for err in meta.get("v1_errors") or []:
        if not any(err in d["message"] for d in diags):
            diags.append({"line": 1, "severity": "warning", "message": err})
    return {
        "ok": len([d for d in diags if d["severity"] == "error"]) == 0 and len(questions) > 0,
        "question_count": len(questions),
        "format": meta.get("format"),
        "banner": meta.get("validation_banner"),
        "diagnostics": diags[:50],
    }


MAX_PDF_PAGES = 200


def repair_stored_question_metadata(q_row: Any) -> bool:
    """Safely extract unparsed inline {key=val} / PYQ metadata & trim trailing '---' separators on an existing Question row."""
    changed = False
    raw_txt = str(getattr(q_row, "text", "") or "")
    if not raw_txt:
        return False

    meta: dict[str, Any] = {
        "topic": getattr(q_row, "topic", "General") or "General",
        "topic_path": getattr(q_row, "topic_path", None),
        "tags": [],
        "year": getattr(q_row, "year", None),
        "source": getattr(q_row, "source", None),
        "word_min": getattr(q_row, "word_min", None),
        "word_max": getattr(q_row, "word_max", None),
        "answer_kind": getattr(q_row, "answer_kind", None),
        "explicit_format": None,
        "difficulty": getattr(q_row, "difficulty", None),
        "explicit_type": None,
        "marks_correct": getattr(q_row, "marks_correct", None),
        "marks_negative": getattr(q_row, "marks_negative", None),
    }
    try:
        cur_tags = json.loads(getattr(q_row, "tags_json", "[]") or "[]")
        if isinstance(cur_tags, list):
            meta["tags"] = [str(t) for t in cur_tags if str(t).strip()]
    except Exception:
        pass

    u11, u12, errs = [False], [False], []
    cleaned = raw_txt
    if V1_TAG_RE.search(cleaned) or BRACE_ATTR_BLOCK_RE.search(cleaned):
        for tm in V1_TAG_RE.finditer(cleaned):
            _apply_kv_tag(meta, tm.group(1), tm.group(2), int(getattr(q_row, "number", 1) or 1), errs, u11, u12)
        cleaned = V1_TAG_RE.sub("", cleaned).strip()
        cleaned = _parse_brace_attrs(cleaned, meta, int(getattr(q_row, "number", 1) or 1), errs, u11, u12)

    cleaned_pyq, pyq_yr, pyq_src = extract_pyq_metadata(cleaned, meta["year"], meta["source"])
    meta["year"] = pyq_yr
    meta["source"] = pyq_src

    try:
        opts = json.loads(getattr(q_row, "options_json", "{}") or "{}")
    except Exception:
        opts = {}
    opts_changed = False
    if isinstance(opts, dict):
        for ok in list(opts.keys()):
            ov = str(opts.get(ok) or "")
            ov_clean = re.sub(r"(?:\r?\n\s*(?:---+|\*\*\*+|===+)\s*)+$", "", ov).strip()
            if ov_clean != ov:
                opts[ok] = ov_clean
                opts_changed = True

    if cleaned_pyq != raw_txt:
        q_row.text = cleaned_pyq
        changed = True
    if opts_changed:
        q_row.options_json = json.dumps(opts, ensure_ascii=False)
        changed = True
    if meta["tags"] and json.dumps(meta["tags"], ensure_ascii=False) != (getattr(q_row, "tags_json", None) or "[]"):
        q_row.tags_json = json.dumps(meta["tags"], ensure_ascii=False)
        changed = True
    if meta["year"] is not None and meta["year"] != getattr(q_row, "year", None):
        q_row.year = meta["year"]
        changed = True
    if meta["source"] and meta["source"] != getattr(q_row, "source", None):
        q_row.source = meta["source"]
        changed = True
    if meta["marks_correct"] is not None and meta["marks_correct"] != getattr(q_row, "marks_correct", None):
        q_row.marks_correct = meta["marks_correct"]
        changed = True
    if meta["marks_negative"] is not None and meta["marks_negative"] != getattr(q_row, "marks_negative", None):
        q_row.marks_negative = meta["marks_negative"]
        changed = True
    if meta["word_min"] is not None and meta["word_min"] != getattr(q_row, "word_min", None):
        q_row.word_min = meta["word_min"]
        changed = True
    if meta["word_max"] is not None and meta["word_max"] != getattr(q_row, "word_max", None):
        q_row.word_max = meta["word_max"]
        changed = True
    if meta["explicit_type"] and meta["explicit_type"] != getattr(q_row, "question_type", None):
        # Honor explicit tag from metadata (e.g., {type=mcq} -> single_correct, {type=tita} -> tita)
        if not (meta["explicit_type"] == "single_correct" and getattr(q_row, "question_type", None) == "passage" and getattr(q_row, "passage", None)):
            q_row.question_type = meta["explicit_type"]
            changed = True
    elif getattr(q_row, "question_type", None) in {"multiple_correct", "match_following"} and isinstance(opts, dict) and sum(1 for v in opts.values() if str(v).strip()) >= 2:
        re_detected = detect_question_type(cleaned_pyq, opts, bool(getattr(q_row, "passage", None)))
        if re_detected == "single_correct" and "," not in str(getattr(q_row, "correct_option", "") or ""):
            q_row.question_type = "single_correct"
            changed = True
    if meta["answer_kind"] and meta["answer_kind"] != getattr(q_row, "answer_kind", None):
        q_row.answer_kind = meta["answer_kind"]
        changed = True
    return changed


def validate_user_upload_path(upload_root: Any, user_id: int, rel_path: str | None):
    """Validate rel_path is relative, has no '..', and resolves inside upload_root/<user_id>/."""
    from pathlib import Path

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


def _enrich_pie_chart_group(content: str, title: str = "") -> str | None:
    """Append a ```chart pie spec to a pie-chart DI group that has a Markdown table with a percentage column."""
    import json

    raw = (content or "").strip()
    combined = f"{title or ''}\n{raw}".lower()
    if not raw or "pie chart" not in combined or "```chart" in raw:
        return None
    lines = [ln.strip() for ln in raw.splitlines()]
    sep_re = re.compile(r"^\|(?:\s*:?-+:?\s*\|){2,}\s*$")
    for idx in range(len(lines) - 2):
        if not (lines[idx].startswith("|") and sep_re.match(lines[idx + 1])):
            continue
        hdr_cells = [c.strip() for c in lines[idx].strip("|").split("|")]
        ncols = len(hdr_cells)
        if ncols < 2:
            continue
        rows_cells: list[list[str]] = []
        r = idx + 2
        while r < len(lines) and lines[r].startswith("|"):
            cells = [c.strip() for c in lines[r].strip("|").split("|")]
            if len(cells) != ncols:
                break
            rows_cells.append(cells)
            r += 1
        if len(rows_cells) < 3 or len(rows_cells) > 12:
            continue
        labels = [rc[0][:60] for rc in rows_cells]
        if any(not lb for lb in labels):
            continue
        # Find a column (preferring columns with '%' in header or cells) whose positive values sum to ~100
        chosen_col: int | None = None
        chosen_vals: list[float] = []
        for col_idx in range(1, ncols):
            parsed_vals: list[float] = []
            saw_pct = "%" in hdr_cells[col_idx].lower()
            valid = True
            for rc in rows_cells:
                num_m = re.match(r"^(-?\d+(?:\.\d+)?)\s*(%?)$", rc[col_idx])
                if not num_m:
                    valid = False
                    break
                if num_m.group(2) == "%":
                    saw_pct = True
                val = float(num_m.group(1))
                if val <= 0:
                    valid = False
                    break
                parsed_vals.append(val)
            if valid and 95.0 <= sum(parsed_vals) <= 105.0 and (saw_pct or chosen_col is None):
                chosen_col = col_idx
                chosen_vals = parsed_vals
                if saw_pct:
                    break
        if chosen_col is None:
            continue
        chart_title = (title or "").strip()[:120]
        if not chart_title:
            for prev in lines[:idx]:
                cand = re.sub(r"^[#>*\-\s]+", "", prev).strip()
                if cand:
                    chart_title = cand[:120]
                    break
        chart_spec = {
            "type": "pie",
            "title": chart_title or f"{hdr_cells[0]} ({hdr_cells[chosen_col]})",
            "labels": labels,
            "datasets": [{"label": (hdr_cells[chosen_col][:60] or "Share"), "data": chosen_vals}],
        }
        return raw + "\n\n```chart\n" + json.dumps(chart_spec, ensure_ascii=False) + "\n```"
    return None


def backfill_missing_question_groups(upload_folder: str | None = None) -> dict[str, int]:
    """Backfill missing QuestionGroup rows, sync Question.passage, enrich pie DI tables, attach PDF figures, and recover clear keys."""
    import json
    from pathlib import Path

    from models import Attempt, Exam, Question, QuestionGroup, db

    stats = {
        "groups_created": 0,
        "passages_synced": 0,
        "questions_linked": 0,
        "pie_charts_added": 0,
        "answers_recovered": 0,
        "diagrams_attached": 0,
    }
    if upload_folder:
        up_root = Path(upload_folder)
        pdf_exams = Exam.query.filter(Exam.deleted_at.is_(None), Exam.source == "pdf").order_by(Exam.id).all()
        for ex in pdf_exams:
            ex_qs = Question.query.filter_by(exam_id=ex.id, deleted_at=None).order_by(Question.number, Question.id).all()
            if not ex_qs:
                continue
            needs_diag = any(
                not q.image_path and ("figure below" in (q.text or "").lower() or "shown in the figure" in (q.text or "").lower() or "following figure" in (q.text or "").lower())
                for q in ex_qs
            )
            has_q4_split = any(
                isinstance(q.options, dict) and len(q.options) == 0 and re.search(r"Q1\s*:.*Q2\s*:.*Q3\s*:", q.text or "", re.S | re.I)
                for q in ex_qs
            )
            if not (needs_diag or has_q4_split):
                continue
            pdf_dir: Path | None = None
            pdf_file: Path | None = None
            for q in ex_qs:
                rel = q.page_image_path or q.image_path
                if rel:
                    cand_dir = up_root / Path(rel).parent
                    if cand_dir.is_dir():
                        pdfs = sorted(cand_dir.glob("*.pdf"))
                        if pdfs:
                            pdf_dir = cand_dir
                            pdf_file = pdfs[0]
                            break
            if not pdf_file or not pdf_dir:
                continue
            try:
                from services.importers.pdf_importer import PdfImporter

                importer = PdfImporter(upload_dir=up_root, job_id=pdf_dir.name, user_id=ex.user_id)
                parsed_qs = importer.parse(pdf_file)
            except Exception:
                continue
            att_count = Attempt.query.filter_by(exam_id=ex.id).count()
            parsed_by_num = {int(pq["number"]): pq for pq in parsed_qs}
            if has_q4_split and att_count == 0 and len(parsed_qs) > 0 and len(parsed_qs) < len(ex_qs):
                # Safe repair for unattempted PDF exam broken by Q4: wrap split
                db_by_idx = {i: q for i, q in enumerate(ex_qs)}
                for idx, pq in enumerate(parsed_qs):
                    target = db_by_idx.get(idx)
                    if target is None:
                        continue
                    target.number = pq["number"]
                    target.source_number = pq.get("source_number", pq["number"])
                    target.text = pq["text"]
                    target.options = pq.get("options") or {}
                    target.correct_option = pq.get("correct_option") or target.correct_option
                    target.explanation = pq.get("explanation") or target.explanation
                    target.subject = pq.get("subject") or target.subject
                    target.topic = pq.get("topic") or target.topic
                    target.image_path = pq.get("image_path") or target.image_path
                    target.figures_json = json.dumps(pq.get("figures") or [])
                    target.warnings_json = json.dumps(pq.get("warnings") or [])
                    target.low_confidence = bool(pq.get("low_confidence", False))
                    target.confidence = float(pq.get("confidence", 1.0))
                    stats["diagrams_attached"] += 1 if target.image_path else 0
                for extra_idx in range(len(parsed_qs), len(ex_qs)):
                    db.session.delete(ex_qs[extra_idx])
                db.session.flush()
            else:
                for q in ex_qs:
                    pq = parsed_by_num.get(q.number)
                    if not pq:
                        continue
                    if not q.image_path and pq.get("image_path"):
                        q.image_path = pq["image_path"]
                        stats["diagrams_attached"] += 1
                    if (not q.figures) and pq.get("figures"):
                        q.figures_json = json.dumps(pq["figures"])
                        stats["diagrams_attached"] += 1

    existing_groups: dict[tuple[int, str], QuestionGroup] = {}
    passage_to_key: dict[tuple[int, str], str] = {}
    all_groups = QuestionGroup.query.order_by(QuestionGroup.id).all()
    for grp in all_groups:
        if grp.group_key:
            existing_groups[(grp.exam_id, grp.group_key)] = grp
            if (grp.content or "").strip():
                passage_to_key.setdefault((grp.exam_id, grp.content.strip()), grp.group_key)
        existing_groups[(grp.exam_id, str(grp.id))] = grp

    enriched_group_contents: dict[tuple[int, str], str] = {}
    for grp in all_groups:
        enriched = _enrich_pie_chart_group(grp.content or "", title=grp.title or "")
        if enriched:
            grp.content = enriched
            grp.content_format = "md"
            stats["pie_charts_added"] += 1
            if grp.group_key:
                enriched_group_contents[(grp.exam_id, grp.group_key)] = enriched

    questions = Question.query.order_by(Question.exam_id, Question.number, Question.id).all()
    auto_seq = 1
    for q in questions:
        opts = q.options if isinstance(q.options, dict) else {}
        if not (q.correct_option or "").strip() and q.question_type in {"single_correct", "passage", "assertion_reason", "match_following"}:
            exp_m = re.match(r"^\s*\(([A-J])\)(?:\s|$)", q.explanation or "")
            if exp_m and exp_m.group(1) in opts and str(opts[exp_m.group(1)] or "").strip():
                q.correct_option = exp_m.group(1)
                if not q.answer_source or q.answer_source == "manual":
                    q.answer_source = "parsed"
                stats["answers_recovered"] += 1

        gid = (q.group_id or "").strip()[:64] or None
        p_txt = (q.passage or "").strip() or None
        if gid and (q.exam_id, gid) in existing_groups:
            grp = existing_groups[(q.exam_id, gid)]
            grp_content = (grp.content or "").strip()
            if grp_content and (not p_txt or (q.exam_id, gid) in enriched_group_contents):
                if q.passage != grp_content:
                    q.passage = grp_content
                    stats["passages_synced"] += 1
        elif gid and p_txt:
            enriched = _enrich_pie_chart_group(p_txt)
            gfmt = "md" if (enriched or q.content_format == "md" or ("|" in p_txt and "\n" in p_txt) or "$$" in p_txt or "```" in p_txt) else "plain"
            if enriched:
                p_txt = enriched
                q.passage = enriched
                stats["pie_charts_added"] += 1
            grp = QuestionGroup(
                exam_id=q.exam_id,
                group_key=gid,
                title=None,
                content=p_txt,
                content_format=gfmt,
            )
            db.session.add(grp)
            existing_groups[(q.exam_id, gid)] = grp
            passage_to_key.setdefault((q.exam_id, p_txt), gid)
            stats["groups_created"] += 1
        elif not gid and p_txt:
            reused = passage_to_key.get((q.exam_id, p_txt))
            if not reused:
                while (q.exam_id, f"grp_auto_{auto_seq}") in existing_groups:
                    auto_seq += 1
                reused = f"grp_auto_{auto_seq}"[:64]
                auto_seq += 1
                enriched = _enrich_pie_chart_group(p_txt)
                gfmt = "md" if (enriched or q.content_format == "md" or ("|" in p_txt and "\n" in p_txt) or "$$" in p_txt or "```" in p_txt) else "plain"
                if enriched:
                    p_txt = enriched
                    q.passage = enriched
                    stats["pie_charts_added"] += 1
                grp = QuestionGroup(
                    exam_id=q.exam_id,
                    group_key=reused,
                    title=None,
                    content=p_txt,
                    content_format=gfmt,
                )
                db.session.add(grp)
                existing_groups[(q.exam_id, reused)] = grp
                passage_to_key[(q.exam_id, p_txt)] = reused
                stats["groups_created"] += 1
            q.group_id = reused
            stats["questions_linked"] += 1

    # Link unlinked questions belonging to the same user when a grouped donor matches stem + options + answer
    exam_owner = {e.id: e.user_id for e in Exam.query.with_entities(Exam.id, Exam.user_id).all()}
    donor_index: dict[tuple[int, str, tuple[tuple[str, str], ...], str], tuple[str, str]] = {}
    ambiguous_keys: set[tuple[int, str, tuple[tuple[str, str], ...], str]] = set()
    for q in questions:
        p_txt = (q.passage or "").strip()
        if not q.group_id or not p_txt:
            continue
        uid = exam_owner.get(q.exam_id)
        norm_stem = re.sub(r"\s+", " ", (q.text or "").strip().lower())
        if uid is None or len(norm_stem) < 25:
            continue
        opts = q.options if isinstance(q.options, dict) else {}
        sig_opts = tuple(sorted((str(k), re.sub(r"\s+", " ", str(v or "").strip().lower())) for k, v in opts.items() if str(v or "").strip()))
        key = (uid, norm_stem, sig_opts, (q.correct_option or "").strip())
        if key in donor_index and donor_index[key][1] != p_txt:
            ambiguous_keys.add(key)
        else:
            donor_index[key] = (q.content_format or "plain", p_txt)

    for q in questions:
        if q.group_id or (q.passage or "").strip():
            continue
        uid = exam_owner.get(q.exam_id)
        norm_stem = re.sub(r"\s+", " ", (q.text or "").strip().lower())
        if uid is None or len(norm_stem) < 25:
            continue
        opts = q.options if isinstance(q.options, dict) else {}
        sig_opts = tuple(sorted((str(k), re.sub(r"\s+", " ", str(v or "").strip().lower())) for k, v in opts.items() if str(v or "").strip()))
        key = (uid, norm_stem, sig_opts, (q.correct_option or "").strip())
        if key in ambiguous_keys or key not in donor_index:
            continue
        fmt, p_txt = donor_index[key]
        reused = passage_to_key.get((q.exam_id, p_txt))
        if not reused:
            while (q.exam_id, f"grp_auto_{auto_seq}") in existing_groups:
                auto_seq += 1
            reused = f"grp_auto_{auto_seq}"[:64]
            auto_seq += 1
            grp = QuestionGroup(exam_id=q.exam_id, group_key=reused, title=None, content=p_txt, content_format=fmt)
            db.session.add(grp)
            existing_groups[(q.exam_id, reused)] = grp
            passage_to_key[(q.exam_id, p_txt)] = reused
            stats["groups_created"] += 1
        q.group_id = reused
        q.passage = p_txt
        stats["questions_linked"] += 1

    return stats

