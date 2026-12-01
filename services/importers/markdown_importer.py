"""Import question sets from common Markdown question-paper layouts."""

from __future__ import annotations

import re
from typing import Any


QUESTION_RE = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?(?:Q(?:uestion)?\s*)?(\d{1,3})\s*[.)}:\-](?:\*\*)?\s*(.*)$", re.I)
OPTION_RE = re.compile(r"^\s*(?:[-*+]\s*)?(?:\*\*)?\(?([A-D])\)?[.)}:](?:\*\*)?\s*(.*)$", re.I)
ANSWER_RE = re.compile(r"^\s*(?:Q\s*)?(\d{1,3})\s*[.):\-]\s*\(?([A-D])\)?\s*$", re.I)
SOLUTION_RE = re.compile(r"^\s*(?:S(?:olution)?\s*)?(?:for\s+)?Q?\s*(\d{1,3})\s*[.):\-]\s*(.*)$", re.I)


def _clean_markdown_inline(value: str) -> str:
    """Remove basic emphasis/link syntax while leaving math and Unicode untouched."""
    value = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"[Figure: \1]", value)
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", value)
    value = re.sub(r"`([^`]*)`", r"\1", value)
    value = re.sub(r"\*\*(.*?)\*\*|__(.*?)__", lambda m: m.group(1) or m.group(2), value)
    value = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)|(?<!_)_(?!\s)(.+?)(?<!\s)_(?!_)", lambda m: m.group(1) or m.group(2), value)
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
    if "____" in text or "fill in the blank" in low:
        return "fill_blank"
    if not any(v.strip() for v in options.values()) and any(word in low for word in ("numerical", "integer", "find ", "calculate")):
        return "numerical"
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
                answer_map[int(m.group(1))] = m.group(2).upper()
            else:
                # Also accept compact grids such as "1:A, 2:C".
                for m in re.finditer(r"(?<!\w)(\d{1,3})\s*[:.)\-]\s*\(?([A-D])\)?(?!\w)", clean, re.I):
                    answer_map[int(m.group(1))] = m.group(2).upper()
            continue
        if mode == "solutions":
            m = SOLUTION_RE.match(clean)
            if m:
                solution_number = int(m.group(1))
                solution_text = _clean_markdown_inline(m.group(2))
                answer_match = re.match(r"^Answer\s*:\s*([A-D])\s*[.)]?\s*(.*)$", solution_text, re.I)
                if answer_match:
                    solution_answers[solution_number] = answer_match.group(1).upper()
                    solution_text = answer_match.group(2).strip()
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
        meta = re.match(r"^(EXAM TITLE|EXAM TYPE|MARKS PER CORRECT|NEGATIVE MARKING)\s*:\s*(.+)$", clean, re.I)
        if meta and not current:
            top_metadata[meta.group(1).lower()] = meta.group(2).strip()
            if meta.group(1).lower() == "exam title":
                title = meta.group(2).strip()
            continue

        qm = QUESTION_RE.match(line)
        if qm:
            flush()
            qtext = _clean_markdown_inline(qm.group(2))
            # Support a common inline topic/difficulty annotation.
            topic_match = re.search(r"\[Topic:\s*([^\]]+)\]", qtext, re.I)
            diff_match = re.search(r"\[Difficulty:\s*(Easy|Medium|Hard)\]", qtext, re.I)
            topic = topic_match.group(1).strip() if topic_match else "General"
            difficulty = diff_match.group(1).title() if diff_match else None
            qtext = re.sub(r"\[(?:Topic|Difficulty):[^\]]+\]\s*", "", qtext, flags=re.I)
            current = {"number": int(qm.group(1)), "question_type": "single_correct", "text": qtext,
                       "options": {}, "correct_option": None, "explanation": "", "subject": section,
                       "topic": topic, "difficulty": difficulty, "passage": passage, "confidence": 0.9,
                       "image_path": None, "page_image_path": None, "page_thumb_path": None,
                       "is_snapshot": False, "page_number": None, "low_confidence": False, "warnings": []}
            continue

        option_match = OPTION_RE.match(line)
        if current is not None and option_match:
            key = option_match.group(1).upper()
            current["options"][key] = _clean_markdown_inline(option_match.group(2))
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
        raise ValueError("No numbered questions found. Start questions with Q1., Question 1:, or 1.) and put each option on its own A)–D) line.")

    for q in questions:
        number = q["number"]
        q["correct_option"] = answer_map.get(number) or solution_answers.get(number)
        q["explanation"] = "\n".join(solution_map.get(number, [])).strip()
        q["question_type"] = _question_type(q["text"], q["options"], q["passage"])
        if q["question_type"] in {"single_correct", "multiple_correct", "passage"} and sum(bool(q["options"].get(k, "").strip()) for k in "ABCD") < 2:
            q["low_confidence"] = True
            q["confidence"] = 0.55
            q["warnings"].append("Fewer than two A–D options were detected; review this question.")

    report = {"total": len(questions), "low_confidence_ids": [q["number"] for q in questions if q["low_confidence"]],
              "summary_banner": f"Parsed {len(questions)} questions from Markdown"}
    return {"source": "markdown", "filename": "Pasted Markdown", "questions": questions,
            "page_images": [], "page_thumbs": [], "warnings": [], "total_pages": 0,
            "validation_report": report, "validation_banner": report["summary_banner"],
            "has_answer_key": bool(answer_map or solution_answers), "has_solutions": bool(solution_map),
            "exam_meta": {"title": title or None, "type": _duration_type(top_metadata.get("exam type")),
                          "marks_correct": _number(top_metadata.get("marks per correct")),
                          "marks_negative": _number(top_metadata.get("negative marking"))}}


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
