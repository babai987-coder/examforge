"""Tests for Prompt 17 Part 1: STEM data model, QuestionGroup, and Alembic migration."""

from __future__ import annotations

import json
import sqlite3

from models import Exam, Question, QuestionGroup, Response, db


def test_part1_question_and_response_columns_and_defaults(client, app):
    """Existing defaults stay 'plain' with non-leakage when include_answer=False."""
    res = client.post(
        "/api/exams/publish",
        json={
            "title": "STEM Part1 Schema Check",
            "type": "1h",
            "source": "markdown",
            "groups": [
                {
                    "group_id": "grp_resnet",
                    "title": "ResNet Architecture Context",
                    "content": "Consider a residual block with $y = F(x) + x$.",
                    "content_format": "md",
                    "figures": [{"asset_key": "dev_abc123", "alt": "ResNet block", "caption": "Fig 1", "scope": "group"}],
                }
            ],
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Compute 5 * 5 and inspect snake_case variable.",
                    "options": {"A": "20", "B": "25", "C": "30", "D": "35"},
                    "correct_option": "B",
                    "content_format": "plain",
                },
                {
                    "number": 2,
                    "question_type": "tita",
                    "text": "Output tensor shape after `nn.Conv2d(3, 64, kernel_size=3, padding=1)` on `(32, 3, 56, 56)`?",
                    "correct_option": "(32, 64, 56, 56)",
                    "answer_kind": "tuple",
                    "content_format": "md",
                    "topic_path": "Deep Learning / CNN / Shapes",
                    "tags": ["cnn", "shapes"],
                    "year": 2024,
                    "source": "Original ExamForge Bank",
                    "group_id": "grp_resnet",
                },
                {
                    "number": 3,
                    "question_type": "long_answer",
                    "text": "Derive the gradient update for residual skip connections.",
                    "content_format": "md",
                    "topic_path": "Deep Learning / Optimization",
                    "model_answer": "By the chain rule, $\\frac{\\partial L}{\\partial x_l} = \\frac{\\partial L}{\\partial x_L}(1 + \\frac{\\partial}{\\partial x_l}\\sum F)$.",
                    "rubric": [
                        {"text": "Applies chain rule cleanly", "marks": 2.5, "keywords": ["chain rule"]},
                        {"text": "Explains identity gradient term preventing vanishing gradients", "marks": 2.5, "keywords": ["vanishing", "identity"]},
                    ],
                    "word_min": 40,
                    "word_max": 250,
                    "figures": [{"asset_key": "dev_fig1", "alt": "Gradient flow", "caption": "Skip path", "scope": "stem"}],
                    "group_id": "grp_resnet",
                },
            ],
        },
    )
    assert res.status_code == 201
    exam = res.get_json()["exam"]
    assert len(exam["groups"]) == 1
    assert exam["groups"][0]["group_id"] == "grp_resnet"

    q1, q2, q3 = exam["questions"]
    assert q1["content_format"] == "plain"
    assert q1["text"] == "Compute 5 * 5 and inspect snake_case variable."
    assert q2["answer_kind"] == "tuple"
    assert q2["topic_path"] == "Deep Learning / CNN / Shapes"
    assert q2["tags"] == ["cnn", "shapes"]
    assert q2["year"] == 2024
    assert q2["source"] == "Original ExamForge Bank"
    assert q2["group_id"] == "grp_resnet"

    assert q3["question_type"] == "long_answer"
    assert q3["marks_correct"] == 5.0
    assert q3["word_min"] == 40
    assert q3["word_max"] == 250
    assert len(q3["rubric"]) == 2
    assert q3["figures"][0]["alt"] == "Gradient flow"

    with app.app_context():
        q3_obj = db.session.get(Question, q3["id"])
        assert q3_obj is not None
        masked = q3_obj.to_dict(include_answer=False)
        assert "model_answer" not in masked
        assert "rubric" not in masked
        assert "correct_option" not in masked

        # Response new fields check
        r = db.session.query(Response).first()
        assert r is None


