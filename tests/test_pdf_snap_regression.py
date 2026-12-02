"""Regression tests for complex mock-test PDF parsing patterns (SNAP/SIBM-style edge cases)."""

from __future__ import annotations

import pymupdf

from services.importers.pdf_importer import PdfImporter


def _build_multiline_pdf(path, pages_spec: list[tuple[list[str], list[str]]]) -> None:
    """Create a multi-page text PDF with body lines and bottom-margin footers."""
    doc = pymupdf.open()
    for body_lines, footer_lines in pages_spec:
        page = doc.new_page(width=595, height=842)
        y = 44
        for line in body_lines:
            page.insert_text((44, y), line, fontsize=10)
            y += 14
        fy = 792
        for fline in footer_lines:
            page.insert_text((44, fy), fline, fontsize=9)
            fy += 14
    doc.save(str(path))
    doc.close()


def test_snap_regression_patterns_end_to_end(tmp_path):
    """Verify Q4/Q5 blanks, Q8 missing opts, dup Q10, Q14 S1/P-S, Q20 numbered list, Q30 split+fmt, Q33/Q36 Roman I./II., headers & footers."""
    pdf_path = tmp_path / "snap_regression.pdf"

    footer = "SNAP Mock Test by SIBM Pune - Structured Import Format"
    pages = [
        (
            [
                "EXAM TITLE: SNAP Mock Test by SIBM Pune",
                "TOTAL QUESTIONS: 10",
                "SECTION: SNAP General English",
                "Q4. Instructions [4-5]: Choose the option that completes the blank.",
                "The director asked for a report on the consultant, _____ he was told had resigned.",
                "A) who",
                "B) whom",
                "C) whoever",
                "D) whomever",
                "Q5. Instructions [4-5]: Choose the option that completes the blank.",
                "Give the award to _____ you think will use it best.",
                "A) who",
                "B) whom",
                "C) whoever",
                "D) whomever",
            ],
            [footer, "Page 1 of 4"],
        ),
        (
            [
                "Q8. Choose the word which best expresses the meaning of the word Foist.",
                "A) Bestow",
                "[FORMAT ISSUE: Options B, C, and D text are missing/obscured on source page 2]",
                "Q10. Find the correctly spelt word.",
                "A) Committee",
                "B) Comittee",
                "C) Commitee",
                "D) Commite",
                "Q10. Pick the best completion:",
                "No sooner had we passed the cave than...",
                "A) a sudden roar emerged.",
                "B) the villagers spoke.",
                "C) we planned ahead.",
                "D) the sun set.",
                "[FORMAT ISSUE: Duplicate question number 10 in source]",
            ],
            [footer, "Page 2 of 4"],
        ),
        (
            [
                "SECTION: Analytical & Logical Reasoning",
                "Q14. Find the proper order of P, Q, R, S:",
                "S1: First fixed sentence.",
                "P. First middle sentence.",
                "Q. Second middle sentence.",
                "R. Third middle sentence.",
                "S. Fourth middle sentence.",
                "S2: Final fixed sentence.",
                "A) PRSQ",
                "B) SRPQ",
                "C) QRSP",
                "D) RPSQ",
                "Q20. Arrange the words in dictionary sequence:",
                "1. Juncture",
                "2. Justice",
                "3. Jumbo",
                "4. Junior",
                "A) 3, 4, 1, 2",
                "B) 3, 1, 4, 2",
                "C) 3, 4, 2, 1",
                "D) 4, 3, 1, 2",
                "Q30. Each [FORMAT ISSUE: Instruction text truncated",
                "on source page 3]",
                "A) Only I follows",
            ],
            [footer, "Page 3 of 4"],
        ),
        (
            [
                "B) Only II follows",
                "C) Both I and II follow",
                "D) Neither I nor II follows",
                "Q33. Statement: All scientists are hardworking. Some are not well\ufffdpaid.",
                "Conclusions:",
                "I. Some scientists are not well-paid.",
                "II. Some well-paid people are scientists.",
                "A) Only conclusion I follows",
                "B) Only conclusion II follows",
                "C) Both I and II follow",
                "D) Neither I nor II follows",
                "Q36. Statement: Primary education quality needs urgent reform.",
                "Assumptions:",
                "I. Private schools provide better primary education.",
                "II. The government has the capability to improve its schools.",
                "A) Only assumption I is implicit",
                "B) Only assumption II is implicit",
                "C) Both I and II are implicit",
                "D) Neither I nor II is implicit",
                "=== ANSWER KEY ===",
                "4. A",
                "5. C",
                "10. A",
                "14. B",
                "20. B",
                "30. D",
                "33. B",
                "36. B",
                "[FORMAT ISSUE: Key for missing question skipped]",
            ],
            [footer, "Page 4 of 4"],
        ),
    ]

    _build_multiline_pdf(pdf_path, pages)
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="snap-reg", user_id=1)
    qs = imp.parse(pdf_path)

    # All 10 question blocks (including both duplicate Q10 blocks) must be preserved
    assert len(qs) == 10
    assert [q["number"] for q in qs] == [4, 5, 8, 10, 10, 14, 20, 30, 33, 36]

    meta = imp.last_metadata.get("exam_meta") or {}
    assert meta.get("title") == "SNAP Mock Test by SIBM Pune"
    assert meta.get("total_questions") == 10

    # Q4 & Q5: blank in stem WITH options stay choice questions with all 4 options intact
    q4, q5 = qs[0], qs[1]
    assert q4["question_type"] == "single_correct"
    assert q5["question_type"] == "single_correct"
    assert q4["subject"] == "SNAP General English"
    assert list(q4["options"].keys()) == ["A", "B", "C", "D"]
    assert list(q5["options"].keys()) == ["A", "B", "C", "D"]
    assert q5["options"]["D"] == "whomever"
    assert footer not in q5["options"]["D"]
    assert "Page 1 of 4" not in q5["options"]["D"]
    assert q4["low_confidence"] is False and q5["low_confidence"] is False

    # Q8: missing options -> low_confidence, clean [FORMAT ISSUE] extracted into warnings
    q8 = qs[2]
    assert q8["low_confidence"] is True
    assert q8["options"] == {"A": "Bestow"}
    assert "[FORMAT ISSUE" not in q8["options"]["A"]
    assert any("missing/obscured" in w for w in q8["warnings"])

    # Both Q10 entries preserved and flagged low_confidence
    q10a, q10b = qs[3], qs[4]
    assert q10a["number"] == 10 and q10b["number"] == 10
    assert q10a["low_confidence"] is True and q10b["low_confidence"] is True
    assert any("Duplicate question number Q10" in w for w in q10a["warnings"])
    assert any("Duplicate question number 10 in source" in w for w in q10b["warnings"])
    assert "[FORMAT ISSUE" not in q10b["options"]["D"]

    # Q14 & Q20: subject updated from SECTION:, S1..S2 and 1..4 kept in stem, zero false question splits
    q14, q20 = qs[5], qs[6]
    assert q14["subject"] == "Analytical & Logical Reasoning"
    assert "S1:" in q14["text"] and "S2:" in q14["text"]
    assert list(q14["options"].keys()) == ["A", "B", "C", "D"]
    assert q14["low_confidence"] is False
    assert "1. Juncture" in q20["text"] and "4. Junior" in q20["text"]
    assert list(q20["options"].keys()) == ["A", "B", "C", "D"]
    assert q20["low_confidence"] is False

    # Q30: cross-page split options + multi-line wrapped [FORMAT ISSUE] cleanly moved to warnings
    q30 = qs[7]
    assert list(q30["options"].keys()) == ["A", "B", "C", "D"]
    assert "[FORMAT ISSUE" not in q30["text"]
    assert q30["low_confidence"] is True
    assert any("Instruction text truncated on source page 3" in w for w in q30["warnings"])
    assert q30["correct_option"] == "D"

    # Q33 & Q36: isolated U+FFFD repaired to '-', Roman I./II. never hijack Option I
    q33, q36 = qs[8], qs[9]
    assert "well-paid" in q33["text"]
    assert "I. Some scientists are not well-paid." in q33["text"]
    assert "II. Some well-paid people are scientists." in q33["text"]
    assert list(q33["options"].keys()) == ["A", "B", "C", "D"]
    assert q33["low_confidence"] is False
    assert q33["confidence"] == 1.0
    assert q33["correct_option"] == "B"

    assert "I. Private schools provide better primary education." in q36["text"]
    assert list(q36["options"].keys()) == ["A", "B", "C", "D"]
    assert q36["low_confidence"] is False
    assert q36["confidence"] == 1.0
    assert q36["correct_option"] == "B"


