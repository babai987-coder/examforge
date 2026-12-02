"""Tests for PdfImporter and BaseImporter interface."""

from __future__ import annotations

import pymupdf
import pytest

from services.importers import BaseImporter, PdfImporter, get_importer


def _make_pdf(path, pages_text: list[str]) -> None:
    doc = pymupdf.open()
    for txt in pages_text:
        page = doc.new_page(width=595, height=842)
        y = 50
        for line in txt.splitlines():
            page.insert_text((45, y), line, fontsize=11)
            y += 16
    doc.save(str(path))
    doc.close()


def test_importer_registry_phase1():
    imp = get_importer("pdf")
    assert isinstance(imp, BaseImporter)
    with pytest.raises(ValueError, match="Phase 1"):
        get_importer("markdown")


def test_parse_multiple_question_and_option_formats(tmp_path):
    pdf_path = tmp_path / "multi_format.pdf"
    text = """ExamForge Header
1. What is the SI unit of force?
A) Joule
B) Newton
C) Watt
D) Pascal

Q2. Which gas is most abundant in Earth's atmosphere?
(a) Oxygen
(b) Carbon dioxide
(c) Nitrogen
(d) Argon

(3) Evaluate 2 + 3 * 4.
a. 14   b. 20   c. 24   d. 10

Question 4: Which planet is closest to the Sun?
1) Venus
2) Mars
3) Mercury
4) Earth
Page 1"""
    _make_pdf(pdf_path, [text])

    imp = PdfImporter(upload_dir=tmp_path)
    qs = imp.parse(pdf_path)

    assert len(qs) == 4
    assert qs[0]["number"] == 1 and qs[0]["options"]["B"] == "Newton"
    assert qs[1]["number"] == 2 and qs[1]["options"]["C"] == "Nitrogen"
    assert qs[2]["number"] == 3 and qs[2]["options"]["A"] == "14" and qs[2]["options"]["D"] == "10"
    assert qs[3]["number"] == 4 and qs[3]["options"]["C"] == "Mercury"
    assert all(q["confidence"] >= 0.75 for q in qs)


def test_shared_passage_and_header_stripping(tmp_path):
    pdf_path = tmp_path / "passage.pdf"
    p1 = """Mock Test Series 2026
Passage (Q. 1-2): A train travels at a constant speed of 60 km/h.
1. How far does it travel in 2 hours?
A) 60 km
B) 120 km
C) 180 km
D) 90 km
- 1 -"""
    p2 = """Mock Test Series 2026
2. How long does it take to cover 30 km?
A) 15 min
B) 30 min
C) 45 min
D) 60 min
- 2 -"""
    _make_pdf(pdf_path, [p1, p2])

    imp = PdfImporter(upload_dir=tmp_path)
    qs = imp.parse(pdf_path)
    assert len(qs) == 2
    assert "60 km/h" in (qs[0].get("passage") or "")
    assert "60 km/h" in (qs[1].get("passage") or "")
    assert "Mock Test Series" not in qs[0]["text"]


def test_inline_answer_key_and_low_confidence(tmp_path):
    pdf_path = tmp_path / "with_key.pdf"
    text = """1. Capital of France?
A) Berlin
B) Madrid
C) Paris
D) Rome

2. True or false?
A) Yes
B) No

3. Incomplete?
A) Only one

Answer Key
1. C
2. A
3. A"""
    _make_pdf(pdf_path, [text])

    imp = PdfImporter(upload_dir=tmp_path)
    qs = imp.parse(pdf_path)
    assert len(qs) == 3
    assert qs[0]["correct_option"] == "C"
    assert qs[1]["correct_option"] == "A"
    assert qs[1]["low_confidence"] is False
    assert qs[2]["low_confidence"] is True
    assert qs[2]["confidence"] < 0.75


def test_standalone_answer_key_and_solutions_pdf(tmp_path):
    ak_path = tmp_path / "key.pdf"
    _make_pdf(ak_path, ["1. B  2. D  3. A"])
    answers = PdfImporter.parse_answer_key_pdf(ak_path)
    assert answers == {1: "B", 2: "D", 3: "A"}

    sol_path = tmp_path / "solutions.pdf"
    _make_pdf(sol_path, ["Solution 1: Force equals mass times acceleration.\nSol. 2: Kinetic energy is 0.5*m*v^2."])
    parsed = PdfImporter.parse_solutions_pdf(sol_path, upload_dir=tmp_path)
    assert "mass times acceleration" in parsed["solutions"][1]
    assert "0.5*m*v^2" in parsed["solutions"][2]


def test_reject_non_pdf_upload(tmp_path):
    bad_file = tmp_path / "notes.txt"
    bad_file.write_text("not a pdf")
    imp = PdfImporter()
    with pytest.raises(ValueError, match="Only PDF files"):
        imp.parse(bad_file)

