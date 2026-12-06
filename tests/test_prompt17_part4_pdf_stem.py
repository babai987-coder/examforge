"""Tests for Prompt 17 Part 4: STEM PDF importer (code, tables, sub/superscripts, vector captions, groups)."""

from __future__ import annotations

import pymupdf

from services.importers.pdf_importer import PdfImporter


def test_part4_pdf_stem_code_table_math_diagrams_and_plain_guard(tmp_path):
    """Synthetic STEM PDF parses monospace code, ruled table -> GFM, sub/superscripts, captions & keeps plain safe."""
    pdf_path = tmp_path / "stem_layout.pdf"
    doc = pymupdf.open()

    # Page 1: Q1 with monospace code + Q2 plain text guard
    p1 = doc.new_page()
    p1.insert_text((40, 50), "1. Trace the output of this PyTorch snippet:", fontname="helv", fontsize=11)
    p1.insert_text((50, 72), "def forward(x):", fontname="cour", fontsize=10)
    p1.insert_text((72, 86), "return x * 2", fontname="cour", fontsize=10)
    p1.insert_text((40, 112), "A) 2x", fontname="helv", fontsize=10)
    p1.insert_text((40, 128), "B) x^2", fontname="helv", fontsize=10)
    p1.insert_text((40, 144), "C) 0", fontname="helv", fontsize=10)
    p1.insert_text((40, 160), "D) Error", fontname="helv", fontsize=10)

    # Q2: Plain text with 5 * 5 and snake_case must stay 'plain'
    p1.insert_text((40, 210), "2. Compute 5 * 5 using variable snake_case.", fontname="helv", fontsize=11)
    p1.insert_text((40, 232), "A) 20", fontname="helv", fontsize=10)
    p1.insert_text((40, 248), "B) 25", fontname="helv", fontsize=10)
    p1.insert_text((40, 264), "C) 30", fontname="helv", fontsize=10)
    p1.insert_text((40, 280), "D) 35", fontname="helv", fontsize=10)

    # Page 2: Q3 with ruled table + sub/superscript + Figure 1 vector plot with caption
    p2 = doc.new_page()
    p2.insert_text((40, 50), "3. Inspect the table and Figure 1 for x", fontname="helv", fontsize=11)
    p2.insert_text((228, 46), "2", fontname="helv", fontsize=7.5)
    p2.insert_text((234, 50), " accuracy:", fontname="helv", fontsize=11)

    # Draw ruled 2x2 table (50, 70) -> (260, 120)
    p2.draw_rect(pymupdf.Rect(50, 70, 260, 120), color=(0, 0, 0), width=1)
    p2.draw_line((155, 70), (155, 120), color=(0, 0, 0), width=1)
    p2.draw_line((50, 95), (260, 95), color=(0, 0, 0), width=1)
    p2.insert_text((65, 86), "Model", fontname="helv", fontsize=10)
    p2.insert_text((170, 86), "Acc", fontname="helv", fontsize=10)
    p2.insert_text((65, 111), "ResNet", fontname="helv", fontsize=10)
    p2.insert_text((170, 111), "94%", fontname="helv", fontsize=10)

    # Vector diagram cluster + Figure 1 caption below
    p2.draw_rect(pymupdf.Rect(50, 145, 210, 225), color=(0, 0, 0.7), width=1.5)
    p2.draw_line((60, 210), (195, 160), color=(0.8, 0.2, 0), width=2)
    p2.insert_text((50, 242), "Figure 1: Training vs Validation Loss", fontname="helv", fontsize=10)

    p2.insert_text((40, 268), "A) Converged", fontname="helv", fontsize=10)
    p2.insert_text((40, 284), "B) Diverged", fontname="helv", fontsize=10)
    p2.insert_text((40, 300), "C) Oscillating", fontname="helv", fontsize=10)
    p2.insert_text((40, 316), "D) Flat", fontname="helv", fontsize=10)

    # Page 3: Q4 cites missing Figure 9 with zero figures on page -> drops confidence < 0.7
    p3 = doc.new_page()
    p3.insert_text((40, 60), "4. Based on Figure 9, compute eigenvalues of Hessian.", fontname="helv", fontsize=11)
    p3.insert_text((40, 82), "A) Positive", fontname="helv", fontsize=10)
    p3.insert_text((40, 98), "B) Zero", fontname="helv", fontsize=10)
    p3.insert_text((40, 114), "C) Negative", fontname="helv", fontsize=10)
    p3.insert_text((40, 130), "D) Complex", fontname="helv", fontsize=10)

    doc.save(str(pdf_path))
    doc.close()

    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="stem_pdf_job", user_id=7)
    qs = imp.parse(pdf_path)
    assert len(qs) == 4
    q1, q2, q3, q4 = qs

    # Q1: fenced python code with indentation preserved -> content_format='md'
    assert "```python" in q1["text"]
    assert "    return x * 2" in q1["text"] or "  return x * 2" in q1["text"]
    assert q1["content_format"] == "md"

    # Q2: plain math text stays 'plain'
    assert q2["content_format"] == "plain"
    assert "5 * 5" in q2["text"] and "snake_case" in q2["text"]

    # Q3: GFM table extracted, superscript detected, Figure 1 linked cleanly
    assert "| Model | Acc |" in q3["text"]
    assert "| ResNet | 94% |" in q3["text"]
    assert "^2" in q3["text"]
    assert q3["content_format"] == "md"
    assert any("Figure 1" in (fg.get("caption") or "") for fg in q3["figures"])

    # Q4: missing Figure 9 warning & low confidence
    assert q4["low_confidence"] is True
    assert q4["confidence"] <= 0.65
    assert any("Figure 9" in w for w in q4["parse_warnings"])

