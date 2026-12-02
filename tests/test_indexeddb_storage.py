"""Section E backend tests: assets migration, ack file deletion, per-asset fallback, server-move, and 24h cleanup."""

from __future__ import annotations

import hashlib
import shutil
from datetime import timedelta
from pathlib import Path

from flask_migrate import upgrade as flask_db_upgrade
from sqlalchemy import text

from app import create_app
from models import Asset, Question, db, utcnow
from services.job_manager import compute_sha256, run_ttl_and_trash_cleanup


def test_assets_migration_marks_existing_images_server_storage(tmp_path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    db_path = tmp_path / "assets_mig.db"
    mig_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "assets-mig",
        }
    )
    with mig_app.app_context():
        db.drop_all()
        db.session.commit()
        flask_db_upgrade(revision="31d9e89dd694")

        db.session.execute(
            text(
                "INSERT INTO users (username, password_hash, storage_bytes, timezone, is_admin, active, onboarding_done, must_change_password, created_at) "
                "VALUES ('u1', 'h', 0, 'UTC', 0, 1, 0, 0, '2026-01-01 00:00:00')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO exams (user_id, title, type, duration_min, marks_correct, marks_negative, submit_unlock_minutes, shuffle_questions, shuffle_options, source, is_demo, created_at, marks_by_type_json) "
                "VALUES (1, 'Img Exam', '1h', 60, 4.0, 0.0, 10, 0, 0, 'pdf', 0, '2026-01-01 00:00:00', '{}')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO questions (exam_id, number, question_type, text, image_path, page_image_path, is_snapshot, options_json, option_label_style, correct_option, answer_kind, accepted_answers_json, abs_tol, rel_tol, blank_count, audit_log_json, subject, topic, confidence, starred) "
                "VALUES (1, 1, 'single_correct', 'Q?', '1/job1/q_1.webp', '1/job1/page_1.webp', 0, '{\"A\":\"1\",\"B\":\"2\"}', 'alpha', 'A', 'text', '[]', 0.0, 0.0, 1, '[]', 'Gen', 'Gen', 1.0, 0)"
            )
        )
        db.session.commit()

        flask_db_upgrade()

        rows = Asset.query.order_by(Asset.kind.asc()).all()
        assert len(rows) == 2
        assert all(r.storage == "server" for r in rows)
        expected_diag_key = hashlib.sha256(b"1:1/job1/q_1.webp").hexdigest()[:32]
        assert any(r.kind == "diagram" and r.asset_key == expected_diag_key for r in rows)
        q = db.session.get(Question, 1)
        qd = q.to_dict()
        assert qd["image_asset_key"] == expected_diag_key
        assert qd["image_storage"] == "server"


def test_asset_ack_per_asset_fallback_server_move_and_24h_cleanup(client, app):
    # Publish a snapshot/crop asset + simulated PDF parse job
    upload_root = Path(app.config["UPLOAD_FOLDER"])
    user_id = 1
    job_id = "jobabc123456"
    job_dir = upload_root / str(user_id) / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    img1 = job_dir / "q_1.webp"
    img2 = job_dir / "q_2.webp"
    pdf_file = job_dir / "orig.pdf"
    img1.write_bytes(b"RIFF____WEBP_IMG_1")
    img2.write_bytes(b"RIFF____WEBP_IMG_2")
    pdf_file.write_bytes(b"%PDF-1.4\n%fake")

    from models import ParseJob, compute_asset_key

    with app.app_context():
        db.session.add(
            ParseJob(
                id=job_id,
                user_id=user_id,
                filename="test.pdf",
                sha256="abc",
                status="completed",
                pages_done=1,
                total_pages=1,
            )
        )
        db.session.commit()

    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Asset Lifecycle Exam",
            "submit_unlock_minutes": 0,
            "questions": [
                {
                    "number": 1,
                    "question_type": "single_correct",
                    "text": "Q1",
                    "options": {"A": "1", "B": "2"},
                    "correct_option": "A",
                    "image_path": f"1/{job_id}/q_1.webp",
                },
                {
                    "number": 2,
                    "question_type": "single_correct",
                    "text": "Q2",
                    "options": {"A": "3", "B": "4"},
                    "correct_option": "B",
                    "image_path": f"1/{job_id}/q_2.webp",
                },
            ],
        },
    )
    assert pub.status_code == 201
    ex = pub.get_json()["exam"]
    key1 = ex["questions"][0]["image_asset_key"]
    key2 = ex["questions"][1]["image_asset_key"]
    assert key1 == compute_asset_key(user_id, f"1/{job_id}/q_1.webp")
    assert ex["questions"][0]["image_storage"] == "server"

    # Ack ONLY key1 (simulating per-asset fallback where key2 hit QuotaExceededError)
    ack = client.post(f"/api/import/{job_id}/assets/ack", json={"asset_keys": [key1]})
    assert ack.status_code == 200
    assert ack.get_json()["acked"] == [key1]
    assert not img1.exists()
    assert img2.exists()  # Per-asset fallback kept key2 on server

    # /api/assets/server-list lists ONLY key2 with its SHA-256
    srv = client.get("/api/assets/server-list")
    assert srv.status_code == 200
    srv_assets = srv.get_json()["assets"]
    assert len(srv_assets) == 1
    assert srv_assets[0]["asset_key"] == key2
    assert srv_assets[0]["sha256"] == compute_sha256(img2)

    # Move remaining server asset key2 -> device
    mv = client.post("/api/assets/ack-move", json={"asset_keys": [key2]})
    assert mv.status_code == 200
    assert mv.get_json()["moved"] == [key2]
    assert not img2.exists()
    assert mv.get_json()["storage_bytes"] == 0

    # 24h cleanup removes unacknowledged staging Asset + file older than 24h, preserves published server assets
    with app.app_context():
        stale_dir = upload_root / "1" / "stale_unacked_job"
        stale_dir.mkdir(parents=True, exist_ok=True)
        stale_img = stale_dir / "q_stale.webp"
        stale_img.write_bytes(b"stale")
        stale_rel = "1/stale_unacked_job/q_stale.webp"
        db.session.add(
            Asset(
                user_id=1,
                exam_id=None,
                question_id=None,
                job_id="stale_unacked_job",
                kind="diagram",
                asset_key=compute_asset_key(1, stale_rel),
                rel_path=stale_rel,
                storage="server",
                created_at=utcnow() - timedelta(hours=25),
            )
        )
        db.session.commit()
        res = run_ttl_and_trash_cleanup(app.config["UPLOAD_FOLDER"], app.config["CACHE_FOLDER"])
        assert res["removed_unacked"] == 1
        assert not stale_img.exists()
        shutil.rmtree(stale_dir, ignore_errors=True)

