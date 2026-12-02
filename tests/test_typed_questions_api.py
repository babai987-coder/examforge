"""Integration & migration API tests for Section C: TITA, fill_blank, overrides, accepted alternatives, partial_blanks, and backup."""

from __future__ import annotations

import io

import pymupdf
from flask_migrate import upgrade as flask_db_upgrade
from sqlalchemy import text

from app import create_app
from models import Attempt, ErrorEntry, Exam, Question, db
from services.importers.markdown_importer import parse_markdown
from services.importers.pdf_importer import PdfImporter


def _make_pdf_lines(path, lines: list[str]) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 45
    for ln in lines:
        if y > 790:
            page = doc.new_page(width=595, height=842)
            y = 45
        page.insert_text((45, y), ln, fontsize=10)
        y += 15
    doc.save(str(path))
    doc.close()


def test_migration_converts_numerical_to_tita_and_preserves_old_scores(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_path = tmp_path / "sec_c_mig.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "sec-c-mig",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="4cd5090d8c5a")

        db.session.execute(
            text(
                "INSERT INTO users (username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES ('u1', 'h', 0, 'UTC', 0, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (user_id, title, type, duration_min, marks_correct, marks_negative, submit_unlock_minutes, shuffle_questions, shuffle_options, source, is_demo, created_at) "
                "VALUES (1, 'Old Exam', '1h', 60, 4.0, 1.0, 10, 0, 0, 'pdf', 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO questions (exam_id, number, question_type, text, is_snapshot, options_json, option_label_style, correct_option, subject, topic, confidence, starred) "
                "VALUES (1, 1, 'numerical', 'Old num?', 0, '{}', 'alpha', '42', 'Math', 'Alg', 1.0, 0)"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO attempts (user_id, exam_id, started_at, submitted_at, status, score, max_score, time_spent_sec, remaining_sec, tab_switches, is_retry) "
                "VALUES (1, 1, '2026-01-01 00:00:00', '2026-01-01 00:10:00', 'submitted', -1.0, 4.0, 600, 0, 0, 0)"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO responses (user_id, attempt_id, question_id, chosen_option, status, marked, time_spent_sec, is_correct, rev, updated_at) "
                "VALUES (1, 1, 1, '99', 'answered', 0, 10, 0, 1, '2026-01-01 00:05:00')"
            )
        )
        db.session.commit()

        flask_db_upgrade()

        q = db.session.get(Question, 1)
        assert q.question_type == "tita"
        assert q.answer_kind == "number"
        assert q.accepted_answers == [["42"]]
        # Pre-migration exam had marks_negative=1.0 -> preserved on migrated numerical row so score remains -1.0
        assert q.marks_negative == 1.0
        att = db.session.get(Attempt, 1)
        assert att.max_score == 4.0
        from routes.helpers import score_attempt_responses

        score, _ = score_attempt_responses(att)
        assert score == -1.0


def test_typed_importers_and_request_char_caps(client, tmp_path):
    md_res = parse_markdown(
        "\n".join(
            [
                "# Typed MD Exam",
                "1. Solve $x$ for $2x = 84$. [Type: tita]",
                "2. Process ____ in ____.",
                "3. Estimate value (find the ratio).",
                "",
                "## Answer Key",
                "1. 42",
                "2. photosynthesis ;; chloroplast | chloroplasts",
                "3. 3.5 ±0.1",
            ]
        )
    )
    qs = md_res["questions"]
    assert qs[0]["question_type"] == "tita"
    assert qs[0]["answer_kind"] == "number"
    assert qs[1]["question_type"] == "fill_blank"
    assert qs[1]["blank_count"] == 2
    assert qs[1]["accepted_answers"] == [["photosynthesis"], ["chloroplast", "chloroplasts"]]
    assert qs[2]["question_type"] == "tita"
    assert qs[2]["abs_tol"] == 0.1

    # Format V1 PDF with typed answer key expressions
    v1_pdf = tmp_path / "v1_typed.pdf"
    _make_pdf_lines(
        v1_pdf,
        [
            "EXAM TITLE: V1 Typed",
            "EXAM TYPE: 1 HOUR",
            "SUBMIT UNLOCK: 0",
            "TOTAL QUESTIONS: 2",
            "Q1. [Type: tita] Calculate fraction equivalent.",
            "Q2. [Type: fill_blank] Two ____ and ____.",
            "=== ANSWER KEY ===",
            "1. 0.75 | 3/4",
            "2. alpha ;; beta | b",
            "=== SOLUTIONS ===",
            "S1. Answer: 0.75 | 3/4. Equivalent rational.",
            "S2. Answer: alpha ;; beta | b. Both ordered.",
        ],
    )
    pdf_imp = PdfImporter(upload_dir=tmp_path / "u", user_id=1)
    qs_pdf = pdf_imp.parse(v1_pdf)
    assert pdf_imp.last_metadata["v1_errors"] == []
    assert qs_pdf[0]["accepted_answers"] == [["0.75", "3/4"]]
    assert qs_pdf[1]["blank_count"] == 2

    # Publish & verify 500-char blank cap vs 60-char choice cap
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Cap Test",
            "submit_unlock_minutes": 0,
            "questions": [
                {"number": 1, "question_type": "single_correct", "text": "MCQ", "options": {"A": "1", "B": "2"}, "correct_option": "A"},
                {"number": 2, "question_type": "tita", "answer_kind": "text", "text": "Long text", "correct_option": "hello"},
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    q_mcq, q_tita = ex["questions"]
    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]

    # Choice > 60 chars rejected
    r_bad_choice = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q_mcq["id"], "chosen_option": "A" * 61, "status": "answered", "rev": 1}]},
    )
    assert r_bad_choice.status_code == 400

    # Typed <= 500 chars accepted, > 500 rejected
    r_ok_typed = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q_tita["id"], "chosen_option": "x" * 500, "status": "answered", "rev": 1}]},
    )
    assert r_ok_typed.status_code == 200

    r_bad_typed = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q_tita["id"], "chosen_option": "x" * 501, "status": "answered", "rev": 2}]},
    )
    assert r_bad_typed.status_code == 400


