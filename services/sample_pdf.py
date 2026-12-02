"""Generate the downloadable ExamForge Format V1.1 sample PDF covering all supported question types."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pymupdf

PROMPT_DOC_PATH = Path(__file__).resolve().parent.parent / "docs" / "GENERATOR_PROMPT_V1_1.txt"

SAMPLE_V1_1_LINES: list[str] = [
    "FORMAT: V1.1",
    "EXAM TITLE: ExamForge V1.1 Sample Paper (All Question Types)",
    "EXAM TYPE: 1 HOUR",
    "TOTAL QUESTIONS: 10",
    "MARKS PER CORRECT: 4.0",
    "NEGATIVE MARKING: 1.0",
    "SUBMIT UNLOCK: 0",
    "SECTION: Verbal & Reasoning",
    "Q1. [Topic: Grammar] [Difficulty: Easy] [Type: MCQ] [Marks: 3] [Negative: 0.75] Choose the option that correctly completes the blank: Neither the manager nor the engineers _____ aware of the scheduled audit.",
    "A) was",
    "B) were",
    "C) has been",
    "D) is being",
    "Q2. [Topic: Number Theory] [Difficulty: Medium] [Type: MULTI] Which of the following prime numbers divide 210 cleanly?",
    "A) 2",
    "B) 3",
    "C) 4",
    "D) 5",
    "E) 9",
    "Q3. [Topic: Geometry] [Difficulty: Easy] [Type: TF] A circle of radius 5 units has a circumference of 10*pi units.",
    "A) True",
    "B) False",
    "Q4. [Topic: Chemistry] [Difficulty: Medium] [Type: Assertion_Reason] Assertion (A): Diamond is much harder than graphite. Reason (R): Carbon atoms in diamond form a rigid three-dimensional tetrahedral lattice.",
    "A) Both A and R are true, and R is the correct explanation of A.",
    "B) Both A and R are true, but R is not the correct explanation of A.",
    "C) A is true, but R is false.",
    "D) A is false, but R is true.",
    "Q5. [Topic: Physics Units] [Difficulty: Easy] [Type: Match_Following] Match the physical quantities with SI units: Item 1 Energy, Item 2 Power, Item 3 Potential, Item 4 Resistance -> (p) Volt, (q) Watt, (r) Joule, (s) Ohm.",
    "A) 1-p, 2-q, 3-r, 4-s",
    "B) 1-r, 2-p, 3-q, 4-s",
    "C) 1-r, 2-q, 3-p, 4-s",
    "D) 1-s, 2-q, 3-p, 4-r",
    "Q6. [Topic: Syllogisms] [Difficulty: Hard] [Type: MCQ] Statements: All analysts are careful. Some careful writers create mock tests.",
    "Conclusions:",
    "I. Some analysts create mock tests.",
    "II. Careful writers exist.",
    "A) Only conclusion I follows",
    "B) Only conclusion II follows",
    "C) Both conclusions follow",
    "D) Neither conclusion follows",
    "E) Either I or II follows",
    "F) Data insufficient",
    "SECTION: Quantitative TITA & Typed Blanks",
    "Q7. [Topic: Arithmetic] [Difficulty: Easy] [Type: TITA] [Negative: 0] Type the exact integer value of 15 squared minus 183.",
    "Q8. [Topic: Mensuration] [Difficulty: Medium] [Type: Numerical] Compute the area of a circle with radius 1.0 to two decimal places (numerical value, tolerance allowed).",
    "Q9. [Topic: Fractions] [Difficulty: Easy] [Type: TITA] Express three-quarters in either decimal form or simplest fraction form (type your answer).",
    "Q10. [Topic: Biology] [Difficulty: Medium] [Type: FILL] In photosynthesis, _____ provides energy for chloroplasts inside _____ cells.",
    "=== ANSWER KEY ===",
    "1. B",
    "2. A, B, D",
    "3. A",
    "4. A",
    "5. C",
    "6. B",
    "7. 42",
    "8. 3.14 ±0.05",
    "9. 0.75 | 3/4",
    "10. sunlight | light ;; plant | leaf",
    "=== SOLUTIONS ===",
    "S1. Answer: B. With 'neither ... nor', the verb agrees with the nearer plural subject 'engineers', so 'were' is correct.",
    "S2. Answer: A, B, D. Prime factorization of 210 is 2 * 3 * 5 * 7, so 2, 3, and 5 are prime factors.",
    "S3. Answer: A. Circumference C = 2 * pi * r = 2 * pi * 5 = 10*pi.",
    "S4. Answer: A. The tetrahedral sp3 covalent network gives diamond its hardness.",
    "S5. Answer: C. Energy=Joule, Power=Watt, Electric Potential=Volt, Resistance=Ohm.",
    "S6. Answer: B. Only conclusion II follows directly from 'Some careful writers create mock tests'.",
    "S7. Answer: 42. 15^2 - 183 = 225 - 183 = 42.",
    "S8. Answer: 3.14 ±0.05. Area = pi * r^2 = 3.14159... * 1^2 ≈ 3.14.",
    "S9. Answer: 0.75 | 3/4. Three-quarters equals 3/4 or 0.75.",
    "S10. Answer: sunlight | light ;; plant | leaf. Chloroplasts in plant or leaf cells capture light energy.",
]


@lru_cache(maxsize=1)
def build_sample_v1_1_pdf_bytes() -> bytes:
    """Render a multi-page printable Format V1.1 reference & sample exam PDF."""
    doc = pymupdf.open()
    page_w, page_h = 595.0, 842.0
    margin_x = 42.0
    max_w = page_w - 2 * margin_x
    top_y = 44.0
    bottom_limit = 770.0

    page = doc.new_page(width=page_w, height=page_h)
    y = top_y

    def _new_page() -> None:
        nonlocal page, y
        page = doc.new_page(width=page_w, height=page_h)
        y = top_y

    def _draw_wrapped(text: str, fontsize: float = 10.0, bold: bool = False, extra_gap: float = 3.0) -> None:
        nonlocal y
        fontname = "helv" if not bold else "hebo"
        # Simple word wrapping keeping lines single-paragraph so PDF extraction mirrors logical lines
        words = text.split(" ")
        lines: list[str] = []
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            if pymupdf.get_text_length(cand, fontname=fontname, fontsize=fontsize) <= max_w:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        line_h = fontsize + 4.0
        needed = len(lines) * line_h + extra_gap
        if y + needed > bottom_limit:
            _new_page()
        for ln in lines:
            page.insert_text((margin_x, y), ln, fontsize=fontsize, fontname=fontname)
            y += line_h
        y += extra_gap

    for raw_line in SAMPLE_V1_1_LINES:
        is_bold = raw_line.startswith(("FORMAT:", "EXAM ", "TOTAL ", "MARKS ", "NEGATIVE ", "SUBMIT ", "SECTION:", "==="))
        _draw_wrapped(raw_line, fontsize=9.8, bold=is_bold, extra_gap=2.5 if is_bold else 1.5)

    total_pages = len(doc)
    for idx, p in enumerate(doc):
        p.insert_text(
            (margin_x, 808.0),
            f"ExamForge Format V1.1 Reference Sample — Page {idx + 1} of {total_pages}",
            fontsize=8.5,
            fontname="helv",
        )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def get_generator_prompt_text() -> str:
    """Return the V1.1 AI formatter prompt text from docs/GENERATOR_PROMPT_V1_1.txt."""
    if PROMPT_DOC_PATH.is_file():
        return PROMPT_DOC_PATH.read_text(encoding="utf-8")
    return "\n".join(SAMPLE_V1_1_LINES)

