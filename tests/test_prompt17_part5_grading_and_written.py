"""Tests for Prompt 17 Part 5: STEM grading extensions, written answers, and self-review."""

from __future__ import annotations

import io
import pytest

from models import ErrorEntry
from services.grading import evaluate_question_response, grade_number, grade_typed_answer, parse_answer_key_expression
from services.grading_stem import compute_rubric_keyword_hints


class _QStub:
    def __init__(self, qtype="tita", correct_option=None, accepted_answers=None, answer_kind=None, abs_tol=0.0, rel_tol=0.0, blank_count=1):
        self.question_type = qtype
        self.correct_option = correct_option
        self.accepted_answers = accepted_answers or []
        self.answer_kind = answer_kind
        self.abs_tol = abs_tol
        self.rel_tol = rel_tol
        self.blank_count = blank_count


@pytest.mark.parametrize(
    ("expected", "actual", "kind", "tol", "ok"),
    [
        ("(32, 64, 56, 56)", "32x64x56x56", "tuple", 0.0, True),
        ("(32, 64, 56, 56)", "32 × 64 × 56 × 56", "tuple", 0.0, True),
        ("(32, 64, 56, 56)", "32 64 56 56", "tuple", 0.0, True),
        ("(32, 64, 56, 56)", "(64, 32, 56, 56)", "tuple", 0.0, False),
        ("SGD | Adam | RMSprop ;unordered", "RMSprop, Adam, SGD", None, 0.0, True),
        ("SGD | Adam | RMSprop ;unordered", "Adam | SGD", None, 0.0, False),
        ("[[1, 2], [3, 4]]", "1 2; 3 4", "matrix", 0.0, True),
        ("[[0.5, 0.25], [0.25, 0.5]]", "0.501, 0.249; 0.25, 0.5", "matrix", 0.01, True),
        ("[[1, 2], [3, 4]]", "[[1, 2, 0], [3, 4, 0]]", "matrix", 0.0, False),
        ("1.5e-4", "1.5 × 10^-4", "number", 0.0, True),
        ("1.5e-4", "1.5 * 10^{-4}", "number", 0.0, True),
        ("0.25", "25%", "number", 0.0, True),
        ("25%", "0.25", "number", 0.0, True),
        ("120", "120 ms", "number", 0.0, True),
        ("64", "64 GB", "number", 0.0, True),
        ("3.14 [SigFigs: 3]", "3.142", "number", 0.0, True),
        ("3.14 [SigFigs: 3]", "3.15", "number", 0.0, False),
    ],
)
def test_stem_grading_extensions_no_eval(expected, actual, kind, tol, ok):
    parsed = parse_answer_key_expression(expected, question_type="tita", hint_answer_kind=kind)
    q = _QStub(
        qtype="tita",
        correct_option=expected,
        accepted_answers=parsed["accepted_answers"],
        answer_kind=parsed["answer_kind"],
        abs_tol=tol or parsed["abs_tol"],
    )
    res = evaluate_question_response(q, actual)
    assert bool(res.is_correct) is ok


def test_sigfigs_edge_cases_and_malformed_inputs():
    assert grade_number("0.00456", "0.004562", sig_figs=3) is True
    assert grade_number("0.00456", "0.00457", sig_figs=3) is False
    # Code/eval injection attempts never execute or crash
    assert grade_typed_answer([["4"]], "__import__('os').system('echo pwned')", answer_kind="number").is_correct is False
    assert grade_typed_answer([["[[1, 2], [3, 4]]"]], "[eval('1'), 2]; [3, 4]", answer_kind="matrix").is_correct is False


def test_rubric_keyword_hints():
    rubric = [
        {"text": "State Bayes theorem", "marks": 2.0, "keywords": ["posterior", "likelihood", "prior"]},
        {"text": "Explain regularization equivalence", "marks": 3.0, "keywords": ["Gaussian", "L2"]},
    ]
    hints = compute_rubric_keyword_hints(
        "The posterior is proportional to the likelihood times the prior; using a Gaussian prior yields L2.",
        rubric,
    )
    assert hints[0]["hit_ratio"] == 1.0
    assert hints[0]["missing_keywords"] == []
    assert hints[1]["hit_ratio"] == 1.0


