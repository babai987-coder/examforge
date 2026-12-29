"""Pure rule-based takeaway extraction and day deduplication engine (Part 1 + Part 2)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

MAX_TAKEAWAY_CHARS = 300
AUTO_TRIM_CHARS = 160

AUTHOR_TAKEAWAY_RE = re.compile(
    r"^\s*(?:>{1,2}\s*|#{1,6}\s+|[-*•]+\s+|\d+[.)]\s+)?[*_]{0,2}"
    r"((?:(?:Key|Main|Core|Quick)\s+)?Take\s*[-–—]?\s*aways?(?=[*_]{0,2}\s*[:\-–—])|"
    r"(?:Rule|Key\s+idea|Remember)(?=[*_]{0,2}\s*:))"
    r"[*_]{0,2}\s*[:\-–—]+\s*[*_]{0,2}(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_AUTHOR_TAKEAWAY_HDR_ONLY_RE = re.compile(
    r"^\s*(?:>{1,2}\s*|#{1,6}\s+|[-*•]+\s+|\d+[.)]\s+)?[*_]{0,2}"
    r"(?:(?:Key|Main|Core|Quick)\s+)?(?:Take\s*[-–—]?\s*aways?|Rule|Key\s+idea|Remember)"
    r"[*_]{0,2}(?:\s*:\s*[*_]{0,2}|\s*[*_]{0,2})$",
    re.IGNORECASE,
)
_AUTHOR_TAKEAWAY_INLINE_RE = re.compile(
    r"(?:^|(?<=[\s.(;—–-]))[*_]{0,2}"
    r"((?:(?:Key|Main|Core|Quick)\s+)?Take\s*[-–—]?\s*aways?(?=[*_]{0,2}\s*[:\-–—])|"
    r"(?:(?<=^)|(?<=[.!?;]\s))(?:Rule|Key\s+idea|Remember)(?=[*_]{0,2}\s*:))"
    r"[*_]{0,2}\s*[:\-–—]+\s*[*_]{0,2}([^\n]+)",
    re.IGNORECASE,
)
ANSWER_PREFIX_RE = re.compile(
    r"^(?:S\d+\.\s*)?(?:Answer\s*:\s*[A-Za-z0-9,.\s/|;+-]{1,32}\.\s+|Explanation\s*:\s*)",
    re.IGNORECASE,
)
LIST_MARKER_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)]|\([a-z0-9]+\))\s+", re.IGNORECASE)
GIVEN_START_RE = re.compile(
    r"^(?:Given|Let|Consider|We\s+have|Step\s+\d+)\b",
    re.IGNORECASE,
)
RULE_CUE_RE = re.compile(
    r"(?:\b(?:rule|law|formula|theorem|principle|always|never|must|whenever|only\s+if|"
    r"defined\s+as|is\s+called|means|remember|note\s+that|therefore|hence)\b|"
    r"(?:नियम|सूत्र|हमेशा|याद\s+रखें))",
    re.IGNORECASE,
)
MATH_OR_EQ_RE = re.compile(r"=|\$[^$]+\$|\\\(.+?\\\)")

# Abbreviations whose trailing period must not trigger a sentence split
ABBREV_RE = re.compile(
    r"(?:\b(?:e\.g|i\.e|Fig|Eq|vs|approx|cf|etc|ref|Thm|Lem|Dr|Mr|Mrs|Ms|Prof|Sec|Ch|No|et\s+al|resp|St|Inc|Ltd)\.|(?:[A-Za-z]\.){2,})$",
    re.IGNORECASE,
)

# Inline math / code protection before sentence splitting
_PROTECTED_SPAN_RE = re.compile(r"\$\$.+?\$\$|\$(?!\s)[^\n$]*?(?<!\s)\$|\\\[.+?\\\]|\\\(.+?\\\)|`[^`\n]+`", re.DOTALL)
_DECIMAL_DOT_RE = re.compile(r"(?<=\d)\.(?=\d)")


def _strip_list_markers(text: str) -> str:
    s = (text or "").strip()
    s = ANSWER_PREFIX_RE.sub("", s).strip()
    while True:
        nxt = LIST_MARKER_RE.sub("", s).strip()
        if nxt == s:
            break
        s = nxt
    return s


def trim_preserving_math(text: str, limit: int = AUTO_TRIM_CHARS) -> str:
    """Trim text to <= limit at a word boundary without splitting inside $...$ math spans."""
    s = re.sub(r"\s+", " ", (text or "").strip())
    if len(s) <= limit:
        return s

    # Collect protected math ranges
    spans = [(m.start(), m.end()) for m in _PROTECTED_SPAN_RE.finditer(s)]
    cut = limit
    for st, en in spans:
        if st < cut < en:
            # Avoid cutting inside $...$; trim cleanly before math start if reasonable
            if st >= 24:
                cut = st
            elif en <= limit + 24:
                cut = en
            else:
                cut = st
            break

    candidate = s[:cut].rstrip()
    if cut < len(s) and cut > 0 and s[cut:cut + 1] not in ("", " ", ".", ",", ";", ":"):
        # Snap back to previous word boundary while preserving balanced $
        sp = candidate.rfind(" ")
        if sp >= 20:
            alt = candidate[:sp].rstrip()
            # Ensure we didn't split inside a math span when snapping back
            if not any(st < len(alt) < en for st, en in spans):
                candidate = alt

    candidate = candidate.rstrip(" ,;:-")
    if candidate and len(candidate) < len(s) and not candidate.endswith((".", "!", "?", "।", "$")):
        if len(candidate) + 1 <= limit:
            candidate += "…"
    return candidate[:limit].rstrip()


def split_sentences(text: str) -> list[str]:
    """Split explanation text into clean sentences while protecting decimals, abbreviations, math spans, and Devanagari danda."""
    raw = (text or "").strip()
    if not raw:
        return []

    # Remove fenced code blocks from sentence mining so code isn't picked verbatim
    cleaned = re.sub(r"```[\s\S]*?```", " ", raw)

    # Protect $math$ / `code` spans and numeric decimals with placeholder tokens
    tokens: list[str] = []

    def _stash(m: re.Match) -> str:
        tokens.append(m.group(0))
        return f"\uE000T{len(tokens) - 1}\uE001"

    masked = _PROTECTED_SPAN_RE.sub(_stash, cleaned)
    masked = _DECIMAL_DOT_RE.sub("\uE002", masked)

    # Normalize newlines into potential breaks while scanning punctuation
    parts: list[str] = []
    cur: list[str] = []
    n = len(masked)
    i = 0
    while i < n:
        ch = masked[i]
        cur.append(ch)
        is_break = False
        if ch == "।":
            is_break = True
        elif ch in ("!", "?"):
            if i + 1 == n or masked[i + 1].isspace():
                is_break = True
        elif ch == ".":
            next_ch = masked[i + 1] if i + 1 < n else ""
            prev_ch = masked[i - 1] if i > 0 else ""
            if prev_ch == "." or next_ch == ".":
                pass
            elif i + 1 == n or next_ch.isspace():
                seg = "".join(cur).strip()
                # Protect e.g., i.e., Fig., Eq., single-letter initials, or "1."
                if not ABBREV_RE.search(seg) and not re.search(r"\b[A-Za-z]\.$", seg) and not re.search(r"^\d+\.$", seg):
                    is_break = True
        elif ch == "\n" and i + 1 < n and masked[i + 1] == "\n":
            is_break = True

        if is_break:
            piece = "".join(cur).strip()
            if piece:
                parts.append(piece)
            cur = []
        i += 1
    if cur:
        tail = "".join(cur).strip()
        if tail:
            parts.append(tail)

    out: list[str] = []
    for p in parts:
        restored = p.replace("\uE002", ".")
        restored = re.sub(r"\uE000T(\d+)\uE001", lambda m: tokens[int(m.group(1))], restored)
        restored = _strip_list_markers(re.sub(r"\s+", " ", restored).strip())
        if restored:
            out.append(restored)
    return out


def _clean_extracted_takeaway(raw_val: str | None) -> str | None:
    s = re.sub(r"\s+", " ", (raw_val or "").strip())
    if not s:
        return None
    # Strip trailing unmatched bold/italic markers (e.g., from "**Take away: Always check signs.**")
    for tok in ("**", "__", "*"):
        if s.endswith(tok) and s.count(tok) % 2 == 1:
            s = s[: -len(tok)].strip()
        if s.startswith(tok) and s.count(tok) % 2 == 1:
            s = s[len(tok) :].strip()
    if s.endswith(")") and s.count(")") > s.count("("):
        s = s[:-1].strip()
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return None
    return s[:MAX_TAKEAWAY_CHARS]


def extract_author_takeaway(explanation: str | None) -> str | None:
    """Return explicit Takeaway / Take away / Rule / Key idea / Remember text from an explanation if present."""
    if not explanation:
        return None
    m = AUTHOR_TAKEAWAY_RE.search(explanation)
    if m:
        cleaned = _clean_extracted_takeaway(m.group(2))
        if cleaned:
            return cleaned

    # Check header-only line followed by content on the next non-empty line (e.g. "**Take away:**\nAlways check units.")
    lines = explanation.splitlines()
    for idx, ln in enumerate(lines):
        if _AUTHOR_TAKEAWAY_HDR_ONLY_RE.match(ln):
            for nxt in lines[idx + 1 :]:
                st = nxt.strip()
                if not st:
                    continue
                if re.match(r"^(?:Q|S)\d+[.)]\s|^(?:Model\s+answer|Rubric)\s*:", st, re.IGNORECASE):
                    break
                st = re.sub(r"^(?:[-*•]+|\d+[.)]|>{1,2})\s+", "", st).strip()
                cleaned = _clean_extracted_takeaway(st)
                if cleaned:
                    return cleaned
                break

    # Fallback: inline explicit marker inside a paragraph (e.g. "Step 2 done. Take away: Always check units.")
    mi = _AUTHOR_TAKEAWAY_INLINE_RE.search(explanation)
    if mi:
        cleaned = _clean_extracted_takeaway(mi.group(2))
        if cleaned:
            return cleaned
    return None


def strip_author_takeaway_lines(explanation: str | None) -> str:
    """Strip explicit Takeaway / Take away / Rule / Key idea / Remember lines when scoring fallback sentences."""
    if not explanation:
        return ""
    lines = []
    for ln in explanation.splitlines():
        if AUTHOR_TAKEAWAY_RE.match(ln) or _AUTHOR_TAKEAWAY_HDR_ONLY_RE.match(ln):
            continue
        lines.append(ln)
    return "\n".join(lines).strip()


def score_sentence(sentence: str, is_first: bool = False, prefer_formula: bool = False, is_last: bool = False) -> int:
    """Score a candidate sentence for rule/formula takeaway value."""
    s = (sentence or "").strip()
    if not s:
        return -99
    score = 0
    has_rule = bool(RULE_CUE_RE.search(s))
    if has_rule:
        score += 3
    if MATH_OR_EQ_RE.search(s):
        score += 2
        if prefer_formula:
            score += 2
    if prefer_formula and is_last and has_rule:
        score += 1
    if 40 <= len(s) <= 140:
        score += 1
    if is_first:
        score += 1
    if GIVEN_START_RE.match(s):
        score -= 2
    if len(s) < 20 or len(s) > 220:
        score -= 3
    return score


def pick_automatic_takeaway(
    explanation: str | None,
    question_type: str = "single_correct",
    model_answer: str | None = None,
) -> tuple[str, str]:
    """Return (text, source) following priority: model-answer first sentence for written Qs, else best scored sentence."""
    qtype = (question_type or "single_correct").strip().lower()
    if qtype in ("short_answer", "long_answer"):
        src_txt = (model_answer or "").strip() or strip_author_takeaway_lines(explanation)
        sents = split_sentences(src_txt)
        if sents:
            return trim_preserving_math(sents[0], AUTO_TRIM_CHARS), "auto"
        return "", "none"

    body = strip_author_takeaway_lines(explanation)
    sents = split_sentences(body)
    if not sents:
        return "", "none"

    prefer_formula = qtype in ("tita", "numerical", "fill_blank")
    best_idx = 0
    best_score = -10_000
    last_idx = len(sents) - 1
    for idx, sent in enumerate(sents):
        sc = score_sentence(sent, is_first=(idx == 0), prefer_formula=prefer_formula, is_last=(idx == last_idx))
        if sc > best_score:
            best_score = sc
            best_idx = idx
    return trim_preserving_math(sents[best_idx], AUTO_TRIM_CHARS), "auto"


def resolve_question_takeaway(
    *,
    user_text: str | None = None,
    user_source: str | None = None,
    author_field: str | None = None,
    explanation: str | None = None,
    question_type: str = "single_correct",
    model_answer: str | None = None,
    question_text: str | None = None,
) -> tuple[str, str]:
    """Resolve takeaway respecting strict priority: user > author > auto > none."""
    if user_source == "user" and (user_text or "").strip():
        return (user_text or "").strip()[:MAX_TAKEAWAY_CHARS], "user"

    explicit_author = (
        (author_field or "").strip()
        or extract_author_takeaway(explanation)
        or extract_author_takeaway(model_answer)
        or extract_author_takeaway(question_text)
    )
    if explicit_author:
        return explicit_author[:MAX_TAKEAWAY_CHARS], "author"

    if user_text and user_source == "auto" and user_text.strip():
        return user_text.strip()[:MAX_TAKEAWAY_CHARS], "auto"

    return pick_automatic_takeaway(explanation, question_type=question_type, model_answer=model_answer)


def normalize_for_dedupe(text: str) -> str:
    """Casefold, normalize Unicode, strip punctuation, and collapse spaces."""
    s = unicodedata.normalize("NFC", text or "").casefold()
    out = []
    for ch in s:
        if ch.isalnum() or ch.isspace():
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def token_jaccard(a: str, b: str) -> float:
    na = normalize_for_dedupe(a)
    nb = normalize_for_dedupe(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    sa = set(na.split())
    sb = set(nb.split())
    union = sa | sb
    if not union:
        return 0.0
    return len(sa & sb) / len(union)


def dedupe_takeaways(items: list[dict[str, Any]], threshold: float = 0.8) -> list[dict[str, Any]]:
    """Merge identical or near-identical active takeaways (Jaccard >= 0.8) keeping links to every source question."""
    groups: list[dict[str, Any]] = []
    exact_map: dict[str, dict[str, Any]] = {}
    group_tokens: list[tuple[dict[str, Any], set[str]]] = []

    for item in items:
        txt = (item.get("text") or "").strip()
        src_ref = {
            "question_id": item.get("question_id"),
            "number": item.get("number"),
            "attempt_id": item.get("attempt_id"),
            "exam_id": item.get("exam_id"),
            "exam_title": item.get("exam_title") or "",
            "is_error": bool(item.get("is_error")),
            "is_starred": bool(item.get("is_starred")),
        }
        # Blank takeaways ("Add a takeaway") or excluded items stay unmerged individually
        if not txt or item.get("excluded"):
            entry = dict(item)
            entry["sources"] = [src_ref]
            entry["occurrences"] = 1
            groups.append(entry)
            continue

        norm = normalize_for_dedupe(txt)
        matched = exact_map.get(norm)
        if matched is None and norm:
            tok_a = set(norm.split())
            for g, tok_b in group_tokens:
                union_len = len(tok_a | tok_b)
                if union_len and (len(tok_a & tok_b) / union_len) >= threshold:
                    matched = g
                    break

        if matched is None:
            entry = dict(item)
            entry["sources"] = [src_ref]
            entry["occurrences"] = 1
            groups.append(entry)
            if norm:
                exact_map[norm] = entry
                group_tokens.append((entry, set(norm.split())))
        else:
            existing_qids = {s.get("question_id") for s in matched["sources"]}
            if src_ref["question_id"] not in existing_qids:
                matched["sources"].append(src_ref)
            matched["occurrences"] = len(matched["sources"])
            matched["pinned"] = bool(matched.get("pinned") or item.get("pinned"))
            matched["is_error"] = bool(matched.get("is_error") or item.get("is_error"))
            matched["is_starred"] = bool(matched.get("is_starred") or item.get("is_starred"))
            matched["got_it_count"] = max(int(matched.get("got_it_count") or 0), int(item.get("got_it_count") or 0))
    return groups
