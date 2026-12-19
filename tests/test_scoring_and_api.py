"""Tests for exam publishing, scoring, negative marking, error notebook, and retry flow."""

from __future__ import annotations

from models import Attempt, ErrorEntry, db



def _publish_sample_exam(client, marks_correct=4.0, marks_negative=1.0, with_key=True, submit_unlock_minutes=0):
    payload = {
        "title": "Pytest Physics Mock",
        "type": "1h",
        "duration_min": 60,
        "marks_correct": marks_correct,
        "marks_negative": marks_negative,
        "submit_unlock_minutes": submit_unlock_minutes,
        "questions": [
            {
                "number": 1,
                "text": "Unit of power?",
                "options": {"A": "Joule", "B": "Watt", "C": "Newton", "D": "Volt"},
                "correct_option": "B" if with_key else None,
                "subject": "Physics",
                "topic": "Work & Energy",
            },
            {
                "number": 2,
                "text": "Unit of charge?",
                "options": {"A": "Coulomb", "B": "Ampere", "C": "Ohm", "D": "Tesla"},
                "correct_option": "A" if with_key else None,
                "subject": "Physics",
                "topic": "Electrostatics",
            },
            {
                "number": 3,
                "text": "Speed of light in vacuum?",
                "options": {"A": "3e6 m/s", "B": "3e7 m/s", "C": "3e8 m/s", "D": "3e9 m/s"},
                "correct_option": "C" if with_key else None,
                "subject": "Physics",
                "topic": "Optics",
            },
        ],
    }
    res = client.post("/api/exams/publish", json=payload)
    assert res.status_code == 201
    return res.get_json()["exam"]


def test_scoring_negative_marking_and_auto_error_push(client, app):
    exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=1.0, with_key=True)
    qs = exam["questions"]

    start_res = client.post(f"/api/exams/{exam['id']}/attempts", json={})
    assert start_res.status_code == 201
    attempt_id = start_res.get_json()["attempt_id"]

    # Q1 correct (+4), Q2 wrong (-1), Q3 skipped (0) -> total = 3.0
    submit_res = client.post(
        f"/api/attempts/{attempt_id}/submit",
        json={
            "remaining_sec": 3000,
            "time_spent_sec": 600,
            "responses": [
                {"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered", "time_spent_sec": 30},
                {"question_id": qs[1]["id"], "chosen_option": "C", "status": "answered", "time_spent_sec": 45},
                {"question_id": qs[2]["id"], "chosen_option": None, "status": "not_answered", "time_spent_sec": 15},
            ],
        },
    )
    assert submit_res.status_code == 200
    data = submit_res.get_json()
    assert data["attempt"]["score"] == 3.0
    assert data["attempt"]["correct_count"] == 1
    assert data["attempt"]["wrong_count"] == 1
    assert data["attempt"]["skipped_count"] == 1
    assert data["is_personal_best"] is True

    # Only wrong attempt Q2 should be pushed to ErrorEntry; skipped Q3 must NOT appear
    err_res = client.get("/api/errors?type=1h")
    errors = err_res.get_json()["errors"]
    assert len(errors) == 1
    assert errors[0]["question_id"] == qs[1]["id"]
    assert errors[0]["chosen_option"] == "C"

    # Bootstrap / counts also exclude any historical skipped ErrorEntry rows and purge cleans them up
    with app.app_context():
        att_obj = db.session.get(Attempt, attempt_id)
        skipped_entry = ErrorEntry(
            user_id=att_obj.user_id,
            question_id=qs[2]["id"],
            attempt_id=attempt_id,
            last_attempt_id=attempt_id,
            exam_type="1h",
            status="Unresolved",
        )
        db.session.add(skipped_entry)
        db.session.commit()

    assert len(client.get("/api/errors?type=1h").get_json()["errors"]) == 1
    assert client.get("/api/bootstrap").get_json()["counts"]["unresolved_errors"] == 1

    runner = app.test_cli_runner()
    res = runner.invoke(args=["purge-unsolved-errors"])
    assert res.exit_code == 0
    assert "Removed 1 unsolved" in res.output
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=qs[2]["id"]).first() is None
        assert ErrorEntry.query.filter_by(question_id=qs[1]["id"]).first() is not None


def test_rescore_when_answer_key_applied_later(client):
    exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=0.0, with_key=False)
    qs = exam["questions"]

    attempt_id = client.post(f"/api/exams/{exam['id']}/attempts", json={}).get_json()["attempt_id"]
    sub = client.post(
        f"/api/attempts/{attempt_id}/submit",
        json={
            "responses": [
                {"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered"},
                {"question_id": qs[1]["id"], "chosen_option": "A", "status": "answered"},
                {"question_id": qs[2]["id"], "chosen_option": "D", "status": "answered"},
            ]
        },
    ).get_json()
    assert sub["has_answer_key"] is False
    assert sub["attempt"]["score"] == 0.0

    # Now apply manual answer key
    ak_res = client.post(
        f"/api/exams/{exam['id']}/answer-key",
        json={"answers": {"1": "B", "2": "A", "3": "C"}},
    )
    assert ak_res.status_code == 200
    assert ak_res.get_json()["updated_questions"] == 3

    updated_att = client.get(f"/api/attempts/{attempt_id}").get_json()["attempt"]
    assert updated_att["score"] == 8.0
    assert updated_att["correct_count"] == 2
    assert updated_att["wrong_count"] == 1


def test_error_retry_advances_mastery(client, app):
    exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=0.0, with_key=True)
    qs = exam["questions"]

    att1 = client.post(f"/api/exams/{exam['id']}/attempts", json={}).get_json()["attempt_id"]
    client.post(
        f"/api/attempts/{att1}/submit",
        json={
            "responses": [
                {"question_id": qs[0]["id"], "chosen_option": "A", "status": "answered"},
                {"question_id": qs[1]["id"], "chosen_option": "A", "status": "answered"},
                {"question_id": qs[2]["id"], "chosen_option": "C", "status": "answered"},
            ]
        },
    )

    errors = client.get("/api/errors").get_json()["errors"]
    assert len(errors) == 1
    assert errors[0]["status"] == "Unresolved"

    # Launch retry quiz and answer correctly
    retry = client.post("/api/errors/retry", json={"error_ids": [errors[0]["id"]]}).get_json()
    retry_att_id = retry["attempt_id"]
    client.post(
        f"/api/attempts/{retry_att_id}/submit",
        json={"responses": [{"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered"}]},
    )

    errors_after = client.get("/api/errors").get_json()["errors"]
    assert errors_after[0]["status"] == "Revised"
    assert errors_after[0]["times_retried"] == 1


def test_import_endpoint_rejects_unsupported_source(client):
    """Submitting an unknown import source returns 400 with a descriptive error."""
    res = client.post("/api/import", json={"source": "unsupported_xyz", "content": "## Q1"})
    assert res.status_code == 400
    assert "not supported" in res.get_json()["error"]


def test_index_page_renders_without_jinja_errors(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "ExamForge" in html
    assert "{{ item.number }}" in html


