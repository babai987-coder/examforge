"""Import question sets from common Markdown question-paper layouts."""

from __future__ import annotations

import re
from typing import Any

from services.importers.pdf_importer import (
    CHOICE_QTYPES,
    OPTION_LETTERS,
    _build_typed_metadata,
    _normalize_option_dict,
    _normalize_parsed_answer,
)

QUESTION_RE = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?(?:Q(?:uestion)?\s*)?(\d{1,3})\s*[.)}:\-](?:\*\*)?\s*(.*)$", re.I)
OPTION_RE = re.compile(r"^\s*(?:[-*+]\s*)?(?:\*\*)?\(?([A-J])\)?[.)}:](?:\*\*)?\s*(.*)$", re.I)
NUM_OPTION_RE = re.compile(r"^\s*(?:[-*+]\s*)?(?:\*\*)?\(?(10|[1-9])\)?[.)}:](?:\*\*)?\s*(.*)$")
ANSWER_RE = re.compile(r"^\s*(?:Q\s*)?(\d{1,3})\s*[.):\-]\s*(.+?)\s*$", re.I)
SOLUTION_RE = re.compile(r"^\s*(?:S(?:olution)?\s*)?(?:for\s+)?Q?\s*(\d{1,3})\s*[.):\-]\s*(.*)$", re.I)
TYPE_TAG_RE = re.compile(r"\[Type:\s*(single_correct|multiple_correct|tita|numerical|true_false|assertion_reason|match_following|passage|fill_blank)\]", re.I)


def _clean_markdown_inline(value: str) -> str:
    """Remove basic emphasis/link syntax while leaving math, blank runs, and Unicode untouched."""
    blanks: list[str] = []

    def _stash_blank(m: re.Match[str]) -> str:
        blanks.append(m.group(0))
        return f"\x00EFBLANK{len(blanks) - 1}\x00"

    value = re.sub(r"_{3,}", _stash_blank, value)
    value = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"[Figure: \1]", value)
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", value)
    value = re.sub(r"`([^`]*)`", r"\1", value)
    value = re.sub(r"\*\*(.*?)\*\*|__(.*?)__", lambda m: m.group(1) or m.group(2), value)
    value = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)|(?<!_)_(?!\s)(.+?)(?<!\s)_(?!_)", lambda m: m.group(1) or m.group(2), value)
    for idx, b in enumerate(blanks):
        value = value.replace(f"\x00EFBLANK{idx}\x00", b)
    return value.strip()


def _question_type(text: str, options: dict[str, str], passage: str | None) -> str:
    low = text.lower()
    if passage:
        return "passage"
    if "assertion" in low and "reason" in low:
        return "assertion_reason"
    if "match" in low and any(word in low for word in ("column", "following", "list")):
        return "match_following"
    if "true or false" in low or (options.get("A", "").lower() == "true" and options.get("B", "").lower() == "false"):
        return "true_false"
    if any(word in low for word in ("one or more", "multiple correct", "more than one")):
        return "multiple_correct"
    if "____" in text or re.search(r"_{3,}", text) or "fill in the blank" in low:
        return "fill_blank"
    if not any(v.strip() for v in options.values()) and any(word in low for word in ("numerical", "integer", "find ", "calculate", "value of", "tita", "type in the answer", "type your answer")):
        return "tita"
    return "single_correct"