def test_written_answers_autosave_upload_provisional_and_self_review(client, app):
    """Written short/long answers autosave 10k chars + photo attachment, submit provisional, self-review updates errors."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Deep Learning Theory Exam",
            "type": "1h",
            "submit_unlock_minutes": 0,
            "source": "markdown",
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Activation function that is smooth and non-monotonic?",
                    "options": {"A": "ReLU", "B": "GELU", "C": "Step", "D": "Sign"},
                    "correct_option": "B",
                    "marks_correct": 2.0,
                    "marks_negative": 0.0,
                },
                {
                    "number": 2,
                    "question_type": "long_answer",
                    "text": "Derive self-attention scaling factor $1/\\sqrt{d_k}$.",
                    "content_format": "md",
                    "model_answer": "Assuming zero-mean unit-variance entries, $\\text{Var}(q\\cdot k) = d_k$. Divide by $\\sqrt{d_k}$.",
                    "rubric": [
                        {"text": "Computes dot-product variance = d_k", "marks": 3.0, "keywords": ["variance", "d_k"]},
                        {"text": "Explains softmax saturation for large magnitude", "marks": 2.0, "keywords": ["softmax", "saturation"]},
                    ],
                    "word_min": 30,
                    "word_max": 300,
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    q1_id, q2_id = ex["questions"][0]["id"], ex["questions"][1]["id"]
    assert ex["questions"][1]["marks_correct"] == 5.0

    # Upload handwritten PNG attachment (1x1 transparent PNG bytes)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\x0bIDATx\x9cc`\x00\x00\x00"
        b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    up = client.post(
        "/api/assets/upload",
        data={"kind": "handwritten", "file": (io.BytesIO(png_bytes), "work.png")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    att_asset = up.get_json()["asset"]
    # Verify asset file serves back cleanly
    served = client.get(f"/api/assets/{att_asset['asset_key']}/file")
    assert served.status_code == 200
    assert served.data.startswith(b"\x89PNG")

    start = client.post(f"/api/exams/{ex['id']}/attempts")
    assert start.status_code in (200, 201)
    aid = start.get_json()["attempt_id"]

    # During in-progress attempt, rubric & model_answer are NOT leaked
    live_data = client.get(f"/api/attempts/{aid}").get_json()
    q2_live = next(q for q in live_data["questions"] if q["id"] == q2_id)
    assert "model_answer" not in q2_live
    assert "rubric" not in q2_live

    long_answer = ("The variance of the dot product grows with d_k. " * 250).strip()  # ~12,000 chars
    auto = client.post(
        f"/api/attempts/{aid}/autosave",
        json={
            "time_spent_sec": 60,
            "responses": [
                {"question_id": q1_id, "chosen_option": "B", "status": "answered", "rev": 1},
                {
                    "question_id": q2_id,
                    "answer_text": long_answer,
                    "answer_attachments": [{"asset_key": att_asset["asset_key"], "storage": "server", "name": "work.png"}],
                    "status": "answered",
                    "rev": 1,
                },
            ],
        },
    )
    assert auto.status_code == 200

    sub = client.post(f"/api/attempts/{aid}/submit", json={"time_spent_sec": 75, "responses": []})
    assert sub.status_code == 200
    sub_att = sub.get_json()["attempt"]
    assert sub_att["score"] == 2.0  # Provisional score: only Q1 MCQ counts while Q2 is pending
    assert sub_att["max_score"] == 7.0
    assert sub_att["pending_review_count"] == 1

    det = client.get(f"/api/attempts/{aid}").get_json()
    q2_det = next(q for q in det["questions"] if q["id"] == q2_id)
    assert q2_det["response"]["review_status"] == "pending"
    assert len(q2_det["response"]["answer_text"]) > 10000
    assert q2_det["response"]["answer_attachments"][0]["asset_key"] == att_asset["asset_key"]
    assert q2_det["response"]["rubric_hints"][0]["matched_keywords"] == ["variance", "d_k"]
    assert q2_det["response"]["rubric_hints"][1]["missing_keywords"] == ["softmax", "saturation"]
    r2_id = q2_det["response"]["id"]

    # Self-review scoring 2/5 (<60%) -> puts Q2 into Error Notebook
    sr_low = client.post(
        f"/api/attempts/{aid}/responses/{r2_id}/self-review",
        json={"self_scores": [{"index": 0, "checked": False}, {"index": 1, "checked": True}], "review_status": "done"},
    )
    assert sr_low.status_code == 200
    low_data = sr_low.get_json()
    assert low_data["response"]["marks_awarded"] == 2.0
    assert low_data["attempt"]["score"] == 4.0
    assert low_data["attempt"]["pending_review_count"] == 0
    assert low_data["error_in_notebook"] is True

    # Re-review scoring 5/5 (>=60%) -> removes ErrorEntry created by this attempt
    sr_high = client.post(
        f"/api/attempts/{aid}/responses/{r2_id}/self-review",
        json={"self_scores": [{"index": 0, "checked": True}, {"index": 1, "checked": True}], "review_status": "done"},
    )
    assert sr_high.status_code == 200
    high_data = sr_high.get_json()
    assert high_data["response"]["marks_awarded"] == 5.0
    assert high_data["attempt"]["score"] == 7.0
    assert high_data["error_in_notebook"] is False
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2_id).count() == 0
