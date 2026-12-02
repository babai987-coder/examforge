"""Pytest coverage for Section A: Submit button unlock window & server enforcement."""

from __future__ import annotations

from datetime import datetime, timedelta

import pymupdf
from flask_migrate import upgrade as flask_db_upgrade
from sqlalchemy import text

from app import create_app
from models import Attempt, db
from services.importers.markdown_importer import parse_markdown
from services.importers.pdf_importer import PdfImporter


def _publish_exam(client, **overrides):
    payload = {
        "title": "Submit Unlock Test",
        "type": "1h",
        "duration_min": 60,
        "marks_correct": 4.0,
        "marks_negative": 1.0,
        "questions": [
            {
                "number": 1,
                "text": "2 + 2 = ?",
                "options": {"A": "3", "B": "4", "C": "5", "D": "6"},
                "correct_option": "B",
                "subject": "Math",
                "topic": "Arithmetic",
            }
        ],
    }
    payload.update(overrides)
    return client.post("/api/exams/publish", json=payload)


def test_alembic_migration_adds_submit_unlock_minutes_with_existing_data(tmp_path, monkeypatch):
    """Existing database at previous head upgrades cleanly and sets submit_unlock_minutes=10."""
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_path = tmp_path / "legacy_upgrade.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "mig-test-secret",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="d44626a164c3")
        db.session.execute(
            text(
                "INSERT INTO users (username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES ('olduser', 'hash', 0, 'UTC', 0, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (user_id, title, type, duration_min, marks_correct, marks_negative, shuffle_questions, shuffle_options, source, is_demo, created_at) "
                "VALUES (1, 'Legacy Exam', '1h', 60, 4.0, 0.0, 0, 0, 'pdf', 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.commit()

        flask_db_upgrade(revision="668ded671593")
        val = db.session.execute(text("SELECT submit_unlock_minutes FROM exams WHERE id = 1")).scalar()
        assert val == 10


def test_default_settings_and_review_validation(client):
    s = client.get("/api/settings").get_json()["settings"]
    assert s["default_submit_unlock_minutes"] == "10"

    bad_set = client.put("/api/settings", json={"default_submit_unlock_minutes": "-2"})
    assert bad_set.status_code == 400

    upd = client.put("/api/settings", json={"default_submit_unlock_minutes": "15"})
    assert upd.status_code == 200
    assert upd.get_json()["settings"]["default_submit_unlock_minutes"] == "15"

    # Publishing without explicit submit_unlock_minutes inherits the user setting (15)
    pub_default = _publish_exam(client, title="Inherited Unlock")
    assert pub_default.status_code == 201
    ex = pub_default.get_json()["exam"]
    assert ex["submit_unlock_minutes"] == 15

    # Cannot exceed duration on publish or patch
    bad_pub = _publish_exam(client, title="Too High Unlock", duration_min=20, submit_unlock_minutes=25)
    assert bad_pub.status_code == 400

    bad_patch = client.patch(f"/api/exams/{ex['id']}", json={"submit_unlock_minutes": 61})
    assert bad_patch.status_code == 400


def test_v1_header_parses_submit_unlock_minutes(tmp_path):
    pdf_path = tmp_path / "v1_unlock.pdf"
    lines = [
        "EXAM TITLE: Unlock Header Paper",
        "EXAM TYPE: 1 HOUR",
        "TOTAL QUESTIONS: 1",
        "MARKS PER CORRECT: 4.0",
        "NEGATIVE MARKING: 1.0",
        "SUBMIT UNLOCK: 12",
        "Q1. 1 + 1 = ?",
        "A) 1",
        "B) 2",
        "C) 3",
        "D) 4",
    ]
    doc = pymupdf.open()
    page = doc.new_page()
    for i, ln in enumerate(lines):
        page.insert_text((50, 50 + i * 16), ln, fontsize=10)
    doc.save(str(pdf_path))
    doc.close()

    importer = PdfImporter(tmp_path / "job", "1/job")
    qs = importer.parse(pdf_path)
    assert len(qs) == 1
    assert importer.last_metadata["exam_meta"]["submit_unlock_minutes"] == 12

    md_text = (
        "# Markdown Unlock Paper\nEXAM TYPE: 2h\nSUBMIT UNLOCK: 0\n\n1. Capital of France?\nA) Berlin\nB) Paris\nC) Rome\nD) Madrid\n"
    )
    md_res = parse_markdown(md_text)
    assert md_res["exam_meta"]["submit_unlock_minutes"] == 0


def test_submit_lock_boundaries_and_server_enforcement(client, app, monkeypatch):
    import models as models_mod
    import routes.attempts as attempts_mod
    import routes.errors as errors_mod
    import routes.helpers as helpers_mod

    fixed_now = datetime(2030, 6, 1, 12, 0, 0)
    clock = {"now": fixed_now}
    for mod in (models_mod, attempts_mod, helpers_mod, errors_mod):
        monkeypatch.setattr(mod, "utcnow", lambda: clock["now"])

    # 20-minute test with submit_unlock_minutes=15 -> effective window = min(15, 20//2) = 10 min
    res20 = _publish_exam(client, title="20 Min Exam", duration_min=20, submit_unlock_minutes=15)
    assert res20.status_code == 201
    ex20 = res20.get_json()["exam"]
    att20_data = client.post(f"/api/exams/{ex20['id']}/attempts", json={}).get_json()
    att20_id = att20_data["attempt_id"]
    att20 = att20_data["attempt"]
    assert att20["submit_unlock_minutes"] == 10
    assert att20["submit_locked"] is True
    assert att20["server_now"] == fixed_now.isoformat()
    assert att20["submit_unlock_at"] == (fixed_now + timedelta(minutes=10)).isoformat()

    # Autosave stays unaffected while submit is locked
    auto_res = client.post(
        f"/api/attempts/{att20_id}/autosave",
        json={"responses": [{"question_id": ex20["questions"][0]["id"], "chosen_option": "B", "status": "answered", "rev": 1}]},
    )
    assert auto_res.status_code == 200
    assert auto_res.get_json()["submit_locked"] is True

    # 1 second before unlock_at -> rejected with 403 {code: "submit_locked", unlocks_in_sec: 1}
    clock["now"] = fixed_now + timedelta(minutes=9, seconds=59)
    early = client.post(f"/api/attempts/{att20_id}/submit", json={})
    assert early.status_code == 403
    early_json = early.get_json()
    assert early_json["code"] == "submit_locked"
    assert early_json["unlocks_in_sec"] == 1

    # Exactly at unlock_at -> allowed (200)
    clock["now"] = fixed_now + timedelta(minutes=10)
    exact = client.post(f"/api/attempts/{att20_id}/submit", json={})
    assert exact.status_code == 200
    assert exact.get_json()["attempt"]["status"] == "submitted"


def test_12_min_window_6_and_setting_0_and_4_min_retry_and_auto_finalize(client, app, monkeypatch):
    import models as models_mod
    import routes.attempts as attempts_mod
    import routes.errors as errors_mod
    import routes.helpers as helpers_mod

    base = datetime(2030, 6, 1, 14, 0, 0)
    clock = {"now": base}
    for mod in (models_mod, attempts_mod, helpers_mod, errors_mod):
        monkeypatch.setattr(mod, "utcnow", lambda: clock["now"])

    # 12-min exam with default 10 -> effective window = min(10, 12 // 2) = 6 min
    ex12 = _publish_exam(client, title="12 Min Exam", duration_min=12, submit_unlock_minutes=10).get_json()["exam"]
    att12_id = client.post(f"/api/exams/{ex12['id']}/attempts", json={}).get_json()["attempt_id"]
    att12 = client.get(f"/api/attempts/{att12_id}").get_json()["attempt"]
    assert att12["submit_unlock_minutes"] == 6
    assert att12["submit_unlock_at"] == (base + timedelta(minutes=6)).isoformat()

    # 1s before (5m59s elapsed, 6m01s left) -> 403
    clock["now"] = base + timedelta(minutes=5, seconds=59)
    assert client.post(f"/api/attempts/{att12_id}/submit", json={}).status_code == 403
    # At 6m00s elapsed -> 200
    clock["now"] = base + timedelta(minutes=6)
    assert client.post(f"/api/attempts/{att12_id}/submit", json={}).status_code == 200

    # Setting 0 -> immediately unlocked
    ex0 = _publish_exam(client, title="Always Unlocked", duration_min=60, submit_unlock_minutes=0).get_json()["exam"]
    att0 = client.post(f"/api/exams/{ex0['id']}/attempts", json={}).get_json()["attempt"]
    assert att0["submit_locked"] is False
    assert att0["submit_unlock_at"] is None
    assert client.post(f"/api/attempts/{att0['id']}/submit", json={}).status_code == 200

    # 4-minute retry (is_retry=True) -> always unlocked even if parent exam had 10m unlock
    clock["now"] = base
    ex_err = _publish_exam(client, title="Parent With Lock", duration_min=60, submit_unlock_minutes=10).get_json()["exam"]
    qid = ex_err["questions"][0]["id"]
    parent_att_id = client.post(f"/api/exams/{ex_err['id']}/attempts", json={}).get_json()["attempt_id"]
    # Advance to ends_at to verify auto-submit/submit at ends_at also succeeds
    clock["now"] = base + timedelta(minutes=60)
    fin = client.post(
        f"/api/attempts/{parent_att_id}/submit",
        json={"responses": [{"question_id": qid, "chosen_option": "A", "status": "answered"}]},
    )
    assert fin.status_code == 200

    errs = client.get("/api/errors").get_json()["errors"]
    parent_errs = [e for e in errs if e["exam_id"] == ex_err["id"]]
    assert len(parent_errs) == 1
    retry_resp = client.post("/api/errors/retry", json={"error_ids": [parent_errs[0]["id"]]}).get_json()
    retry_id = retry_resp["attempt_id"]
    # Simulate a 4-minute retry deadline
    with app.app_context():
        r_att = db.session.get(Attempt, retry_id)
        r_att.ends_at = clock["now"] + timedelta(minutes=4)
        db.session.commit()
    retry_att = client.get(f"/api/attempts/{retry_id}").get_json()["attempt"]
    assert retry_att["is_retry"] is True
    assert retry_att["submit_locked"] is False
    assert retry_att["submit_unlock_at"] is None
    assert client.post(f"/api/attempts/{retry_id}/submit", json={}).status_code == 200
