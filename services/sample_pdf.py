"""Generate the downloadable ExamForge Format V1.1 24-question reference & sample PDF."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PROMPT_DOC_PATH = Path(__file__).resolve().parent.parent / "docs" / "GENERATOR_PROMPT_V1_1.txt"

HOW_TO_WRITE_LEGEND_LINES: list[str] = [
    "HOW TO WRITE QUESTIONS — EXAMFORGE FORMAT V1.1 QUICK LEGEND",
    "1. Number questions 1 to N continuously with no duplicates, and make === ANSWER KEY === exactly N lines in order.",
    "2. Supported tags on each question line: [Topic: Name] [Difficulty: Easy|Medium|Hard] [Type: MCQ|MULTI|TF|TITA|FILL|Assertion_Reason|Match_Following|Passage] [Marks: num] [Negative: num]",
    "3. Choice types (MCQ, MULTI, TF, Assertion_Reason, Match_Following, Passage) support 2 to 10 contiguous options A) through J).",
    "4. Shared reading passages use 'Passage (Q. a-b): <text>' before the linked questions; shared directions use 'Instructions [a-b]: <text>'.",
    "5. Typed questions (TITA and FILL) omit A)/B) options. FILL uses '_____' for each blank.",
    "6. Answer-key styles supported in === ANSWER KEY ===:",
    "   - Single / TF:  B        |   Multiple correct:  A, B, D",
    "   - Exact TITA:   42       |   Numeric tolerance: 3.14 ±0.05 (or +/-)",
    "   - Alternatives: 0.75 | 3/4   |   Multi-blank FILL:  sunlight | light ;; plant | leaf",
    "7. Upload this sample PDF directly in Take Test -> Upload PDF to verify every type end-to-end.",
]

SAMPLE_V1_1_LINES: list[str] = [
    "FORMAT: V1.1",
    "EXAM TITLE: ExamForge V1.1 Reference Sample Paper (24 Questions — All Types)",
    "EXAM TYPE: 1 HOUR",
    "TOTAL QUESTIONS: 24",
    "MARKS PER CORRECT: 4.0",
    "NEGATIVE MARKING: 1.0",
    "SUBMIT UNLOCK: 0",
    "SECTION: Verbal & Reading Comprehension",
    "Passage (Q. 1-3): Coastal kelp forests anchor diverse marine ecosystems along temperate shorelines. Cold, nutrient-rich upwelling currents sustain rapid canopy growth, sheltering juvenile rockfish and sea otters while damping storm wave energy before it reaches intertidal mudflats.",
    "Q1. [Topic: Ecology] [Difficulty: Easy] [Type: Passage] What oceanographic process directly sustains the rapid growth of coastal kelp forests?",
    "A) Warm surface lagoons",
    "B) Cold, nutrient-rich upwelling currents",
    "C) Deep abyssal volcanic vents",
    "D) Tropical monsoon rains",
    "Q2. [Topic: Ecology] [Difficulty: Medium] [Type: Passage] Besides sheltering juvenile fish, what coastal protection role is explicitly mentioned for kelp canopies?",
    "A) Damping storm wave energy",
    "B) Generating coral limestone reefs",
    "C) Filtering deep trench sediment",
    "D) Redirecting polar icebergs",
    "Q3. [Topic: Vocabulary] [Difficulty: Easy] [Type: Passage] In the passage, the word 'temperate' most closely refers to:",
    "A) Extreme polar glaciers",
    "B) Mild mid-latitude regions",
    "C) Arid desert basins",
    "D) High-altitude plateaus",
    "Q4. [Topic: Grammar] [Difficulty: Easy] [Type: MCQ] [Marks: 3] [Negative: 0.75] Instructions [4-5]: Select the word that accurately completes each blank.",
    "Neither the curator nor the archivists _____ notified about the early exhibit preview.",
    "A) was",
    "B) were",
    "C) is",
    "D) has been",
    "Q5. [Topic: Grammar] [Difficulty: Medium] [Type: MCQ] [Marks: 3] [Negative: 0.75] Instructions [4-5]: Select the word that accurately completes each blank.",
    "Award the fellowship to _____ submits the cleanest experimental design.",
    "A) who",
    "B) whom",
    "C) whoever",
    "D) whomever",
    "Q6. [Topic: Astronomy] [Difficulty: Easy] [Type: TF] Venus rotates in the opposite direction to most other planets in our solar system.",
    "A) True",
    "B) False",
    "SECTION: Analytical Reasoning & Logic",
    "Q7. [Topic: Parity] [Difficulty: Easy] [Type: MCQ] When an odd integer is multiplied by an even integer, the product is:",
    "A) Always even",
    "B) Always odd",
    "C) Either prime or zero",
    "Q8. [Topic: Chemistry] [Difficulty: Easy] [Type: MCQ] What is the chemical symbol for elemental silver?",
    "A) Ag",
    "B) Au",
    "Q9. [Topic: Number Theory] [Difficulty: Medium] [Type: MULTI] [Marks: 4] [Negative: 0] Which of the following prime numbers divide 210 cleanly?",
    "A) 2",
    "B) 3",
    "C) 4",
    "D) 5",
    "E) 9",
    "Q10. [Topic: Decimal Digits] [Difficulty: Medium] [Type: MCQ] Which decimal digit occupies the units place of 7^2?",
    "A) 0",
    "B) 1",
    "C) 2",
    "D) 3",
    "E) 4",
    "F) 5",
    "G) 6",
    "H) 7",
    "I) 8",
    "J) 9",
    "Q11. [Topic: Materials] [Difficulty: Medium] [Type: Assertion_Reason] Assertion (A): Diamond is harder than graphite. Reason (R): Carbon atoms in diamond form a rigid 3D tetrahedral covalent network.",
    "A) Both A and R are true, and R is the correct explanation of A.",
    "B) Both A and R are true, but R is not the correct explanation of A.",
    "C) A is true, but R is false.",
    "D) A is false, but R is true.",
    "Q12. [Topic: Physics Units] [Difficulty: Easy] [Type: Match_Following] Match physical quantities with SI units: Item 1 Energy, Item 2 Power, Item 3 Electric Potential, Item 4 Resistance -> (p) Volt, (q) Watt, (r) Joule, (s) Ohm.",
    "A) 1-p, 2-q, 3-r, 4-s",
    "B) 1-r, 2-p, 3-q, 4-s",
    "C) 1-r, 2-q, 3-p, 4-s",
    "D) 1-s, 2-q, 3-p, 4-r",
    "Q13. [Topic: Syllogisms] [Difficulty: Hard] [Type: MCQ] Statements: All analysts are careful. Some careful writers create mock tests.",
    "Conclusions:",
    "I. Some analysts create mock tests.",
    "II. Some writers are careful.",
    "A) Only conclusion I follows",
    "B) Only conclusion II follows",
    "C) Both I and II follow",
    "D) Neither I nor II follows",
    "Q14. [Topic: Dictionary Order] [Difficulty: Easy] [Type: MCQ] Arrange the words in alphabetical dictionary order:",
    "1. Meridian",
    "2. Meadow",
    "3. Metric",
    "4. Medal",
    "A) 2, 4, 1, 3",
    "B) 4, 2, 1, 3",
    "C) 4, 1, 2, 3",
    "D) 2, 1, 4, 3",
    "SECTION: Quantitative & Data Aptitude",
    "Q15. [Topic: Arithmetic] [Difficulty: Easy] [Type: TITA] [Marks: 3] [Negative: 0] Type the exact integer value of 15 squared minus 183.",
    "Q16. [Topic: Mensuration] [Difficulty: Medium] [Type: Numerical] Compute the area of a circle of radius 1.0 to two decimal places (numerical tolerance allowed).",
    "Q17. [Topic: Mechanics] [Difficulty: Medium] [Type: TITA] [Negative: 0] Enter standard Earth gravitational acceleration in m/s^2 to two decimals.",
    "Q18. [Topic: Fractions] [Difficulty: Easy] [Type: TITA] Express three-quarters in either decimal form or simplest fraction form (type your answer).",
    "Q19. [Topic: Geography] [Difficulty: Easy] [Type: TITA] Name the capital city of Japan.",
    "Q20. [Topic: Biology] [Difficulty: Medium] [Type: FILL] [Marks: 5] [Negative: 0] In photosynthesis, _____ provides energy for chloroplasts inside _____ cells.",
    "Q21. [Topic: Chemistry] [Difficulty: Easy] [Type: FILL] Complete the balanced states: solid ice melts into _____ liquid and boils into _____ vapor.",
    "Q22. [Topic: Algebra] [Difficulty: Medium] [Type: MCQ] If 3x + 7 = 22, what is the value of 2x - 1?",
    "A) 7",
    "B) 9",
    "C) 10",
    "D) 11",
    "Q23. [Topic: Combinatorics] [Difficulty: Hard] [Type: MCQ] [Marks: 5] [Negative: 1] How many distinct 3-letter arrangements can be chosen from the word 'CAT'?",
    "A) 3",
    "B) 6",
    "C) 9",
    "D) 12",
    "Q24. [Topic: Ratios] [Difficulty: Medium] [Type: TITA] A recipe mixes flour and sugar in a 3:2 ratio for 500 grams total. How many grams of flour are needed?",
    "=== ANSWER KEY ===",
    "1. B",
    "2. A",
    "3. B",
    "4. B",
    "5. C",
    "6. A",
    "7. A",
    "8. A",
    "9. A, B, D",
    "10. J",
    "11. A",
    "12. C",
    "13. B",
    "14. B",
    "15. 42",
    "16. 3.14 ±0.05",
    "17. 9.81 +/-0.02",
    "18. 0.75 | 3/4",
    "19. Tokyo",
    "20. sunlight | light ;; plant | leaf",
    "21. water | liquid water ;; steam | water vapor",
    "22. B",
    "23. B",
    "24. 300",
    "=== SOLUTIONS ===",
    "S1. Answer: B. Upwelling currents deliver cold nutrients that fuel rapid kelp growth.",
    "S2. Answer: A. Kelp canopies damp incoming storm wave energy before it hits shorelines.",
    "S3. Answer: B. Temperate denotes mild mid-latitude coastal belts.",
    "S4. Answer: B. With 'neither ... nor', the verb agrees with the nearer plural noun 'archivists'.",
    "S5. Answer: C. 'Whoever' serves as subject of the verb 'submits'.",
    "S6. Answer: A. Venus exhibits retrograde axial rotation.",
    "S7. Answer: A. An even factor guarantees an even product (2n).",
    "S8. Answer: A. Silver derives its symbol Ag from Latin 'argentum'.",
    "S9. Answer: A, B, D. 210 = 2 * 3 * 5 * 7, so 2, 3, and 5 divide 210 cleanly.",
    "S10. Answer: J. 7^2 = 49, whose units digit is 9 (Option J).",
    "S11. Answer: A. Diamond's 3D sp3 tetrahedral lattice gives extreme hardness.",
    "S12. Answer: C. Joule=Energy, Watt=Power, Volt=Potential, Ohm=Resistance.",
    "S13. Answer: B. 'Some careful writers create mock tests' entails 'Some writers are careful'.",
    "S14. Answer: B. Alphabetical sequence is Medal (4), Meadow (2), Meridian (1), Metric (3).",
    "S15. Answer: 42. 15^2 - 183 = 225 - 183 = 42.",
    "S16. Answer: 3.14 ±0.05. Area = pi * 1^2 = 3.14159.",
    "S17. Answer: 9.81 +/-0.02. Standard g ≈ 9.81 m/s^2.",
    "S18. Answer: 0.75 | 3/4. Three-quarters equals both 3/4 and 0.75.",
    "S19. Answer: Tokyo. Tokyo is Japan's capital.",
    "S20. Answer: sunlight | light ;; plant | leaf. Chloroplasts in plant/leaf cells use light energy.",
    "S21. Answer: water | liquid water ;; steam | water vapor. Ice melts into liquid water and boils to steam.",
    "S22. Answer: B. 3x = 15 -> x = 5 -> 2(5) - 1 = 9.",
    "S23. Answer: B. 3! = 6 permutations of C, A, T.",
    "S24. Answer: 300. Flour share is (3 / 5) * 500 = 300 grams.",
]


@lru_cache(maxsize=1)
def build_sample_v1_1_pdf_bytes() -> bytes:
    """Render a multi-page printable Format V1.1 reference sample PDF with a page-1 How-to legend and 24 questions."""
    import pymupdf

    doc = pymupdf.open()
    page_w, page_h = 595.0, 842.0
    margin_x = 42.0
    max_w = page_w - 2 * margin_x
    top_y = 44.0
    bottom_limit = 770.0

    def _draw_lines(page_obj: pymupdf.Page, lines_list: list[str], start_y: float) -> tuple[pymupdf.Page, float]:
        cur_p = page_obj
        y = start_y
        for raw_line in lines_list:
            is_bold = raw_line.startswith(
                ("HOW TO ", "FORMAT:", "EXAM ", "TOTAL ", "MARKS ", "NEGATIVE ", "SUBMIT ", "SECTION:", "===", "Passage ")
            )
            fontsize = 11.0 if raw_line.startswith("HOW TO ") else 9.6
            fontname = "hebo" if is_bold else "helv"
            words = raw_line.split(" ")
            wrapped: list[str] = []
            cur = ""
            for w in words:
                cand = f"{cur} {w}".strip() if cur else w
                if pymupdf.get_text_length(cand, fontname=fontname, fontsize=fontsize) <= max_w:
                    cur = cand
                else:
                    if cur:
                        wrapped.append(cur)
                    cur = w
            if cur:
                wrapped.append(cur)
            line_h = fontsize + 4.2
            extra_gap = 4.0 if raw_line.startswith(("HOW TO ", "SECTION:", "===")) else 1.5
            needed = len(wrapped) * line_h + extra_gap
            if y + needed > bottom_limit:
                cur_p = doc.new_page(width=page_w, height=page_h)
                y = top_y
            for ln in wrapped:
                cur_p.insert_text((margin_x, y), ln, fontsize=fontsize, fontname=fontname)
                y += line_h
            y += extra_gap
        return cur_p, y

    # Page 1: "How to write questions" Legend
    p1 = doc.new_page(width=page_w, height=page_h)
    _draw_lines(p1, HOW_TO_WRITE_LEGEND_LINES, top_y)

    # Page 2+: 24-question structured Format V1.1 paper
    p2 = doc.new_page(width=page_w, height=page_h)
    _draw_lines(p2, SAMPLE_V1_1_LINES, top_y)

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
