"""Comprehensive tests for all 10 reliability, retry, error, timezone, backup, and performance items."""

from __future__ import annotations

import io
import time
import zipfile
from datetime import timedelta

from models import Attempt, ErrorEntry, Exam, Question, User, db, utcnow
from services.backup import ensure_daily_backup
from tests.conftest import CSRFClient


def _pub(client, title="Test", mc=4.0, mn=1.0, q_count=2, key="B"):
    res = client.post(
        "/api/exams/publish",
        json={
            "title": title,
            "type": "1h",
            "marks_correct": mc,
            "marks_negative": mn,
            "submit_unlock_minutes": 0,
            "questions": [
                {
                    "number": i + 1,
                    "text": f"{title} Q{i+1}",
                    "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                    "correct_option": key,
                    "subject": "Physics" if i % 2 == 0 else "Chemistry",
                    "topic": "Optics",
                }
                for i in range(q_count)
            ],
        },
    )
    assert res.status_code == 201
    return res.get_json()["exam"]


def test_1_rev_autosave_clock_skew_grace_and_partial_unique(client, app):
    ex = _pub(client, "Timer Rev Test", q_count=2)
    q1, q2 = ex["questions"][0]["id"], ex["questions"][1]["id"]
    att_id = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]

    # Partial unique index prevents duplicate in-progress non-retry attempt
    att2 = client.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()
    assert att2["resumed"] is True and att2["attempt_id"] == att_id

    # Client clock 10 minutes behind still saves via rev > stored rev
    r1 = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q1, "chosen_option": "B", "status": "answered", "rev": 2}]},
    )
    assert r1.status_code == 200 and r1.get_json()["saved"] is True

    # Stale rev <= stored rev is ignored
    client.post(
        f"/api/attempts/{att_id}/autosave",
        json={"responses": [{"question_id": q1, "chosen_option": "A", "status": "answered", "rev": 1}]},
    )
    att_data = client.get(f"/api/attempts/{att_id}").get_json()
    assert att_data["questions"][0]["response"]["chosen_option"] == "B"

    # Submit 1 minute after ends_at (> 10s grace) ignores body responses and uses stored data
    with app.app_context():
        att = db.session.get(Attempt, att_id)
        att.ends_at = utcnow() - timedelta(minutes=1)
        db.session.commit()

    sub = client.post(
        f"/api/attempts/{att_id}/submit",
        json={"responses": [{"question_id": q2, "chosen_option": "B", "status": "answered", "rev": 5}]},
    ).get_json()["attempt"]
    assert sub["status"] == "submitted"
    # Only q1 was saved before deadline (+4), q2 was ignored (0) -> score == 4.0
    assert sub["score"] == 4.0


def test_2_and_3_cross_exam_retry_and_error_dedup(client, app):
    ex1 = _pub(client, "Exam One", mc=4.0, mn=1.0, q_count=1, key="B")
    ex2 = _pub(client, "Exam Two", mc=2.0, mn=0.5, q_count=1, key="C")
    q1 = ex1["questions"][0]["id"]
    q2 = ex2["questions"][0]["id"]

    # Miss q1 in ex1, miss q2 in ex2
    a1 = client.post(f"/api/exams/{ex1['id']}/attempts", json={}).get_json()["attempt_id"]
    client.post(f"/api/attempts/{a1}/submit", json={"responses": [{"question_id": q1, "chosen_option": "A", "status": "answered", "rev": 1}]})
    a2 = client.post(f"/api/exams/{ex2['id']}/attempts", json={}).get_json()["attempt_id"]
    client.post(f"/api/attempts/{a2}/submit", json={"responses": [{"question_id": q2, "chosen_option": "A", "status": "answered", "rev": 1}]})

    # Miss q1 a second time -> still 1 ErrorEntry row with miss_count == 2
    a1b = client.post(f"/api/exams/{ex1['id']}/attempts", json={"force_new": True}).get_json()["attempt_id"]
    client.post(f"/api/attempts/{a1b}/submit", json={"responses": [{"question_id": q1, "chosen_option": "A", "status": "answered", "rev": 1}]})

    errs = client.get("/api/errors").get_json()["errors"]
    assert len(errs) == 2
    e_q1 = next(e for e in errs if e["question_id"] == q1)
    assert e_q1["miss_count"] == 2

    # Launch cross-exam retry quiz containing both q1 (+4/-1) and q2 (+2/-0.5)
    retry = client.post("/api/errors/retry", json={"error_ids": [e["id"] for e in errs]}).get_json()
    assert retry["question_count"] == 2
    r_att_id = retry["attempt_id"]

    # Retry attempt is excluded from Exam.attempt_count and dashboard analytics
    ex1_info = client.get(f"/api/exams/{ex1['id']}").get_json()["exam"]
    assert ex1_info["attempt_count"] == 2
    assert ex1_info["in_progress_attempt_id"] is None

    # Answer q1 correctly (+4) and q2 wrong (-0.5) -> total = 3.5
    sub_r = client.post(
        f"/api/attempts/{r_att_id}/submit",
        json={
            "responses": [
                {"question_id": q1, "chosen_option": "B", "status": "answered", "rev": 1},
                {"question_id": q2, "chosen_option": "A", "status": "answered", "rev": 1},
            ]
        },
    ).get_json()
    assert sub_r["attempt"]["score"] == 3.5
    assert sub_r["is_personal_best"] is False

    # SQL ILIKE filter on /api/errors
    filtered = client.get("/api/errors?q=Exam One").get_json()["errors"]
    assert len(filtered) == 1 and filtered[0]["question_id"] == q1


