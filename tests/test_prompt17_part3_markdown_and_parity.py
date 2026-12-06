"""Tests for Prompt 15 Part 1 shared core parity and Prompt 17 Part 3 STEM importers/exporters."""

from __future__ import annotations

import io
import json
import zipfile

import pymupdf

from services.importers.core import check_markdown_diagnostics
from services.importers.markdown_importer import (
    parse_ipynb_notebook,
    parse_json_exam,
    parse_markdown,
    parse_markdown_zip,
)
from services.importers.pdf_importer import PdfImporter


def test_p15_parity_between_markdown_and_pdf_shared_core(tmp_path):
    """Identical Format V1.1 paper parsed as Markdown and PDF goes through the same shared core with parity."""
    paper = "\n".join(
        [
            "FORMAT: V1.1",
            "EXAM TITLE: Parity Check Exam",
            "EXAM TYPE: 1h",
            "MARKS PER CORRECT: 4",
            "NEGATIVE MARKING: 1",
            "",
            "SECTION: Deep Learning",
            "Q1. [Type: mcq] [Difficulty: Easy] [Topic: Optimization] Which optimizer uses bias-corrected moments?",
            "A) SGD",
            "B) Adam",
            "C) Perceptron",
            "D) K-Means",
            "",
            "Q2. [Type: tita] [Marks: 3] Compute number of weights in 4x3 dense layer without bias.",
            "",
            "=== ANSWER KEY ===",
            "1. B",
            "2. 12",
            "",
            "=== SOLUTIONS ===",
            "S1. Answer: B. Adam maintains biased first and second moments.",
            "S2. Answer: 12. 4 times 3 equals 12 weights.",
        ]
    )

    md_res = parse_markdown(paper)
    assert md_res["validation_banner"] == "Format V1.1 verified"
    assert len(md_res["questions"]) == 2

    pdf_path = tmp_path / "parity.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    y = 40
    for ln in paper.splitlines():
        page.insert_text((40, y), ln, fontsize=10)
        y += 14
    doc.save(str(pdf_path))
    doc.close()

    imp = PdfImporter(upload_dir=tmp_path / "uploads", job_id="parity_job", user_id=1)
    pdf_qs = imp.parse(pdf_path)
    assert imp.last_metadata["validation_banner"] == "Format V1.1 verified"
    assert len(pdf_qs) == len(md_res["questions"]) == 2
    for mq, pq in zip(md_res["questions"], pdf_qs):
        assert mq["question_type"] == pq["question_type"]
        assert mq["correct_option"] == pq["correct_option"]
        assert mq["subject"] == pq["subject"]
        assert mq["topic"] == pq["topic"]
        assert mq["options"] == pq["options"]


def test_part3_stem_markdown_features_and_code_safety():
    """Fenced code containing # comments / A) / Q2. never splits questions; groups, rubrics & topic_path parse."""
    md = "\n".join(
        [
            "FORMAT: V1.2",
            "# Deep Learning Midterm",
            "EXAM TYPE: 2h",
            "",
            "## Neural Networks",
            "### CNN",
            "#### Pooling",
            "",
            ":::group title=\"ResNet Feature Map\"",
            "Input tensor has shape $(N, 64, 32, 32)$.",
            ":::",
            "",
            'Q1. Trace output shape of: {type=tita answer_kind=tuple tags="cnn,pooling" year=2025 source="ExamForge Bank"}',
            "```python",
            "# Q2. Not a real question header inside code!",
            "A = 'Not an option'",
            "# A) Still inside Python comment",
            "out = nn.MaxPool2d(2)(x)",
            "```",
            "",
            "Q2. Compare max pooling vs average pooling. {type=short_answer marks=4 word_min=15 word_max=150}",
            "Model answer: Max pooling preserves sharpest activations while average pooling smooths features.",
            "Rubric:",
            "- Contrast peak vs smooth aggregation (2m) [keywords: max, average]",
            "- Discuss translation invariance (2m) [keywords: invariance]",
            "",
            "=== ANSWER KEY ===",
            "1. (N, 64, 16, 16)",
            "",
            "=== SOLUTIONS ===",
            "S1. Answer: (N, 64, 16, 16). Spatial dims halve along H and W.",
        ]
    )
    res = parse_markdown(md)
    assert res["validation_banner"] == "Format V1.2 verified"
    assert len(res["questions"]) == 2
    assert len(res["groups"]) == 1

    q1, q2 = res["questions"]
    assert q1["topic_path"] == "Neural Networks / CNN / Pooling"
    assert q1["tags"] == ["cnn", "pooling"]
    assert q1["year"] == 2025
    assert q1["answer_kind"] == "tuple"
    assert "# Q2. Not a real question header inside code!" in q1["text"]
    assert q1["group_id"] == res["groups"][0]["group_id"]

    assert q2["question_type"] == "short_answer"
    assert q2["word_min"] == 15
    assert q2["word_max"] == 150
    assert len(q2["rubric"]) == 2
    assert q2["rubric"][0]["marks"] == 2.0
    assert q2["marks_correct"] == 4.0