def parse_markdown(markdown: str) -> dict[str, Any]:
    """Parse Markdown into the normalized draft shape expected by the review UI."""
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("Paste Markdown question content first.")
    if len(markdown.encode("utf-8")) > 1_000_000:
        raise ValueError("Markdown input exceeds the 1 MB limit.")

    title = ""
    section = "General"
    passage: str | None = None
    questions: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    current_option: str | None = None
    mode = "questions"
    answer_map: dict[int, str] = {}
    solution_map: dict[int, list[str]] = {}
    solution_answers: dict[int, str] = {}
    solution_number: int | None = None
    top_metadata: dict[str, str] = {}

    def flush() -> None:
        nonlocal current, current_option
        if current is not None:
            questions.append(current)
        current = None
        current_option = None

    for raw in markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        heading = re.match(r"^#{1,6}\s+(.+)$", line)
        heading_text = _clean_markdown_inline(heading.group(1)).strip() if heading else ""
        low_heading = heading_text.lower().rstrip(":")
        if low_heading in {"answer key", "answers", "correct answers", "answer"}:
            flush(); mode = "answers"; continue
        if low_heading in {"solutions", "solution", "explanations", "explanation"}:
            flush(); mode = "solutions"; continue
        if heading and not QUESTION_RE.match(line):
            flush()
            if mode != "questions":
                # A new non-answer heading ends appended key/solution content.
                mode = "questions"
            if not title and heading.group(0).startswith("# "):
                title = heading_text
                continue
            section = heading_text or "General"
            passage = None
            continue

        clean = _clean_markdown_inline(line)
        if mode == "answers":
            m = ANSWER_RE.match(clean)
            if m:
                raw_ans = m.group(2).strip()
                if re.match(r"^\(?([A-J](?:\s*,\s*[A-J])*)\)?$", raw_ans, re.I):
                    raw_ans = raw_ans.strip("() ").upper()
                elif " " in raw_ans and ":" in raw_ans:
                    for cm in re.finditer(r"(?<!\w)(\d{1,3})\s*[:.)\-]\s*\(?([A-J](?:,[A-J])*|10|[1-9])\)?(?!\w)", clean, re.I):
                        answer_map[int(cm.group(1))] = cm.group(2).strip().upper()
                    continue
                answer_map[int(m.group(1))] = raw_ans
            else:
                # Also accept compact grids such as "1:A, 2:C" or "1:A,E 2:J".
                for m in re.finditer(r"(?<!\w)(\d{1,3})\s*[:.)\-]\s*\(?([A-J](?:,[A-J])*|10|[1-9])\)?(?!\w)", clean, re.I):
                    answer_map[int(m.group(1))] = m.group(2).strip().upper()
            continue
        if mode == "solutions":
            m = SOLUTION_RE.match(clean)
            if m:
                solution_number = int(m.group(1))
                solution_text = _clean_markdown_inline(m.group(2))
                answer_match = re.match(r"^Answer\s*:\s*(.+?)\.(?:\s+(.*))?$", solution_text, re.I) or re.match(
                    r"^Answer\s*:\s*([A-J](?:\s*,\s*[A-J])*|10|[1-9])\s*[.)]?\s*(.*)$", solution_text, re.I
                )
                if answer_match:
                    ans_val = answer_match.group(1).strip()
                    if re.match(r"^[A-J](?:\s*,\s*[A-J])*$", ans_val, re.I):
                        ans_val = ans_val.upper()
                    solution_answers[solution_number] = ans_val
                    solution_text = (answer_match.group(2) or "").strip()
                if solution_text:
                    solution_map.setdefault(solution_number, []).append(solution_text)
            elif solution_number is not None:
                solution_map[solution_number].append(clean)
            continue

        passage_match = re.match(r"^(?:>\s*)?(?:Passage|Comprehension)(?:\s*\d+)?\s*:\s*(.*)$", clean, re.I)
        if passage_match:
            flush()
            passage = passage_match.group(1).strip()
            continue

        # Metadata is optional and only used when explicit in the source.
        meta = re.match(r"^(EXAM TITLE|EXAM TYPE|MARKS PER CORRECT|NEGATIVE MARKING|SUBMIT UNLOCK)\s*:\s*(.+)$", clean, re.I)
        if meta and not current:
            top_metadata[meta.group(1).lower()] = meta.group(2).strip()
            if meta.group(1).lower() == "exam title":
                title = meta.group(2).strip()
            continue

        qm = QUESTION_RE.match(line)
        if qm:
            flush()
            qtext = _clean_markdown_inline(qm.group(2))
            # Support a common inline topic/difficulty/type annotation.
            type_match = TYPE_TAG_RE.search(qtext)
            explicit_type = None
            if type_match:
                explicit_type = "tita" if type_match.group(1).lower() == "numerical" else type_match.group(1).lower()
            topic_match = re.search(r"\[Topic:\s*([^\]]+)\]", qtext, re.I)
            diff_match = re.search(r"\[Difficulty:\s*(Easy|Medium|Hard)\]", qtext, re.I)
            topic = topic_match.group(1).strip() if topic_match else "General"
            difficulty = diff_match.group(1).title() if diff_match else None
            qtext = re.sub(r"\[(?:Topic|Difficulty|Type):[^\]]+\]\s*", "", qtext, flags=re.I)
            current = {"number": int(qm.group(1)), "question_type": "single_correct", "explicit_type": explicit_type, "text": qtext,
                       "options": {}, "dup_opts": set(), "option_label_style": "alpha", "correct_option": None, "explanation": "", "subject": section,
                       "topic": topic, "difficulty": difficulty, "passage": passage, "confidence": 0.9,
                       "image_path": None, "page_image_path": None, "page_thumb_path": None,
                       "is_snapshot": False, "page_number": None, "low_confidence": False, "warnings": []}
            continue

        option_match = OPTION_RE.match(line)
        if current is not None and option_match:
            key = option_match.group(1).upper()
            if key in current["options"]:
                current["dup_opts"].add(key)
            current["options"][key] = _clean_markdown_inline(option_match.group(2))
            current_option = key
            continue
        num_option_match = NUM_OPTION_RE.match(line)
        if current is not None and num_option_match and not current["options"]:
            idx = int(num_option_match.group(1)) - 1
            key = OPTION_LETTERS[idx]
            current["option_label_style"] = "numeric"
            current["options"][key] = _clean_markdown_inline(num_option_match.group(2))
            current_option = key
            continue
        if current is not None and num_option_match and current.get("option_label_style") == "numeric":
            idx = int(num_option_match.group(1)) - 1
            key = OPTION_LETTERS[idx]
            if key in current["options"]:
                current["dup_opts"].add(key)
            current["options"][key] = _clean_markdown_inline(num_option_match.group(2))
            current_option = key
            continue
        if current is not None:
            target = current["options"] if current_option else None
            if target is not None:
                target[current_option] = (target.get(current_option, "") + "\n" + clean).strip()
            else:
                current["text"] = (current["text"] + "\n" + clean).strip()

    flush()
    if not questions:
        raise ValueError("No numbered questions found. Start questions with Q1., Question 1:, or 1.) and put each option on its own A)–J) line.")

    for q in questions:
        number = q["number"]
        dup_opts = q.pop("dup_opts", set())
        explicit_type = q.pop("explicit_type", None)
        opts, opt_warnings, opt_issue = _normalize_option_dict(q["options"], dup_opts)
        qtype = explicit_type or _question_type(q["text"], opts, q["passage"])
        raw_ans = answer_map.get(number) or solution_answers.get(number)
        if qtype == "single_correct" and not opts and raw_ans:
            if not re.match(r"^[A-J](?:\s*,\s*[A-J])*$", raw_ans.strip(), re.I):
                qtype = "tita"
        if qtype == "true_false" and len(opts) < 2:
            opts = {"A": "True", "B": "False"}
            opt_warnings, opt_issue = [], False
        q["options"] = opts if qtype in CHOICE_QTYPES else {}
        q["question_type"] = qtype
        if qtype in CHOICE_QTYPES:
            q["correct_option"] = _normalize_parsed_answer(
                raw_ans,
                qtype,
                opts,
                had_numeric_labels=(q.get("option_label_style") == "numeric"),
            )
            q["answer_kind"] = "text"
            q["accepted_answers"] = []
            q["abs_tol"] = 0.0
            q["rel_tol"] = 0.0
            q["blank_count"] = 1
        else:
            typed_meta = _build_typed_metadata(qtype, q["text"], raw_ans)
            q.update(typed_meta)
        q["explanation"] = "\n".join(solution_map.get(number, [])).strip()
        if qtype in CHOICE_QTYPES and opt_issue:
            q["low_confidence"] = True
            q["confidence"] = 0.55
            q["warnings"].extend(opt_warnings)
        else:
            q["low_confidence"] = False
            q["confidence"] = 1.0

    report = {"total": len(questions), "low_confidence_ids": [q["number"] for q in questions if q["low_confidence"]],
              "summary_banner": f"Parsed {len(questions)} questions from Markdown"}
    return {"source": "markdown", "filename": "Pasted Markdown", "questions": questions,
            "page_images": [], "page_thumbs": [], "warnings": [], "total_pages": 0,
            "validation_report": report, "validation_banner": report["summary_banner"],
            "has_answer_key": bool(answer_map or solution_answers), "has_solutions": bool(solution_map),
            "exam_meta": {"title": title or None, "type": _duration_type(top_metadata.get("exam type")),
                          "marks_correct": _number(top_metadata.get("marks per correct")),
                          "marks_negative": _number(top_metadata.get("negative marking")),
                          "submit_unlock_minutes": (
                              max(0, int(_number(top_metadata.get("submit unlock"))))
                              if _number(top_metadata.get("submit unlock")) is not None
                              else None
                          )}}


def _duration_type(value: str | None) -> str | None:
    if not value:
        return None
    low = value.lower()
    return "3h" if "3" in low else "2h" if "2" in low else "1h"


def _number(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None
