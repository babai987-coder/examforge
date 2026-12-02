"""Pytest suite for Section B: Variable option count (2..10, A..J), validation, parser, shuffle, and backup."""

from __future__ import annotations

import io
import zipfile

import pymupdf
from flask_migrate import upgrade as flask_db_upgrade
from sqlalchemy import text

from app import create_app
from models import Exam, Question, db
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


def test_migration_adds_option_label_style_preserving_existing_questions(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_path = tmp_path / "var_opt_mig.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "var-opt-mig",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="668ded671593")
        db.session.execute(
            text(
                "INSERT INTO users (username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES ('u1', 'h', 0, 'UTC', 0, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (user_id, title, type, duration_min, marks_correct, marks_negative, submit_unlock_minutes, shuffle_questions, shuffle_options, source, is_demo, created_at) "
                "VALUES (1, 'E1', '1h', 60, 4.0, 0.0, 10, 0, 0, 'pdf', 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO questions (exam_id, number, question_type, text, is_snapshot, options_json, correct_option, subject, topic, confidence, starred) "
                "VALUES (1, 1, 'single_correct', 'Old Q?', 0, '{\"A\": \"One\", \"B\": \"Two\", \"C\": \"Three\", \"D\": \"Four\", \"E\": \"Five\"}', 'E', 'Gen', 'Gen', 1.0, 0)"
            )
        )
        db.session.commit()

        flask_db_upgrade(revision="4cd5090d8c5a")
        style = db.session.execute(text("SELECT option_label_style FROM questions WHERE id = 1")).scalar()
        assert style == "alpha"
        flask_db_upgrade()
        q = db.session.get(Question, 1)
        assert q.option_count == 5
        assert q.to_dict()["option_count"] == 5


def test_variable_option_counts_validation_and_scoring(client):
    counts = [2, 3, 4, 5, 6, 10]
    letters = list("ABCDEFGHIJ")
    questions_payload = []
    for idx, cnt in enumerate(counts, start=1):
        opts = {letters[i]: f"Opt {letters[i]}" for i in range(cnt)}
        qtype = "multiple_correct" if cnt == 5 else ("true_false" if cnt == 2 else "single_correct")
        ans = "E,C,A" if cnt == 5 else letters[cnt - 1]
        questions_payload.append(
            {
                "number": idx,
                "question_type": qtype,
                "text": f"Question with {cnt} options",
                "options": opts,
                "correct_option": ans,
            }
        )

    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "All Option Counts",
            "type": "1h",
            "submit_unlock_minutes": 0,
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "questions": questions_payload,
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    for q, cnt in zip(ex["questions"], counts):
        assert q["option_count"] == cnt
        assert list(q["options"].keys()) == letters[:cnt]
    assert ex["questions"][3]["correct_option"] == "A,C,E"

    # End-to-end attempt + grading
    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    qs = ex["questions"]
    sub = client.post(
        f"/api/attempts/{att_id}/submit",
        json={
            "responses": [
                {"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered"},
                {"question_id": qs[1]["id"], "chosen_option": "C", "status": "answered"},
                {"question_id": qs[2]["id"], "chosen_option": "D", "status": "answered"},
                {"question_id": qs[3]["id"], "chosen_option": "E,A,C", "status": "answered"},
                {"question_id": qs[4]["id"], "chosen_option": "F", "status": "answered"},
                {"question_id": qs[5]["id"], "chosen_option": "J", "status": "answered"},
            ]
        },
    )
    assert sub.status_code == 200
    assert sub.get_json()["attempt"]["score"] == 24.0


def test_invalid_option_shapes_and_answer_keys_rejected(client):
    # < 2 options
    r1 = client.post(
        "/api/exams/publish",
        json={"title": "Bad", "questions": [{"number": 1, "text": "Q?", "options": {"A": "Only one"}}]},
    )
    assert r1.status_code == 400

    # > 10 options
    r2 = client.post(
        "/api/exams/publish",
        json={
            "title": "Bad",
            "questions": [{"number": 1, "text": "Q?", "options": {c: c for c in "ABCDEFGHIJK"}}],
        },
    )
    assert r2.status_code == 400

    # Gap A, B, D
    r3 = client.post(
        "/api/exams/publish",
        json={"title": "Bad", "questions": [{"number": 1, "text": "Q?", "options": {"A": "1", "B": "2", "D": "4"}}]},
    )
    assert r3.status_code == 400

    # Not starting at A (B, C)
    r4 = client.post(
        "/api/exams/publish",
        json={"title": "Bad", "questions": [{"number": 1, "text": "Q?", "options": {"B": "2", "C": "3"}}]},
    )
    assert r4.status_code == 400

    # Empty option text for non-snapshot
    r5 = client.post(
        "/api/exams/publish",
        json={"title": "Bad", "questions": [{"number": 1, "text": "Q?", "options": {"A": "1", "B": ""}}]},
    )
    assert r5.status_code == 400

    # Answer key outside question's own options ("E" for 3 options A..C)
    r6 = client.post(
        "/api/exams/publish",
        json={
            "title": "Bad Key",
            "questions": [{"number": 1, "text": "Q?", "options": {"A": "1", "B": "2", "C": "3"}, "correct_option": "E"}],
        },
    )
    assert r6.status_code == 400

    # Snapshot with empty option text IS allowed
    snap_ok = client.post(
        "/api/exams/publish",
        json={
            "title": "Snapshot OK",
            "questions": [
                {"number": 1, "text": "Snap", "is_snapshot": True, "options": {"A": "", "B": "", "C": "", "D": "", "E": ""}}
            ],
        },
    )
    assert snap_ok.status_code == 201


def test_numeric_label_mapping_only_when_question_used_numeric_labels(client):
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Numeric vs Alpha Labels",
            "submit_unlock_minutes": 0,
            "questions": [
                {
                    "number": 1,
                    "text": "Had numeric labels 1..5?",
                    "options": {"A": "10", "B": "20", "C": "30", "D": "40", "E": "50"},
                    "option_label_style": "numeric",
                },
                {
                    "number": 2,
                    "text": "Had alpha labels A..E?",
                    "options": {"A": "Alpha", "B": "Beta", "C": "Gamma", "D": "Delta", "E": "Epsilon"},
                    "option_label_style": "alpha",
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]

    # Numeric "5" succeeds for Q1 (maps to E), rejected for Q2 (alpha labels)
    ok_ak = client.post(f"/api/exams/{ex['id']}/answer-key", json={"answers": {"1": "5"}})
    assert ok_ak.status_code == 200
    assert ok_ak.get_json()["answers"]["1"] == "E"

    bad_ak = client.post(f"/api/exams/{ex['id']}/answer-key", json={"answers": {"2": "2"}})
    assert bad_ak.status_code == 400


def test_parsers_support_2_to_10_lowercase_true_false_and_only_drop_conf_on_gaps_dups_lt2(tmp_path):
    # Format V1 with 2, 3, 5, 6, 10 options using ^([A-J])\)\s+(.+)$ and (a)-(j)
    v1_lines = [
        "EXAM TITLE: V1 Variable Opts",
        "EXAM TYPE: 1 HOUR",
        "TOTAL QUESTIONS: 4",
        "Q1. Two options?",
        "A) First",
        "B) Second",
        "Q2. Three lowercase options?",
        "(a) Alpha",
        "(b) Beta",
        "(c) Gamma",
        "Q3. Six options?",
        "A) 1",
        "B) 2",
        "C) 3",
        "D) 4",
        "E) 5",
        "F) 6",
        "Q4. Ten options?",
        "(a) O1",
        "(b) O2",
        "(c) O3",
        "(d) O4",
        "(e) O5",
        "(f) O6",
        "(g) O7",
        "(h) O8",
        "(i) O9",
        "(j) O10",
        "=== ANSWER KEY ===",
        "1. B",
        "2. C",
        "3. F",
        "4. J",
        "=== SOLUTIONS ===",
        "S1. Answer: B. Done.",
        "S2. Answer: C. Done.",
        "S3. Answer: F. Done.",
        "S4. Answer: J. Done.",
    ]
    v1_pdf = tmp_path / "v1_var.pdf"
    _make_pdf_lines(v1_pdf, v1_lines)
    imp = PdfImporter(tmp_path / "job_v1", "1/job_v1")
    v1_qs = imp.parse(v1_pdf)
    assert len(v1_qs) == 4
    assert [len(q["options"]) for q in v1_qs] == [2, 3, 6, 10]
    assert [q["correct_option"] for q in v1_qs] == ["B", "C", "F", "J"]
    assert all(q["confidence"] == 1.0 and not q["low_confidence"] for q in v1_qs)

    # Generic PDF: 5 options, True/False auto 2 options, numeric 1..6 + gap + duplicate
    gen_lines = [
        "1. Five choices:",
        "(a) One",
        "(b) Two",
        "(c) Three",
        "(d) Four",
        "(e) Five",
        "2. Sky is blue. True or False?",
        "3. Numeric six:",
        "(1) P",
        "(2) Q",
        "(3) R",
        "(4) S",
        "(5) T",
        "(6) U",
        "4. Gap choices:",
        "A) Alpha",
        "B) Beta",
        "D) Delta",
        "5. Duplicate choice:",
        "A) First",
        "A) Duplicate",
        "B) Second",
        "Answer Key",
        "1. E",
        "3. 6",
    ]
    gen_pdf = tmp_path / "gen_var.pdf"
    _make_pdf_lines(gen_pdf, gen_lines)
    imp2 = PdfImporter(tmp_path / "job_gen", "1/job_gen")
    g_qs = imp2.parse(gen_pdf)
    assert len(g_qs) == 5
    assert list(g_qs[0]["options"].keys()) == ["A", "B", "C", "D", "E"]
    assert g_qs[0]["confidence"] == 1.0 and g_qs[0]["correct_option"] == "E"
    assert g_qs[1]["question_type"] == "true_false"
    assert g_qs[1]["options"] == {"A": "True", "B": "False"}
    assert g_qs[1]["confidence"] == 1.0
    assert list(g_qs[2]["options"].keys()) == ["A", "B", "C", "D", "E", "F"]
    assert g_qs[2]["option_label_style"] == "numeric"
    assert g_qs[2]["correct_option"] == "F"
    assert g_qs[3]["low_confidence"] is True  # gap A, B, D
    assert g_qs[4]["low_confidence"] is True  # duplicate A

    # Markdown with 10 options + gap
    md = parse_markdown(
        "\n".join(
            [
                "# Ten Option MD",
                "1. Pick tenth:",
                *[f"{c}) Choice {c}" for c in "ABCDEFGHIJ"],
                "2. Gap:",
                "A) x",
                "C) y",
                "## Answer Key",
                "1. J",
            ]
        )
    )
    assert len(md["questions"][0]["options"]) == 10
    assert md["questions"][0]["correct_option"] == "J"
    assert md["questions"][0]["low_confidence"] is False
    assert md["questions"][1]["low_confidence"] is True


def test_shuffle_options_per_attempt_for_any_count_and_backup_roundtrip(client, app):
    letters = list("ABCDEFGHIJ")
    questions_payload = [
        {
            "number": i,
            "question_type": "single_correct",
            "text": f"Q{i}",
            "options": {letters[j]: f"Item {j}" for j in range(cnt)},
            "correct_option": letters[cnt - 1],
        }
        for i, cnt in enumerate((2, 3, 5, 6, 10), start=1)
    ]
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Shuffle All Counts",
            "submit_unlock_minutes": 0,
            "shuffle_options": True,
            "questions": questions_payload,
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]

    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    att_detail = client.get(f"/api/attempts/{att_id}").get_json()
    order_map = att_detail["option_order_map"]
    for q in att_detail["questions"]:
        order = q["option_order"]
        orig_keys = list(q["options"].keys())
        assert sorted(order) == sorted(orig_keys)
        assert order_map[str(q["id"])] == order

    # 10-option question has 1/3,628,800 chance of identity order
    q10 = att_detail["questions"][-1]
    assert q10["option_order"] != letters

    # Backup ZIP roundtrip preserves 2..10 options without truncating to A..D
    z_bytes = client.get("/api/backup/export").data
    with zipfile.ZipFile(io.BytesIO(z_bytes)) as zf:
        assert "backup.json" in zf.namelist()
    with app.app_context():
        for e in Exam.query.all():
            db.session.delete(e)
        db.session.commit()

    rest = client.post(
        "/api/backup/import",
        data={"file": (io.BytesIO(z_bytes), "backup.zip")},
        content_type="multipart/form-data",
    )
    assert rest.status_code == 200
    restored_ex = client.get("/api/exams").get_json()["exams"][0]
    full_ex = client.get(f"/api/exams/{restored_ex['id']}").get_json()["exam"]
    assert [q["option_count"] for q in full_ex["questions"]] == [2, 3, 5, 6, 10]

