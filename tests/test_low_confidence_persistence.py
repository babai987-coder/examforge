"""Segment 1 tests: Question.low_confidence and parse_warnings migration, API serialization, and backup roundtrip."""

from __future__ import annotations

import io

from flask_migrate import upgrade as flask_db_upgrade
from sqlalchemy import text

from app import create_app
from models import Attempt, ErrorEntry, Exam, Question, Response, db


def test_migration_46f48c5f8dca_to_head_adds_and_backfills_low_confidence(tmp_path, monkeypatch):
    """Upgrading from 46f48c5f8dca to head preserves rows, backfills low_confidence where confidence < 0.7, and is idempotent."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_file = tmp_path / "low_conf_mig.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "low-conf-mig",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="46f48c5f8dca")

        db.session.execute(
            text(
                "INSERT INTO users (id, username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES (1, 'mig_u', 'h', 0, 'UTC', 0, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (id, user_id, title, type, duration_min, marks_correct, marks_negative, submit_unlock_minutes, shuffle_questions, shuffle_options, source, is_demo, created_at) "
                "VALUES (1, 1, 'Mig Exam', '1h', 60, 4.0, 1.0, 10, 0, 0, 'pdf', 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO questions (id, exam_id, number, question_type, text, options_json, correct_option, subject, topic, confidence, starred, is_snapshot, explanation) "
                "VALUES "
                "(1, 1, 1, 'single_correct', 'Good Q', '{\"A\":\"1\",\"B\":\"2\"}', 'A', 'General', 'General', 1.0, 0, 0, ''),"
                "(2, 1, 2, 'single_correct', 'Bad Q', '{\"A\":\"1\"}', NULL, 'General', 'General', 0.55, 0, 0, '')"
            )
        )
        db.session.commit()

        flask_db_upgrade(revision="head")
        flask_db_upgrade(revision="head")

        q1 = db.session.get(Question, 1)
        q2 = db.session.get(Question, 2)
        assert q1.low_confidence is False
        assert q1.parse_warnings == []
        assert q2.low_confidence is True
        assert q2.parse_warnings == []


def test_low_confidence_and_warnings_publish_update_attempt_and_backup_roundtrip(client, app):
    """low_confidence & parse_warnings persist across publish, PATCH update, attempt GET, and v2 backup roundtrip."""
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Low Conf Triage Exam",
            "type": "1h",
            "duration_min": 60,
            "submit_unlock_minutes": 0,
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Flagged Q kept as-is",
                    "options": {"A": "One", "B": "Two"},
                    "confidence": 0.55,
                    "low_confidence": True,
                    "parse_warnings": ["Option sequence gap", "Duplicate question number Q1"],
                },
                {
                    "number": 2,
                    "question_type": "single_correct",
                    "text": "Fixed Q",
                    "options": {"A": "X", "B": "Y", "C": "Z", "D": "W"},
                    "confidence": 1.0,
                    "low_confidence": False,
                    "parse_warnings": [],
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    q1, q2 = ex["questions"]
    assert q1["low_confidence"] is True
    assert q1["parse_warnings"] == ["Option sequence gap", "Duplicate question number Q1"]
    assert q2["low_confidence"] is False

    # Attempt payload includes low_confidence and parse_warnings
    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    att_data = client.get(f"/api/attempts/{att_id}").get_json()
    att_qs = {q["number"]: q for q in att_data["questions"]}
    assert att_qs[1]["low_confidence"] is True
    assert att_qs[1]["parse_warnings"] == ["Option sequence gap", "Duplicate question number Q1"]
    assert att_qs[2]["low_confidence"] is False

    # PATCH question clears low_confidence and warnings
    upd = client.patch(f"/api/questions/{q1['id']}", json={"low_confidence": False, "parse_warnings": []})
    assert upd.status_code == 200
    assert upd.get_json()["question"]["low_confidence"] is False
    assert upd.get_json()["question"]["parse_warnings"] == []

    # Set back to True for backup roundtrip verification
    client.patch(f"/api/questions/{q1['id']}", json={"low_confidence": True, "parse_warnings": ["Kept as-is"]})
    zbytes = client.get("/api/backup/export").data

    with app.app_context():
        uid = client.get("/api/auth/me").get_json()["user"]["id"]
        Response.query.filter_by(user_id=uid).delete()
        ErrorEntry.query.filter_by(user_id=uid).delete()
        Attempt.query.filter_by(user_id=uid).delete()
        for item in Exam.query.filter_by(user_id=uid).all():
            Question.query.filter_by(exam_id=item.id).delete()
            db.session.delete(item)
        db.session.commit()

    imp = client.post("/api/backup/import", data={"file": (io.BytesIO(zbytes), "b.zip")}, content_type="multipart/form-data")
    assert imp.status_code == 200
    exams = client.get("/api/exams?type=1h").get_json()["exams"]
    restored_ex = client.get(f"/api/exams/{exams[0]['id']}").get_json()["exam"]
    restored_qs = {q["number"]: q for q in restored_ex["questions"]}
    assert restored_qs[1]["low_confidence"] is True
    assert restored_qs[1]["parse_warnings"] == ["Kept as-is"]
    assert restored_qs[2]["low_confidence"] is False


def test_publish_low_confidence_allows_incomplete_options_while_strict_rejects(client):
    """High-confidence publish still rejects <2 options, whereas kept-as-is low_confidence=True publishes cleanly."""
    strict_bad = client.post(
        "/api/exams/publish",
        json={
            "title": "Strict Rejected",
            "type": "1h",
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Missing options",
                    "options": {"A": "Only A"},
                    "low_confidence": False,
                }
            ],
        },
    )
    assert strict_bad.status_code == 400

    kept_ok = client.post(
        "/api/exams/publish",
        json={
            "title": "Kept As Is Exam",
            "type": "1h",
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Q8 missing options kept as-is",
                    "options": {"A": "Bestow"},
                    "correct_option": "A",
                    "confidence": 0.55,
                    "low_confidence": True,
                    "parse_warnings": ["Options B, C, D obscured in source"],
                }
            ],
        },
    )
    assert kept_ok.status_code == 201
    ex = kept_ok.get_json()["exam"]
    assert ex["questions"][0]["low_confidence"] is True
    assert ex["questions"][0]["options"] == {"A": "Bestow"}


