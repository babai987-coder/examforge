"""Comprehensive tests for Part 2 gaps: shuffle, re-score paths, security, marks matrix, migrations, markdown gate, retry/errors, Hypothesis + timing safety."""

from __future__ import annotations

import io
import json
import time
from fractions import Fraction

from flask_migrate import upgrade as flask_db_upgrade
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import text

from app import create_app
from models import Attempt, ErrorEntry, Exam, Question, Response, db
from services.grading import (
    grade_number,
    grade_text,
    grade_typed_answer,
    parse_answer_key_expression,
    parse_numeric_value,
    resolve_question_marks,
)
from tests.conftest import CSRFClient


def test_part2_1_shuffle_stores_original_letters_and_scores_all_choice_types(client, app):
    """With shuffle_options=True, option_order permutes while saved chosen_option and Solutions use original letters."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Shuffled Choice Matrix",
            "type": "1h",
            "duration_min": 60,
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "submit_unlock_minutes": 0,
            "shuffle_options": True,
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Single",
                    "options": {"A": "Alpha", "B": "Beta", "C": "Gamma", "D": "Delta"},
                    "correct_option": "B",
                },
                {
                    "number": 2,
                    "question_type": "multiple_correct",
                    "text": "Multi",
                    "options": {"A": "One", "B": "Two", "C": "Three", "D": "Four"},
                    "correct_option": "A,C",
                },
                {
                    "number": 3,
                    "question_type": "true_false",
                    "text": "TF",
                    "options": {"A": "True", "B": "False"},
                    "correct_option": "A",
                },
                {
                    "number": 4,
                    "question_type": "single_correct",
                    "text": "TenOpt",
                    "options": {c: f"Opt {c}" for c in "ABCDEFGHIJ"},
                    "correct_option": "I",
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex_id = pub.get_json()["exam"]["id"]
    att_res = client.post(f"/api/exams/{ex_id}/attempts", json={})
    assert att_res.status_code in (200, 201)
    att_id = att_res.get_json()["attempt_id"]

    in_prog = client.get(f"/api/attempts/{att_id}").get_json()
    q_by_num = {q["number"]: q for q in in_prog["questions"]}
    assert set(q_by_num[1]["option_order"]) == {"A", "B", "C", "D"}
    assert set(q_by_num[4]["option_order"]) == set("ABCDEFGHIJ")

    # Submit original letters even under shuffle_options=True
    sub = client.post(
        f"/api/attempts/{att_id}/submit",
        json={
            "time_spent_sec": 30,
            "responses": [
                {"question_id": q_by_num[1]["id"], "chosen_option": "B", "status": "answered", "rev": 1},
                {"question_id": q_by_num[2]["id"], "chosen_option": "A,C", "status": "answered", "rev": 1},
                {"question_id": q_by_num[3]["id"], "chosen_option": "A", "status": "answered", "rev": 1},
                {"question_id": q_by_num[4]["id"], "chosen_option": "I", "status": "answered", "rev": 1},
            ],
        },
    )
    assert sub.status_code == 200
    assert sub.get_json()["attempt"]["score"] == 16.0

    # Solutions restore canonical order and show exact original letters
    sol = client.get(f"/api/attempts/{att_id}").get_json()
    for q in sol["questions"]:
        assert q["option_order"] == sorted(q["options"].keys())
    sol_by_num = {q["number"]: q for q in sol["questions"]}
    assert sol_by_num[1]["response"]["chosen_option"] == "B"
    assert sol_by_num[2]["response"]["chosen_option"] == "A,C"
    assert sol_by_num[4]["response"]["chosen_option"] == "I"


def test_part2_2_all_rescore_paths_preserve_times_retried_reconcile_errors_and_skip_retries(client, app):
    """accept-alternative, override, answer-key edit, and marks edit never touch times_retried or re-score retries and reconcile ErrorEntry."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Rescore Paths Exam",
            "type": "1h",
            "duration_min": 60,
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "submit_unlock_minutes": 0,
            "questions": [
                {
                    "number": 1,
                    "question_type": "tita",
                    "answer_kind": "text",
                    "text": "Q1 capital",
                    "correct_option": "Delhi",
                },
                {
                    "number": 2,
                    "question_type": "single_correct",
                    "text": "Q2 choice",
                    "options": {"A": "X", "B": "Y", "C": "Z", "D": "W"},
                    "correct_option": "A",
                },
            ],
        },
    )
    ex = pub.get_json()["exam"]
    q1, q2 = ex["questions"]

    # Normal attempt 1: miss Q1 ("New Delhi") and miss Q2 ("B")
    att1_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    client.post(
        f"/api/attempts/{att1_id}/submit",
        json={
            "time_spent_sec": 20,
            "responses": [
                {"question_id": q1["id"], "chosen_option": "New Delhi", "status": "answered", "rev": 1},
                {"question_id": q2["id"], "chosen_option": "B", "status": "answered", "rev": 1},
            ],
        },
    )

    with app.app_context():
        e1 = ErrorEntry.query.filter_by(question_id=q1["id"]).first()
        e2 = ErrorEntry.query.filter_by(question_id=q2["id"]).first()
        assert e1 is not None and e2 is not None
        e1_id, e2_id = e1.id, e2.id

    # Retry attempt answering both wrong to bump times_retried to 1
    retry_id = client.post("/api/errors/retry", json={"error_ids": [e1_id, e2_id]}).get_json()["attempt_id"]
    client.post(
        f"/api/attempts/{retry_id}/submit",
        json={
            "time_spent_sec": 10,
            "responses": [
                {"question_id": q1["id"], "chosen_option": "Wrong", "status": "answered", "rev": 1},
                {"question_id": q2["id"], "chosen_option": "D", "status": "answered", "rev": 1},
            ],
        },
    )

    with app.app_context():
        retry_att = db.session.get(Attempt, retry_id)
        orig_retry_score = retry_att.score
        assert ErrorEntry.query.filter_by(question_id=q1["id"]).first().times_retried == 1
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first().times_retried == 1

    # 1) accept-alternative on Q1 ("New Delhi") -> removes e1, leaves retry untouched & times_retried == 1
    res_alt = client.post(f"/api/questions/{q1['id']}/accept-alternative", json={"blank_index": 0, "answer": "New Delhi"})
    assert res_alt.status_code == 200
    assert res_alt.get_json()["updated_attempts"] == 1  # only non-retry att1!
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q1["id"]).first() is None
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first().times_retried == 1
        assert db.session.get(Attempt, retry_id).score == orig_retry_score

    # 2) manual override on Q2 response in att1 to True -> removes e2, and then clear/False re-adds ErrorEntry cleanly without touching times_retried
    att1_detail = client.get(f"/api/attempts/{att1_id}").get_json()
    resp_q2_id = next(q["response"]["id"] for q in att1_detail["questions"] if q["id"] == q2["id"])

    ov_true = client.post(f"/api/attempts/{att1_id}/responses/{resp_q2_id}/override", json={"override_correct": True})
    assert ov_true.status_code == 200
    assert ov_true.get_json()["attempt"]["score"] == 8.0
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first() is None

    ov_false = client.post(f"/api/attempts/{att1_id}/responses/{resp_q2_id}/override", json={"override_correct": None})
    assert ov_false.status_code == 200
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first() is not None
        assert db.session.get(Attempt, retry_id).score == orig_retry_score

    # Retry attempt override rejected cleanly
    retry_detail = client.get(f"/api/attempts/{retry_id}").get_json()
    retry_r_id = retry_detail["questions"][0]["response"]["id"]
    ov_retry = client.post(f"/api/attempts/{retry_id}/responses/{retry_r_id}/override", json={"override_correct": True})
    assert ov_retry.status_code == 400

    # 3) answer-key edit via /api/exams/<id>/answer-key changing Q2 key to B -> removes e2, retry untouched
    ak = client.post(f"/api/exams/{ex['id']}/answer-key", json={"answers": {"2": "B"}})
    assert ak.status_code == 200
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first() is None
        assert db.session.get(Attempt, retry_id).score == orig_retry_score

    # Answer-key edit via PATCH /api/questions/<id> making Q2 wrong again ("C") -> adds ErrorEntry back
    pq = client.patch(f"/api/questions/{q2['id']}", json={"correct_option": "C"})
    assert pq.status_code == 200
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first() is not None

    # 4) marks edit via PATCH /api/exams/<id> re-scores att1 ONLY, leaves retry_att score untouched
    pe = client.patch(f"/api/exams/{ex['id']}", json={"marks_correct": 10.0, "marks_negative": 2.0})
    assert pe.status_code == 200
    with app.app_context():
        att1_after = db.session.get(Attempt, att1_id)
        # Q1(tita): +10.0, Q2(choice wrong): -2.0 -> 8.0
        assert att1_after.score == 8.0
        assert db.session.get(Attempt, retry_id).score == orig_retry_score