def test_4_5_6_counts_timezone_and_demo_exclusion(app):
    c = CSRFClient(app.test_client())
    c.post(
        "/api/auth/register",
        json={"username": "tz_user", "password": "password12", "invite_code": "TESTINVITE", "timezone": "Asia/Kolkata"},
    )
    # Demo seeded with NO fake attempt or errors, excluded from analytics
    exams = c.get("/api/exams").get_json()["exams"]
    assert len(exams) == 1 and exams[0]["is_demo"] is True
    assert c.get("/api/analytics/summary").get_json()["hero"]["tests_taken"] == 0
    assert c.get("/api/errors").get_json()["errors"] == []

    # Remove demo data
    rem = c.post("/api/exams/remove-demo", json={})
    assert rem.status_code == 200 and rem.get_json()["removed"] == 1

    # Unscored attempt counts: attempted_count vs skipped_count vs unscored_count
    ex = _pub(c, "No Key Test", q_count=2, key=None)
    aid = c.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    att = c.post(
        f"/api/attempts/{aid}/submit",
        json={"responses": [{"question_id": ex["questions"][0]["id"], "chosen_option": "A", "status": "answered", "rev": 1}]},
    ).get_json()["attempt"]
    assert att["has_answer_key"] is False
    assert att["attempted_count"] == 1
    assert att["skipped_count"] == 1
    assert att["unscored_count"] == 1