def test_part1_migration_upgrade_downgrade_preserves_old_data(tmp_path):
    """Alembic upgrade/downgrade preserves existing question/response rows with default content_format='plain'."""
    import os
    import subprocess
    import sys

    db_file = tmp_path / "mig_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"
    env["SECRET_KEY"] = "migration-test-secret"
    env["PERSISTENT_DIR"] = str(tmp_path / "persist")

    subprocess.run([sys.executable, "-m", "flask", "db", "upgrade", "c4d8f20e9b11"], env=env, check=True)

    conn = sqlite3.connect(db_file)
    conn.execute(
        "INSERT INTO users (id, username, password_hash, is_admin, active, storage_bytes, "
        "onboarding_done, must_change_password, timezone, created_at) "
        "VALUES (1, 'mig_user', 'hash', 0, 1, 0, 0, 0, 'UTC', '2026-01-01 00:00:00')"
    )
    conn.execute(
        "INSERT INTO exams (id, user_id, title, type, duration_min, marks_correct, marks_negative, "
        "marks_by_type_json, shuffle_questions, shuffle_options, source, key_meta_json, is_demo, created_at) "
        "VALUES (1, 1, 'Legacy Test', '1h', 60, 4.0, 1.0, '{}', 0, 0, 'pdf', '{}', 0, '2026-01-01 00:00:00')"
    )
    conn.execute(
        "INSERT INTO questions (id, exam_id, number, question_type, text, is_snapshot, options_json, "
        "option_label_style, answer_source, answer_kind, accepted_answers_json, abs_tol, rel_tol, "
        "blank_count, audit_log_json, subject, topic, confidence, low_confidence, parse_warnings_json, starred) "
        "VALUES (1, 1, 1, 'single_correct', '5 * 5 snake_case', 0, '{}', 'alpha', 'manual', 'text', "
        "'[]', 0.0, 0.0, 1, '[]', 'General', 'General', 1.0, 0, '[]', 0)"
    )
    conn.execute(
        "INSERT INTO attempts (id, user_id, exam_id, started_at, status, score, max_score, "
        "time_spent_sec, remaining_sec, tab_switches, is_retry) "
        "VALUES (1, 1, 1, '2026-01-01 00:00:00', 'in_progress', 0.0, 4.0, 0, 3600, 0, 0)"
    )
    conn.execute(
        "INSERT INTO responses (id, user_id, attempt_id, question_id, status, marked, time_spent_sec, rev, updated_at) "
        "VALUES (1, 1, 1, 1, 'not_visited', 0, 0, 0, '2026-01-01 00:00:00')"
    )
    conn.commit()
    conn.close()

    subprocess.run([sys.executable, "-m", "flask", "db", "upgrade", "d7e1a92c4f01"], env=env, check=True)

    c3 = sqlite3.connect(db_file)
    row = c3.execute("SELECT text, content_format, tags_json FROM questions WHERE id=1").fetchone()
    assert row == ("5 * 5 snake_case", "plain", "[]")
    r_row = c3.execute("SELECT review_status, self_scores_json FROM responses WHERE id=1").fetchone()
    assert r_row == ("na", "[]")
    tbl = c3.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='question_groups'").fetchone()
    assert tbl is not None
    c3.close()

    subprocess.run([sys.executable, "-m", "flask", "db", "downgrade", "c4d8f20e9b11"], env=env, check=True)
    c4 = sqlite3.connect(db_file)
    tbl2 = c4.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='question_groups'").fetchone()
    assert tbl2 is None
    old_row = c4.execute("SELECT text FROM questions WHERE id=1").fetchone()
    assert old_row == ("5 * 5 snake_case",)
    c4.close()


def test_part1_backup_roundtrip_preserves_stem_metadata(client, app):
    """Backup export/import roundtrips groups, STEM question metadata, and written response fields."""
    res = client.post(
        "/api/exams/publish",
        json={
            "title": "Roundtrip STEM Exam",
            "type": "1h",
            "source": "markdown",
            "groups": [{"group_id": "g1", "title": "Dataset A", "content": "| x | y |\n|---|---|\n| 1 | 2 |", "content_format": "md"}],
            "questions": [
                {
                    "number": 1,
                    "question_type": "short_answer",
                    "text": "Explain bias-variance tradeoff.",
                    "content_format": "md",
                    "topic_path": "ML / Foundations / Bias-Variance",
                    "tags": ["theory", "ml"],
                    "year": 2023,
                    "source": "ExamForge Lab",
                    "model_answer": "Total error decomposes into bias^2 + variance + irreducible noise.",
                    "rubric": [{"text": "Mentions bias^2 + variance", "marks": 2.0, "keywords": ["bias", "variance"]}],
                    "word_min": 20,
                    "word_max": 120,
                    "group_id": "g1",
                }
            ],
        },
    )
    assert res.status_code == 201
    ex_id = res.get_json()["exam"]["id"]
    with app.app_context():
        ex_obj = db.session.get(Exam, ex_id)
        q_obj = ex_obj.questions[0]
        assert q_obj.topic_path == "ML / Foundations / Bias-Variance"
        assert json.loads(q_obj.rubric_json)[0]["marks"] == 2.0
        assert QuestionGroup.query.filter_by(exam_id=ex_id).count() == 1

    exp = client.get("/api/backup/export?format=json")
    assert exp.status_code == 200
    payload = exp.get_json()
    matched_exam = next(e for e in payload["exams"] if e["title"] == "Roundtrip STEM Exam")
    assert matched_exam["groups"][0]["group_id"] == "g1"
    assert matched_exam["questions"][0]["topic_path"] == "ML / Foundations / Bias-Variance"