def test_part2_3_security_cross_user_csrf_and_mismatched_response_attempt(client, app):
    """Cross-user override/accept-alternative return 404, missing CSRF returns 403, mismatched resp_id/attempt_id returns 404."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Owner Security Exam",
            "type": "1h",
            "duration_min": 60,
            "submit_unlock_minutes": 0,
            "questions": [{"number": 1, "question_type": "tita", "text": "Q1", "correct_option": "42"}],
        },
    )
    ex = pub.get_json()["exam"]
    q1_id = ex["questions"][0]["id"]
    att1_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    client.post(f"/api/attempts/{att1_id}/submit", json={"time_spent_sec": 5, "responses": [{"question_id": q1_id, "chosen_option": "41", "status": "answered", "rev": 1}]})
    resp1_id = client.get(f"/api/attempts/{att1_id}").get_json()["questions"][0]["response"]["id"]

    # Create a second submitted attempt by same user for resp_id mismatch test
    att2_id = client.post(f"/api/exams/{ex['id']}/attempts", json={"force_new": True}).get_json()["attempt_id"]
    client.post(f"/api/attempts/{att2_id}/submit", json={"time_spent_sec": 5, "responses": []})
    mismatch = client.post(f"/api/attempts/{att2_id}/responses/{resp1_id}/override", json={"override_correct": True})
    assert mismatch.status_code == 404

    # Missing CSRF rejected with 403
    no_csrf_1 = client.raw.post(f"/api/attempts/{att1_id}/responses/{resp1_id}/override", json={"override_correct": True})
    no_csrf_2 = client.raw.post(f"/api/questions/{q1_id}/accept-alternative", json={"blank_index": 0, "answer": "41"})
    assert no_csrf_1.status_code == 403
    assert no_csrf_2.status_code == 403

    # Attacker User B gets 404 on User A's attempt/question
    user_b = CSRFClient(app.test_client())
    reg = user_b.post("/api/auth/register", json={"username": "attacker_b", "password": "Password1234!", "invite_code": "TESTINVITE"})
    assert reg.status_code == 201
    b1 = user_b.post(f"/api/attempts/{att1_id}/responses/{resp1_id}/override", json={"override_correct": True})
    b2 = user_b.post(f"/api/questions/{q1_id}/accept-alternative", json={"blank_index": 0, "answer": "41"})
    assert b1.status_code == 404
    assert b2.status_code == 404


def test_part2_4_marks_max_score_consistency_and_precedence_matrix(client):
    """max_score everywhere (Exam.to_dict, Attempt, Analytics trend, Solutions section_totals) equals sum of resolved per-question marks."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Mixed Marks Exam",
            "type": "1h",
            "duration_min": 60,
            "marks_correct": 4.0,
            "marks_negative": 1.0,  # Exam negative = 1.0 -> typed still defaults to 0!
            "marks_by_type": {"fill_blank": {"correct": 6.0, "negative": 0.5}},
            "submit_unlock_minutes": 0,
            "questions": [
                # Q1 choice: inherits exam +4/-1
                {"number": 1, "question_type": "single_correct", "subject": "Math", "text": "Q1", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "A"},
                # Q2 tita: no override, no marks_by_type["tita"] -> +4 / 0 (default typed negative = 0!)
                {"number": 2, "question_type": "tita", "subject": "Math", "text": "Q2", "correct_option": "7"},
                # Q3 fill_blank: inherits marks_by_type["fill_blank"] -> +6 / -0.5
                {"number": 3, "question_type": "fill_blank", "subject": "Physics", "text": "Q3 _____", "correct_option": "volt"},
                # Q4 choice with per-question override -> +10 / -2
                {"number": 4, "question_type": "single_correct", "subject": "Physics", "text": "Q4", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "A", "marks_correct": 10.0, "marks_negative": 2.0},
            ],
        },
    )
    assert pub.status_code == 201
    ex_dict = pub.get_json()["exam"]
    # Expected max = 4 + 4 + 6 + 10 = 24
    assert ex_dict["max_score"] == 24.0
    qs = {q["number"]: q for q in ex_dict["questions"]}

    listed_ex = next(e for e in client.get("/api/exams?type=1h").get_json()["exams"] if e["id"] == ex_dict["id"])
    assert listed_ex["max_score"] == 24.0

    # Verify resolve_question_marks precedence directly on Question objects
    assert resolve_question_marks(type("Q", (), qs[1])(), type("E", (), ex_dict)()) == (4.0, 1.0)
    assert resolve_question_marks(type("Q", (), qs[2])(), type("E", (), ex_dict)()) == (4.0, 0.0)
    assert resolve_question_marks(type("Q", (), qs[3])(), type("E", (), ex_dict)()) == (6.0, 0.5)
    assert resolve_question_marks(type("Q", (), qs[4])(), type("E", (), ex_dict)()) == (10.0, 2.0)

    # Attempt: Q1 correct (+4), Q2 WRONG typed (0! not -1), Q3 correct (+6), Q4 wrong (-2) -> earned = 8.0 / 24.0 (33.3%)
    att_id = client.post(f"/api/exams/{ex_dict['id']}/attempts", json={}).get_json()["attempt_id"]
    sub = client.post(
        f"/api/attempts/{att_id}/submit",
        json={
            "time_spent_sec": 30,
            "responses": [
                {"question_id": qs[1]["id"], "chosen_option": "A", "status": "answered", "rev": 1},
                {"question_id": qs[2]["id"], "chosen_option": "999", "status": "answered", "rev": 1},
                {"question_id": qs[3]["id"], "chosen_option": "volt", "status": "answered", "rev": 1},
                {"question_id": qs[4]["id"], "chosen_option": "B", "status": "answered", "rev": 1},
            ],
        },
    ).get_json()["attempt"]
    assert sub["score"] == 8.0
    assert sub["max_score"] == 24.0

    detail = client.get(f"/api/attempts/{att_id}").get_json()
    sec = {s["subject"]: s for s in detail["section_totals"]}
    assert sec["Math"] == {"subject": "Math", "earned": 4.0, "max_score": 8.0, "questions": 2}
    assert sec["Physics"] == {"subject": "Physics", "earned": 4.0, "max_score": 16.0, "questions": 2}

    summary = client.get("/api/analytics/summary?type=1h").get_json()
    trend_item = next(t for t in summary["charts"]["score_trend"] if t["attempt_id"] == att_id)
    assert trend_item["max_score"] == 24.0
    assert trend_item["score"] == 8.0
    assert trend_item["score_pct"] == 33.3


