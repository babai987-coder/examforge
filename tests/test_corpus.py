"""10-PDF synthetic parser test corpus with golden-output assertions and accuracy logging."""

from __future__ import annotations

import logging
import pymupdf
from PIL import Image, ImageDraw

from services.importers.pdf_importer import PdfImporter

logger = logging.getLogger("examforge.corpus")


def _build_text_pdf(path, pages: list[list[tuple[int, int, str]]]) -> None:
    doc = pymupdf.open()
    for items in pages:
        page = doc.new_page(width=595, height=842)
        for x, y, txt in items:
            page.insert_text((x, y), txt, fontsize=10)
    doc.save(str(path))
    doc.close()


def _build_image_only_pdf(path, tmp_dir) -> None:
    img_path = tmp_dir / "blank_scan.png"
    im = Image.new("RGB", (600, 800), "white")
    draw = ImageDraw.Draw(im)
    draw.rectangle([40, 40, 560, 300], outline="black", width=3)
    im.save(img_path)

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(pymupdf.Rect(30, 30, 565, 800), filename=str(img_path))
    doc.save(str(path))
    doc.close()


def test_10_pdf_parser_corpus(tmp_path):
    corpus = []

    # 1. Single column
    p1 = tmp_path / "01_single_col.pdf"
    _build_text_pdf(p1, [[(45, 50, "1. Unit of energy?"), (45, 68, "A) Joule"), (45, 84, "B) Watt"), (45, 100, "C) Volt"), (45, 116, "D) Ohm")]])
    corpus.append(("01_single_col", p1, 1, "single_correct"))

    # 2. Two-column layout
    p2 = tmp_path / "02_two_col.pdf"
    _build_text_pdf(
        p2,
        [[
            (40, 50, "1. Left col Q1?"), (40, 66, "A) One"), (40, 82, "B) Two"), (40, 98, "C) Three"), (40, 114, "D) Four"),
            (320, 50, "2. Right col Q2?"), (320, 66, "A) Red"), (320, 82, "B) Blue"), (320, 98, "C) Green"), (320, 114, "D) Yellow"),
        ]],
    )
    corpus.append(("02_two_col", p2, 2, "single_correct"))

    # 3. Options in a single row
    p3 = tmp_path / "03_row_opts.pdf"
    _build_text_pdf(p3, [[(45, 50, "1. Value of 5 * 5?"), (45, 68, "a. 10   b. 20   c. 25   d. 30")]])
    corpus.append(("03_row_opts", p3, 1, "single_correct"))

    # 4. Passage-based
    p4 = tmp_path / "04_passage.pdf"
    _build_text_pdf(
        p4,
        [[
            (45, 50, "Passage (Q. 1-2): Water boils at 100 C at 1 atm."),
            (45, 72, "1. Boiling point of water?"), (45, 88, "A) 0 C  B) 50 C  C) 100 C  D) 200 C"),
            (45, 110, "2. Pressure assumed?"), (45, 126, "A) 1 atm  B) 2 atm  C) 5 atm  D) 10 atm"),
        ]],
    )
    corpus.append(("04_passage", p4, 2, "passage"))

    # 5. Math-heavy (auto-snapshot attachment)
    p5 = tmp_path / "05_math_heavy.pdf"
    _build_text_pdf(p5, [[(45, 50, "1. Evaluate ∫∑√∞±×÷≠≤≥ x dx."), (45, 68, "A) 1  B) 2  C) 3  D) 4")]])
    corpus.append(("05_math_heavy", p5, 1, "single_correct"))

    # 6. Assertion-Reason
    p6 = tmp_path / "06_assertion_reason.pdf"
    _build_text_pdf(
        p6,
        [[
            (45, 50, "1. Assertion (A): Metals conduct electricity. Reason (R): They have free electrons."),
            (45, 68, "A) Both true  B) Both false  C) A true R false  D) A false R true"),
        ]],
    )
    corpus.append(("06_assertion_reason", p6, 1, "assertion_reason"))

    # 7. True / False
    p7 = tmp_path / "07_true_false.pdf"
    _build_text_pdf(p7, [[(45, 50, "1. True or False: The Earth orbits the Sun."), (45, 68, "A) True  B) False  C) N/A  D) Unknown")]])
    corpus.append(("07_true_false", p7, 1, "true_false"))

    # 8. Fill in the blank
    p8 = tmp_path / "08_fill_blank.pdf"
    _build_text_pdf(p8, [[(45, 50, "1. The chemical formula for water is ____."), (45, 68, "A) H2O  B) CO2  C) NaCl  D) O2")]])
    corpus.append(("08_fill_blank", p8, 1, "fill_blank"))

    # 9. Numerical question
    p9 = tmp_path / "09_numerical.pdf"
    _build_text_pdf(p9, [[(45, 50, "1. Numerical value of 12 + 30 is equal to what integer?")]])
    corpus.append(("09_numerical", p9, 1, "numerical"))

    # 10. Snapshot-only (0 text -> Snapshot Mode fallback)
    p10 = tmp_path / "10_snapshot_only.pdf"
    _build_image_only_pdf(p10, tmp_path)
    corpus.append(("10_snapshot_only", p10, 1, "single_correct"))

    total_expected = 0
    total_detected = 0
    for name, pdf_path, expected_cnt, expected_type in corpus:
        imp = PdfImporter(upload_dir=tmp_path, job_id=name)
        qs = imp.parse(pdf_path)
        total_expected += expected_cnt
        total_detected += len(qs)
        assert len(qs) == expected_cnt, f"{name}: expected {expected_cnt}, got {len(qs)}"
        assert qs[0]["question_type"] == expected_type, f"{name}: expected {expected_type}, got {qs[0]['question_type']}"
        if name == "10_snapshot_only":
            assert qs[0]["is_snapshot"] is True
            assert qs[0]["image_path"] is not None

    accuracy = (total_detected / total_expected) * 100.0
    logger.info("Corpus parse accuracy: %.1f%% (%d/%d)", accuracy, total_detected, total_expected)
    assert accuracy == 100.0