def test_snap_duplicate_stem_and_v1_format_issue_warnings(tmp_path):
    """Fuzzy matching question stems across different numbers & V1 [FORMAT ISSUE] markers trigger low_confidence."""
    pdf_path = tmp_path / "dup_stem_v1.pdf"
    pages = [
        (
            [
                "FORMAT: V1.1",
                "EXAM TYPE: 1 HOUR",
                "TOTAL QUESTIONS: 2",
                "Q1. If a train travels at a constant speed of 60 km/h for 3 hours, find the distance.",
                "A) 120 km",
                "B) 150 km",
                "C) 180 km",
                "D) 200 km",
                "Q2. If a train travels at a constant speed of 60 km/h for 3 hours, find the distance!",
                "[FORMAT ISSUE: Diagram for Q2 omitted in source]",
                "A) 120 km",
                "B) 150 km",
                "C) 180 km",
                "D) 200 km",
                "=== ANSWER KEY ===",
                "1. C",
                "2. C",
            ],
            [],
        )
    ]
    _build_multiline_pdf(pdf_path, pages)
    imp = PdfImporter(upload_dir=tmp_path / "u2", job_id="dup-v1", user_id=1)
    qs = imp.parse(pdf_path)

    assert len(qs) == 2
    assert qs[0]["low_confidence"] is False
    assert qs[1]["low_confidence"] is True
    assert "[FORMAT ISSUE" not in qs[1]["text"]
    assert any("Diagram for Q2 omitted in source" in w for w in qs[1]["warnings"])
    assert any("Possible duplicate of Q1" in w for w in qs[1]["warnings"])