def test_part2_7_migration_from_pre_prompt9_d44626a164c3_twice_idempotent(tmp_path, monkeypatch):
    """Upgrading a pre-Prompt-9 DB (d44626a164c3) with numerical + negative marks, attempts, and errors preserves exact scores/max_score and is idempotent."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_file = tmp_path / "pre_p9.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pre-p9-mig",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="d44626a164c3")

        db.session.execute(
            text(
                "INSERT INTO users (id, username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES (1, 'olduser', 'h', 0, 'UTC', 1, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (id, user_id, title, type, duration_min, marks_correct, marks_negative, shuffle_questions, shuffle_options, source, is_demo, created_at) "
                "VALUES (1, 1, 'Legacy Mock', '1h', 60, 4.0, 1.0, 0, 0, 'pdf', 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO questions (id, exam_id, number, question_type, text, options_json, correct_option, subject, topic, confidence, starred, is_snapshot, explanation) "
                "VALUES "
                "(1, 1, 1, 'single_correct', 'Old MCQ', '{\"A\":\"1\",\"B\":\"2\"}', 'A', 'Physics', 'General', 1.0, 0, 0, ''),"
                "(2, 1, 2, 'numerical', 'Old Numerical', '{}', '42', 'Math', 'General', 1.0, 0, 0, '')"
            )
        )
        # Old score: Q1 right (+4), Q2 wrong (-1 in old scheme) -> score = 3.0, max_score = 8.0
        db.session.execute(
            text(
                "INSERT INTO attempts (id, user_id, exam_id, status, score, max_score, time_spent_sec, remaining_sec, tab_switches, is_retry, started_at, submitted_at) "
                "VALUES (1, 1, 1, 'submitted', 3.0, 8.0, 60, 3540, 0, 0, '2026-01-01 00:00:00', '2026-01-01 00:01:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO responses (id, user_id, attempt_id, question_id, chosen_option, status, marked, time_spent_sec, is_correct, rev, updated_at) "
                "VALUES "
                "(1, 1, 1, 1, 'A', 'answered', 0, 10, 1, 1, '2026-01-01 00:01:00'),"
                "(2, 1, 1, 2, '99', 'answered', 0, 10, 0, 1, '2026-01-01 00:01:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO error_entries (id, user_id, question_id, attempt_id, last_attempt_id, miss_count, first_missed_at, exam_type, status, note, times_retried, created_at) "
                "VALUES (1, 1, 2, 1, 1, 1, '2026-01-01 00:01:00', '1h', 'Unresolved', '', 0, '2026-01-01 00:01:00')"
            )
        )
        db.session.commit()

        # Upgrade to head twice (must be idempotent!)
        flask_db_upgrade(revision="head")
        flask_db_upgrade(revision="head")

        old_q = db.session.get(Question, 2)
        old_att = db.session.get(Attempt, 1)
        old_err = db.session.get(ErrorEntry, 1)
        assert old_q.question_type == "tita"
        assert old_q.answer_kind == "number"
        assert old_att.score == 3.0
        assert old_att.max_score == 8.0
        assert old_err is not None and old_err.status == "Unresolved"


def test_part2_8_markdown_importer_default_off_and_opt_in(client, app):
    """By default MARKDOWN_IMPORT=0 returns 404 on markdown import & hides config flag; MARKDOWN_IMPORT=1 enables it."""
    cfg_off = client.get("/api/config").get_json()
    assert cfg_off["markdown_import_enabled"] is False
    r_off = client.post("/api/import", json={"source": "markdown", "markdown": "Q1. 2+2?\nA) 3\nB) 4"})
    assert r_off.status_code == 404

    app.config["MARKDOWN_IMPORT"] = True
    cfg_on = client.get("/api/config").get_json()
    assert cfg_on["markdown_import_enabled"] is True
    r_on = client.post("/api/import", json={"source": "markdown", "markdown": "Q1. 2+2?\nA) 3\nB) 4"})
    assert r_on.status_code == 200
    assert len(r_on.get_json()["questions"]) == 1


def test_part2_9_typed_answers_retry_error_notebook_solutions_and_zip(client, app):
    """Typed answers work end-to-end across Retry Mode, Error Notebook, Solutions, and 500-char ZIP export/import."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Typed All Places",
            "type": "1h",
            "duration_min": 60,
            "submit_unlock_minutes": 0,
            "questions": [
                {"number": 1, "question_type": "fill_blank", "blank_count": 2, "text": "_____ and _____", "correct_option": "alpha ;; beta"},
            ],
        },
    )
    ex = pub.get_json()["exam"]
    q1 = ex["questions"][0]
    att1_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    long_wrong = "Z" * 500
    sub1 = client.post(
        f"/api/attempts/{att1_id}/submit",
        json={"time_spent_sec": 10, "responses": [{"question_id": q1["id"], "chosen_option": long_wrong, "status": "answered", "rev": 1}]},
    )
    assert sub1.status_code == 200

    # Visible in Error Notebook
    errs = client.get("/api/errors").get_json()["errors"]
    assert any(e["question_id"] == q1["id"] for e in errs)
    err_id = next(e["id"] for e in errs if e["question_id"] == q1["id"])

    # Retry Mode accepts typed answer -> becomes Revised
    retry_id = client.post("/api/errors/retry", json={"error_ids": [err_id]}).get_json()["attempt_id"]
    sub_retry = client.post(
        f"/api/attempts/{retry_id}/submit",
        json={"time_spent_sec": 10, "responses": [{"question_id": q1["id"], "chosen_option": "alpha ;; beta", "status": "answered", "rev": 1}]},
    )
    assert sub_retry.status_code == 200
    errs2 = client.get("/api/errors").get_json()["errors"]
    updated_err = next(e for e in errs2 if e["id"] == err_id)
    assert updated_err["status"] == "Revised"
    assert updated_err["times_retried"] == 1

    # Solutions has typed response & accepted key
    sol = client.get(f"/api/attempts/{att1_id}").get_json()
    assert sol["questions"][0]["response"]["chosen_option"] == long_wrong

    # Backup ZIP roundtrip preserves 500-char response
    zbytes = client.get("/api/backup/export").data
    with app.app_context():
        uid = client.get("/api/auth/me").get_json()["user"]["id"]
        Response.query.filter_by(user_id=uid).delete()
        ErrorEntry.query.filter_by(user_id=uid).delete()
        Attempt.query.filter_by(user_id=uid).delete()
        for e in Exam.query.filter_by(user_id=uid).all():
            Question.query.filter_by(exam_id=e.id).delete()
            db.session.delete(e)
        db.session.commit()

    imp = client.post("/api/backup/import", data={"file": (io.BytesIO(zbytes), "b.zip")}, content_type="multipart/form-data")
    assert imp.status_code == 200
    assert json.loads(client.get("/api/backup/export?format=json").data)["attempts"][0]["responses"][0]["chosen_option"] == long_wrong


