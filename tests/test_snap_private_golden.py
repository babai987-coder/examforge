"""Private SNAP golden regression (skips cleanly in public/CI when private fixture is absent)."""

from __future__ import annotations

import collections
import json
from pathlib import Path

import pytest

from services.grading import CHOICE_QUESTION_TYPES
from services.importers.pdf_importer import PdfImporter

PRIVATE_SNAP_PDF = Path(__file__).parent / "private_fixtures" / "snap_mock.private.pdf"


@pytest.mark.skipif(not PRIVATE_SNAP_PDF.exists(), reason="skipped (private fixture)")
def test_private_snap_golden_regression_and_export(tmp_path):
    imp = PdfImporter(upload_dir=tmp_path / "snap_u", job_id="snap-golden", user_id=1)
    qs = imp.parse(PRIVATE_SNAP_PDF)
    meta = imp.last_metadata

    assert len(qs) == 60
    assert meta["coverage"]["overall_pct"] == pytest.approx(100.0)
    assert meta["coverage"]["below_threshold"] is False
    assert meta["unassigned_blocks"] == []

    # Sections: General English 15, Reasoning 25, QA 20
    sec_counts = collections.Counter(q.get("subject") for q in qs)
    assert sec_counts["SNAP General English"] == 15
    assert sec_counts["Analytical & Logical Reasoning"] == 25
    assert sec_counts["QA, DI & Data Sufficiency"] == 20

    # No typed-answer (TITA/fill_blank) questions by accident
    assert all(q["question_type"] in CHOICE_QUESTION_TYPES for q in qs)

    by_pos = {q["position"]: q for q in qs}
    by_printed_first: dict[int, dict] = {}
    for q in qs:
        by_printed_first.setdefault(int(q["source_number"]), q)

    # Q4 and Q5: single_correct with 4 options
    for pnum in (4, 5):
        assert by_pos[pnum]["question_type"] == "single_correct"
        assert len(by_pos[pnum]["options"]) == 4

    # Printed Q20 keeps numbered list 1..4
    q20 = by_printed_first[20]
    for marker in ("1.", "2.", "3.", "4."):
        assert marker in q20["text"]

    # Printed Q30, Q33, Q36 keep statements and Roman numerals I. / II.
    for pr_num in (30, 33, 36):
        q_item = by_printed_first[pr_num]
        assert "I." in q_item["text"] and "II." in q_item["text"]

    # Printed Q21..Q23 share stem context and are NOT flagged as duplicates
    for pr_num in (21, 22, 23):
        q_item = by_printed_first[pr_num]
        assert not q_item["low_confidence"]
        assert "Duplicate question" not in " ".join(q_item.get("parse_warnings") or [])

    assert meta["validation"]["duplicate_numbers"] == [10]

    # Exact low-confidence items: printed Q8, both printed Q10s, printed Q29, Q30, Q46
    flagged = [(q["position"], q["source_number"]) for q in qs if q["low_confidence"]]
    assert flagged == [(8, 8), (10, 10), (11, 10), (30, 29), (31, 30), (47, 46)]

    # "[FORMAT ISSUE" never leaks into any stem or option
    for q in qs:
        assert "[FORMAT ISSUE" not in (q.get("text") or "").upper()
        for opt_val in (q.get("options") or {}).values():
            assert "[FORMAT ISSUE" not in str(opt_val).upper()

    # Part 1.7 positional key alignment checks
    strategy = meta["key_alignment"]["strategy"]
    assert strategy == "POSITIONAL"
    assert by_pos[11]["source_number"] == 10 and by_pos[11]["correct_option"] == "A"
    assert by_pos[12]["source_number"] == 11 and by_pos[12]["correct_option"] == "B"
    assert by_pos[16]["source_number"] == 15 and by_pos[16]["correct_option"] == "C"
    assert by_pos[45]["source_number"] == 44 and by_pos[45]["correct_option"] == "C"
    assert by_pos[59]["source_number"] == 58 and by_pos[59]["correct_option"] == "D"
    assert by_pos[54]["source_number"] == 53 and by_pos[54]["correct_option"] is None

    # Write golden export to gitignored deploy_report/snap_parse.json
    out_dir = Path(__file__).resolve().parent.parent / "deploy_report"
    out_dir.mkdir(parents=True, exist_ok=True)
    export_rows = [
        {
            "position": q["position"],
            "printed_number": q["source_number"],
            "section": q.get("subject"),
            "type": q["question_type"],
            "option_count": len(q.get("options") or {}),
            "confidence": q["confidence"],
            "flags": list(q.get("parse_warnings") or []),
            "applied_key": q.get("correct_option"),
            "strategy": strategy,
        }
        for q in qs
    ]
    (out_dir / "snap_parse.json").write_text(json.dumps(export_rows, indent=2), encoding="utf-8")