def test_part3_zip_json_ipynb_upload_and_export_roundtrip(client, app, tmp_path):
    """Test ZIP+images, JSON, IPYNB import via /api/import and export.md / export.json roundtrip."""
    app.config["MARKDOWN_IMPORT"] = True

    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\x0bIDATx\x9cc`\x00\x00\x00"
        b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "questions.md",
            "\n".join(
                [
                    "FORMAT: V1.2",
                    "# Vision ZIP Exam",
                    "",
                    "## Computer Vision",
                    'Q1. Identify the activation shown in ![ReLU curve](images/relu.png "Plot 1").',
                    "A) Sigmoid",
                    "B) ReLU",
                    "C) Tanh",
                    "D) Softmax",
                    "",
                    "=== ANSWER KEY ===",
                    "1. B",
                ]
            ),
        )
        zf.writestr("images/relu.png", png_bytes)
    zip_buf.seek(0)

    with app.app_context():
        imp_res = parse_markdown_zip(
            zip_buf.getvalue(),
            upload_dir=app.config["UPLOAD_FOLDER"],
            user_id=1,
            job_id="ziptest1",
        )
    assert len(imp_res["assets"]) == 1
    akey = imp_res["assets"][0]["asset_key"]
    assert f"fig:{akey}" in imp_res["questions"][0]["text"]
    assert imp_res["questions"][0]["figures"][0]["alt"] == "ReLU curve"

    # Upload ZIP through /api/import endpoint
    zip_buf.seek(0)
    api_zip = client.post(
        "/api/import",
        data={"source": "markdown", "file": (zip_buf, "stem_bundle.zip")},
        content_type="multipart/form-data",
    )
    assert api_zip.status_code == 200
    zip_json = api_zip.get_json()
    assert "fig:" in zip_json["questions"][0]["text"]

    # Publish then roundtrip export.json and export.md
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Roundtrip Export Test",
            "type": "1h",
            "source": "markdown",
            "groups": zip_json.get("groups") or [],
            "questions": zip_json["questions"],
        },
    )
    assert pub.status_code == 201
    ex_id = pub.get_json()["exam"]["id"]

    exp_json = client.get(f"/api/exams/{ex_id}/export.json")
    assert exp_json.status_code == 200
    parsed_back_json = parse_json_exam(exp_json.data.decode("utf-8"))
    assert parsed_back_json["questions"][0]["correct_option"] == "B"

    exp_md = client.get(f"/api/exams/{ex_id}/export.md")
    assert exp_md.status_code == 200
    parsed_back_md = parse_markdown(exp_md.data.decode("utf-8"))
    assert parsed_back_md["questions"][0]["correct_option"] == "B"

    # .ipynb import without executing code
    nb_payload = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "cells": [
            {"cell_type": "markdown", "source": ["# ML Lab\n\nQ1. Compute output shape of layer below.\n"]},
            {"cell_type": "code", "source": ["import torch\ny = torch.zeros(4, 8)"], "outputs": [{"text": ["(4, 8)"]}]},
            {"cell_type": "markdown", "source": ["=== ANSWER KEY ===\n1. (4, 8)"]},
        ],
    }
    nb_res = parse_ipynb_notebook(json.dumps(nb_payload))
    assert nb_res["questions"][0]["question_type"] == "tita"
    assert "torch.zeros(4, 8)" in nb_res["questions"][0]["text"]

    # Live syntax diagnostics check
    bad_md = "# Check\nQ1. Broken ![](fig:f1)\n```chart\n{bad json\n```\n"
    diag = check_markdown_diagnostics(bad_md)
    assert any("alt text" in d["message"] for d in diag["diagnostics"])
    assert any("malformed chart" in d["message"] for d in diag["diagnostics"])

    api_chk = client.post("/api/import/markdown/check", json={"markdown": bad_md})
    assert api_chk.status_code == 200
    assert api_chk.get_json()["diagnostics"]
