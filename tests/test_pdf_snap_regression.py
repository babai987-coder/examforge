"""Synthetic parser regression tests mirroring complex mock-test layout quirks with original text."""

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


def test_synthetic_complex_mock_patterns_end_to_end(tmp_path):
    """Verify synthetic equivalents of all tricky structural quirks with original text."""
    pdf_path = tmp_path / "synthetic_mock_regression.pdf"

    footer = "ExamForge Synthetic Mock Series - Practice Booklet"
    pages = [
        (
            [
                "EXAM TITLE: Synthetic Aptitude Mock Series",
                "TOTAL QUESTIONS: 12",
                "SECTION: Verbal Skills",
                "Q4. Instructions [4-5]: Select the word that fits each blank accurately.",
                "Neither the coordinator nor the mentors _____ convinced by the draft proposal.",
                "A) was",
                "B) were",
                "C) has been",
                "D) are being",
                "Q5. Instructions [4-5]: Select the word that fits each blank accurately.",
                "Pass the notebook to _____ arrives at the laboratory first.",
                "A) who",
                "B) whom",
                "C) whoever",
                "D) whomever",
            ],
            [footer, "Page 1 of 4"],
        ),
        (
            [
                "Q8. Pick the closest synonym of the word Alacrity.",
                "A) Eagerness",
                "[FORMAT ISSUE: Options B, C, and D text are missing/obscured on source page 2]",
                "Q10. Select the correctly spelled word.",
                "A) Accommodate",
                "B) Acommodate",
                "C) Accomodate",
                "D) Acomodate",
                "Q10. Choose the logical completion for the sentence:",
                "Hardly had the observatory opened its dome when...",
                "A) clouds cleared across the valley.",
                "B) astronomers unpacked heavy tripods.",
                "C) visitors queued outside the gate.",
                "D) lanterns were lit along the trail.",
                "[FORMAT ISSUE: Duplicate question number 10 in source]",
            ],
            [footer, "Page 2 of 4"],
        ),
        (
            [
                "SECTION: Analytical Puzzles",
                "Q14. Arrange segments P, Q, R, S between fixed sentences S1 and S2:",
                "S1: Urban planners redesigned the riverfront promenade last autumn.",
                "P. Native reeds were planted along the northern embankment to slow erosion.",
                "Q. Solar lanterns soon lined the pedestrian cycle path for evening commuters.",
                "R. Local cafes opened shaded terraces overlooking the newly built footbridge.",
                "S. Weekend foot traffic doubled within two months of the reopening.",
                "S2: The corridor now serves as both a flood buffer and a civic gathering space.",
                "A) PQRS",
                "B) RPSQ",
                "C) QSPR",
                "D) SPQR",
                "Q20. Order the following terms alphabetically:",
                "1. Lantern",
                "2. Lintel",
                "3. Lagoon",
                "4. Lattice",
                "A) 3, 1, 4, 2",
                "B) 3, 4, 1, 2",
                "C) 1, 3, 2, 4",
                "D) 4, 3, 1, 2",
                "Q21. Instructions [21-22]: Five bakers L, M, N, O, and P occupy booths 1 to 5.",
                "M is next to P but not at an end. How many arrangements place L at booth 1?",
                "A) 2",
                "B) 4",
                "C) 6",
                "D) 8",
                "Q22. Instructions [21-22]: Five bakers L, M, N, O, and P occupy booths 1 to 5.",
                "M is next to P but not at an end. Which baker cannot sit opposite booth 3?",
                "A) L",
                "B) N",
                "C) O",
                "D) P",
            ],
            [footer, "Page 3 of 4"],
        ),
        (
            [
                "Q30. Each [FORMAT ISSUE: Instruction text truncated",
                "on source page 4]",
                "A) Only I follows",
                "B) Only II follows",
                "C) Both I and II follow",
                "D) Neither I nor II follows",
                "Q33. Statement: All archivists are methodical. Some methodical clerks are time\ufffdpressed.",
                "Also, well-",
                "organized desks prevent avoidable errors.",
                "Conclusions:",
                "I. Some archivists are time-pressed.",
                "II. Some methodical clerks work in archives.",
                "A) Only conclusion I follows",
                "B) Only conclusion II follows",
                "C) Both I and II follow",
                "D) Neither I nor II follows",
                "Q36. Statement: Municipal libraries plan to extend weekend hours during exams.",
                "Assumptions:",
                "I. Students frequently use quiet study halls on weekends.",
                "II. Librarians can rotate shifts to staff extended hours.",
                "A) Only assumption I is implicit",
                "B) Only assumption II is implicit",
                "C) Both I and II are implicit",
                "D) Neither I nor II is implicit",
                "=== ANSWER KEY ===",
                "1. B",
                "2. C",
                "3. A",
                "4. A",
                "5. A",
                "6. A",
                "7. A",
                "8. A",
                "9. D",
                "10. B",
                "12. C",
                "[FORMAT ISSUE: Key skips entry 11 intentionally]",
            ],
            [footer, "Page 4 of 4"],
        ),
    ]

    _build_multiline_pdf(pdf_path, pages)
    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="synth-reg", user_id=1)
    qs = imp.parse(pdf_path)

    # All 12 question blocks (including both duplicate Q10 blocks) must be preserved
    assert len(qs) == 12
    assert [q["number"] for q in qs] == [4, 5, 8, 10, 10, 14, 20, 21, 22, 30, 33, 36]

    meta = imp.last_metadata.get("exam_meta") or {}
    assert meta.get("title") == "Synthetic Aptitude Mock Series"
    assert meta.get("total_questions") == 12

    # Q4 & Q5: blank in stem WITH options stay choice questions with all 4 options intact
    q4, q5 = qs[0], qs[1]
    assert q4["question_type"] == "single_correct"
    assert q5["question_type"] == "single_correct"
    assert q4["subject"] == "Verbal Skills"
    assert list(q4["options"].keys()) == ["A", "B", "C", "D"]
    assert list(q5["options"].keys()) == ["A", "B", "C", "D"]
    assert q5["options"]["D"] == "whomever"
    assert footer not in q5["options"]["D"]
    assert "Page 1 of 4" not in q5["options"]["D"]
    assert q4["low_confidence"] is False and q5["low_confidence"] is False

    # Q8: missing options -> low_confidence, clean [FORMAT ISSUE] extracted into warnings
    q8 = qs[2]
    assert q8["low_confidence"] is True
    assert q8["options"] == {"A": "Eagerness"}
    assert "[FORMAT ISSUE" not in q8["options"]["A"]
    assert any("missing/obscured" in w for w in q8["warnings"])

    # Both Q10 entries preserved and flagged low_confidence
    q10a, q10b = qs[3], qs[4]
    assert q10a["number"] == 10 and q10b["number"] == 10
    assert q10a["low_confidence"] is True and q10b["low_confidence"] is True
    assert any("Duplicate question number Q10" in w for w in q10a["warnings"])
    assert any("Duplicate question number 10 in source" in w for w in q10b["warnings"])
    assert "[FORMAT ISSUE" not in q10b["options"]["D"]

    # Q14 & Q20: subject updated from SECTION:, S1..S2 and 1..4 kept in stem
    q14, q20 = qs[5], qs[6]
    assert q14["subject"] == "Analytical Puzzles"
    assert "S1:" in q14["text"] and "S2:" in q14["text"]
    assert list(q14["options"].keys()) == ["A", "B", "C", "D"]
    assert q14["low_confidence"] is False
    assert "1. Lantern" in q20["text"] and "4. Lattice" in q20["text"]
    assert list(q20["options"].keys()) == ["A", "B", "C", "D"]
    assert q20["low_confidence"] is False

    # Q21 & Q22: shared instruction context NOT falsely flagged as duplicate stems
    q21, q22 = qs[7], qs[8]
    assert q21["low_confidence"] is False
    assert q22["low_confidence"] is False
    assert not any("Possible duplicate" in w for w in q22["warnings"])

    # Q30: multi-line wrapped [FORMAT ISSUE] moved cleanly to warnings
    q30 = qs[9]
    assert list(q30["options"].keys()) == ["A", "B", "C", "D"]
    assert "[FORMAT ISSUE" not in q30["text"]
    assert q30["low_confidence"] is True
    assert any("Instruction text truncated on source page 4" in w for w in q30["warnings"])

    # Q33 & Q36: U+FFFD & hyphenated wraps repaired, Roman I./II. never hijack Option I
    q33, q36 = qs[10], qs[11]
    assert "time-pressed" in q33["text"]
    assert "wellorganized" in q33["text"] or "well-organized" in q33["text"]
    assert "I. Some archivists are time-pressed." in q33["text"]
    assert "II. Some methodical clerks work in archives." in q33["text"]
    assert list(q33["options"].keys()) == ["A", "B", "C", "D"]
    assert q33["low_confidence"] is False

    assert "I. Students frequently use quiet study halls on weekends." in q36["text"]
    assert list(q36["options"].keys()) == ["A", "B", "C", "D"]
    assert q36["low_confidence"] is False


def test_synthetic_duplicate_stem_and_v1_format_issue_warnings(tmp_path):
    """Fuzzy matching identical question stems across different numbers & V1 [FORMAT ISSUE] markers trigger low_confidence."""
    pdf_path = tmp_path / "dup_stem_v1.pdf"
    pages = [
        (
            [
                "FORMAT: V1.1",
                "EXAM TYPE: 1 HOUR",
                "TOTAL QUESTIONS: 2",
                "Q1. A cyclist rides at a steady pace of 18 km/h for 4 hours. How far does the cyclist travel?",
                "A) 54 km",
                "B) 64 km",
                "C) 72 km",
                "D) 80 km",
                "Q2. A cyclist rides at a steady pace of 18 km/h for 4 hours. How far does the cyclist travel!",
                "[FORMAT ISSUE: Route map omitted in source]",
                "A) 54 km",
                "B) 64 km",
                "C) 72 km",
                "D) 80 km",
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
    assert any("Route map omitted in source" in w for w in qs[1]["warnings"])
    assert any("Possible duplicate of Q1" in w for w in qs[1]["warnings"])