def test_marking_precedence_partial_blanks_override_accept_alternative_and_backup(client, app):
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Precedence & Overrides",
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "marks_by_type": {"tita": {"correct": 3.0, "negative": 0.5}},
            "submit_unlock_minutes": 0,
            "questions": [
                # Q1 MCQ: 4 / -1
                {"number": 1, "question_type": "single_correct", "text": "MCQ", "options": {"A": "1", "B": "2"}, "correct_option": "A"},
                # Q2 TITA: inherits marks_by_type -> 3 / -0.5
                {"number": 2, "question_type": "tita", "answer_kind": "text", "text": "TITA", "correct_option": "mitochondria"},
                # Q3 Fill Blank: defaults +4 / -0 (negative 0 unless overridden)
                {
                    "number": 3,
                    "question_type": "fill_blank",
                    "text": "____ and ____.",
                    "blank_count": 2,
                    "correct_option": "photosynthesis ;; chloroplast | chloroplasts",
                },
                # Q4 TITA with question-level override: +5 / -0 (beats marks_by_type)
                {
                    "number": 4,
                    "question_type": "tita",
                    "answer_kind": "number",
                    "text": "Q4?",
                    "correct_option": "3.5 ±0.1",
                    "marks_correct": 5.0,
                    "marks_negative": 0.0,
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    # max_score = 4 + 3 + 4 + 5 = 16
    assert ex["max_score"] == 16.0
    q1, q2, q3, q4 = ex["questions"]

    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    sub = client.post(
        f"/api/attempts/{att_id}/submit",
        json={
            "responses": [
                {"question_id": q1["id"], "chosen_option": "B", "status": "answered", "rev": 1},  # wrong: -1
                {"question_id": q2["id"], "chosen_option": "powerhouse", "status": "answered", "rev": 1},  # wrong: -0.5
                {"question_id": q3["id"], "chosen_option": "photosynthesis ;; wrong", "status": "answered", "rev": 1},  # wrong (no partial): 0 neg
                {"question_id": q4["id"], "chosen_option": "3.55", "status": "answered", "rev": 1},  # within +-0.1: +5
            ]
        },
    )
    assert sub.status_code == 200
    assert sub.get_json()["attempt"]["score"] == 3.5  # -1 - 0.5 - 0 + 5 = 3.5

    # Enable partial_blanks in Settings and re-score via response override clear / update
    s_res = client.put("/api/settings", json={"partial_blanks": "true"})
    assert s_res.status_code == 200
    assert s_res.get_json()["settings"]["partial_blanks"] == "true"

    detail = client.get(f"/api/attempts/{att_id}").get_json()
    q2_resp_id = detail["questions"][1]["response"]["id"]

    # Override Q2 to correct -> Q2 swings from -0.5 to +3 (+3.5) and Q3 gains 2.0 partial credit!
    ov = client.post(
        f"/api/attempts/{att_id}/responses/{q2_resp_id}/override",
        json={"override_correct": True},
    )
    assert ov.status_code == 200
    assert ov.get_json()["attempt"]["score"] == 9.0
    assert ov.get_json()["response"]["override_correct"] is True

    # Reset override and test accept-alternative on Q2 ("powerhouse") with audit log & re-score
    client.post(f"/api/attempts/{att_id}/responses/{q2_resp_id}/override", json={"override_correct": None})
    alt = client.post(
        f"/api/questions/{q2['id']}/accept-alternative",
        json={"blank_index": 0, "answer": "powerhouse"},
    )
    assert alt.status_code == 200
    alt_data = alt.get_json()
    assert "powerhouse" in alt_data["question"]["accepted_answers"][0]
    assert len(alt_data["question"]["audit_log"]) == 1
    assert alt_data["question"]["audit_log"][0]["username"] == "testuser"
    assert alt_data["question"]["audit_log"][0]["answer"] == "powerhouse"

    att_after = client.get(f"/api/attempts/{att_id}").get_json()["attempt"]
    assert att_after["score"] == 9.0

    # Verify ErrorEntry removed for Q2 because it is now correct
    with app.app_context():
        assert ErrorEntry.query.filter_by(question_id=q2["id"]).first() is None
        assert ErrorEntry.query.filter_by(question_id=q1["id"]).first() is not None

    # ZIP backup roundtrip preserves marks_by_type, accepted_answers, tolerances, overrides, audit_log
    z_bytes = client.get("/api/backup/export").data
    with app.app_context():
        for e in Exam.query.all():
            db.session.delete(e)
        db.session.commit()
    imp = client.post(
        "/api/backup/import",
        data={"file": (io.BytesIO(z_bytes), "backup.zip")},
        content_type="multipart/form-data",
    )
    assert imp.status_code == 200
    restored = client.get(f"/api/exams/{client.get('/api/exams').get_json()['exams'][0]['id']}").get_json()["exam"]
    assert restored["marks_by_type"] == {"tita": {"correct": 3.0, "negative": 0.5}}
    assert restored["max_score"] == 16.0
    assert restored["questions"][2]["blank_count"] == 2
    assert restored["questions"][3]["abs_tol"] == 0.1
    assert restored["questions"][1]["accepted_answers"] == [["mitochondria", "powerhouse"]]
    assert len(restored["questions"][1]["audit_log"]) == 1