@settings(max_examples=120, deadline=None)
@given(raw=st.text(max_size=120), key=st.text(max_size=120))
def test_part2_10_hypothesis_grading_never_crashes_or_evals(raw: str, key: str):
    """Property test: arbitrary Unicode input & keys never raise exceptions in pure grading helpers."""
    parsed_val, has_dec = parse_numeric_value(raw)
    assert parsed_val is None or isinstance(parsed_val, (int, float, Fraction))
    assert isinstance(has_dec, bool)
    g_num = grade_number(raw, [key], abs_tol=0.01, rel_tol=0.01)
    assert g_num in (True, False, None)
    g_txt = grade_text(raw, [key])
    assert isinstance(g_txt, bool)
    res = grade_typed_answer(raw, [[key]], answer_kind="number", blank_count=1)
    assert res.is_correct in (True, False, None)


def test_part2_10_char_caps_and_adversarial_500char_timing(client):
    """500-char blank cap enforced (501 rejected) and adversarial 500-char strings run in < 50 ms each."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Cap & Timing Test",
            "type": "1h",
            "duration_min": 60,
            "submit_unlock_minutes": 0,
            "questions": [{"number": 1, "question_type": "tita", "text": "Q1", "correct_option": "42"}],
        },
    )
    ex = pub.get_json()["exam"]
    q1_id = ex["questions"][0]["id"]
    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]

    too_long = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q1_id, "chosen_option": "x" * 501, "status": "answered", "rev": 1}]},
    )
    assert too_long.status_code == 400

    ok_500 = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q1_id, "chosen_option": "x" * 500, "status": "answered", "rev": 1}]},
    )
    assert ok_500.status_code == 200

    adversarial_inputs = [
        "1," * 250,
        "±" * 500,
        " | " * 166,
        ";;" * 250,
        " " * 498 + "42",
        "1" + "0" * 499,
        "1e99999" + "0" * 493,
        "__import__('os').system('ls')" * 15,
        "\u200b\u00a0" * 250,
    ]
    for s in adversarial_inputs:
        t0 = time.perf_counter()
        parse_numeric_value(s)
        parse_answer_key_expression(s, question_type="fill_blank")
        grade_typed_answer(s, [[s]], answer_kind="text", blank_count=1)
        grade_typed_answer(s, [["42"]], answer_kind="number", blank_count=1)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert elapsed_ms < 50.0, f"Slow grading ({elapsed_ms:.2f} ms) for {s[:40]!r}"