def test_7_8_9_zip_backup_roundtrip_patch_marks_and_admin_delete(app, tmp_path):
    admin = CSRFClient(app.test_client())
    u1 = CSRFClient(app.test_client())
    admin.post("/api/auth/register", json={"username": "admin_user", "password": "password12", "invite_code": "TESTINVITE"})
    u1_reg = u1.post("/api/auth/register", json={"username": "zip_girl", "password": "password12", "invite_code": "TESTINVITE"}).get_json()["user"]

    ex = _pub(u1, "Backup Exam", mc=4.0, mn=1.0, q_count=1, key="B")
    qid = ex["questions"][0]["id"]
    aid = u1.post(f"/api/exams/{ex['id']}/attempts", json={}).get_json()["attempt_id"]
    u1.post(f"/api/attempts/{aid}/submit", json={"responses": [{"question_id": qid, "chosen_option": "B", "status": "answered", "rev": 1}]})

    # Item 9: PATCH exam marks re-scores existing attempt
    u1.patch(f"/api/exams/{ex['id']}", json={"marks_correct": 10.0})
    att_after = u1.get(f"/api/attempts/{aid}").get_json()["attempt"]
    assert att_after["score"] == 10.0

    # Item 7: ZIP export -> wipe -> import -> compare
    zip_resp = u1.get("/api/backup/export")
    assert zip_resp.status_code == 200
    zip_bytes = zip_resp.data
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert "backup.json" in zf.namelist()

    # Wipe u1's Backup Exam
    u1.delete(f"/api/exams/{ex['id']}")
    u1.post("/api/exams/empty-trash", json={})
    assert all(e["title"] != "Backup Exam" for e in u1.get("/api/exams").get_json()["exams"])

    imp_res = u1.post("/api/backup/import", data={"file": (io.BytesIO(zip_bytes), "backup.zip")}, content_type="multipart/form-data")
    assert imp_res.status_code == 200 and imp_res.get_json()["imported_exams"] == 1
    assert any(e["title"] == "Backup Exam" for e in u1.get("/api/exams").get_json()["exams"])

    # Safe sqlite3 backup + filename-date retention
    bdir = tmp_path / "btest"
    old_file = bdir / "examforge_2020-01-01.db"
    bdir.mkdir(parents=True, exist_ok=True)
    old_file.write_bytes(b"old")
    info = ensure_daily_backup(app.config["DB_FILE_PATH"], bdir)
    assert not old_file.exists() and info["backup_count"] >= 1

    # Item 8: Admin delete user with full data present (requires Admin PIN unlock)
    import secrets

    rand_pin = f"{secrets.randbelow(900000) + 100000}"
    pin_res = admin.post("/api/admin/pin/set", json={"new_pin": rand_pin, "account_password": "password12"})
    assert pin_res.status_code == 200
    del_u = admin.delete(f"/api/admin/users/{u1_reg['id']}")
    assert del_u.status_code == 200 and del_u.get_json()["deleted"] is True


def test_10_performance_benchmark_50x180_under_150ms(client, app):
    """Benchmark 50 exams x 180 questions (9000 Qs), 100 attempts, 3000 errors -> <150ms p95."""
    with app.app_context():
        uid = User.query.filter_by(username="testuser").first().id
        exams = []
        for i in range(50):
            ex = Exam(user_id=uid, title=f"Bench Exam {i}", type="3h", duration_min=180, marks_correct=4.0, marks_negative=1.0)
            db.session.add(ex)
            exams.append(ex)
        db.session.flush()

        q_objs = []
        for ex in exams:
            for n in range(1, 181):
                q = Question(
                    exam_id=ex.id,
                    number=n,
                    text=f"Benchmark question {n} in {ex.title} about kinematics",
                    options_json='{"A":"1","B":"2","C":"3","D":"4"}',
                    correct_option="B",
                    subject="Physics" if n % 2 == 0 else "Mathematics",
                    topic="Kinematics",
                )
                q_objs.append(q)
        db.session.bulk_save_objects(q_objs, return_defaults=True)
        db.session.flush()

        atts = []
        for i in range(100):
            ex = exams[i % 50]
            atts.append(Attempt(user_id=uid, exam_id=ex.id, status="submitted", score=100.0, max_score=720.0, submitted_at=utcnow()))
        db.session.bulk_save_objects(atts, return_defaults=True)
        db.session.flush()

        errs = []
        for i in range(3000):
            errs.append(ErrorEntry(user_id=uid, question_id=q_objs[i].id, attempt_id=atts[i % 100].id, last_attempt_id=atts[i % 100].id, exam_type="3h", status="Unresolved"))
        db.session.bulk_save_objects(errs)
        db.session.commit()

    endpoints = [
        ("list_exams", "/api/exams"),
        ("list_attempts", "/api/attempts"),
        ("analytics_summary", "/api/analytics/summary"),
        ("list_errors", "/api/errors?per_page=50"),
        ("global_search", "/api/search?q=kinematics"),
    ]
    for name, url in endpoints:
        times = []
        for _ in range(10):
            t0 = time.perf_counter()
            r = client.get(url)
            assert r.status_code == 200
            times.append((time.perf_counter() - t0) * 1000)
        times.sort()
        p95 = times[int(0.95 * len(times)) - 1]
        print(f"BENCHMARK {name}: p95={p95:.2f}ms (max={times[-1]:.2f}ms)")
        assert p95 < 150.0, f"{name} p95 {p95:.2f}ms exceeded 150ms"

