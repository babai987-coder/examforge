"""Part 2 Tests: My Arena Migration, API, Caps, Timers, Routines, Outbox Sync & Strict Owner-Only Privacy."""

from __future__ import annotations

import io
import os
import sqlite3
import subprocess
import sys
import zipfile
from datetime import timedelta
from pathlib import Path

from conftest import CSRFClient
from models import (
    ArenaTask,
    ArenaTimeLog,
    Attempt,
    ErrorEntry,
    Exam,
    Question,
    User,
    db,
    utcnow,
)
from services.admin_pin import hash_pin, set_stored_pin_hash
from services.arena import MAX_TIMER_SEC, get_active_timer


ROOT = Path(__file__).resolve().parent.parent


def _reg_user(app, username: str, password: str = "Pass12345!", is_admin: bool = False, tz: str = "UTC") -> tuple[int, CSRFClient]:
    with app.app_context():
        u = User(username=username, is_admin=is_admin, active=True, onboarding_done=True, timezone=tz)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        uid = u.id
    c = CSRFClient(app.test_client())
    r = c.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200
    return uid, c


def test_alembic_migration_e9b4f18a2c03_upgrade_downgrade(tmp_path):
    """Migration e9b4f18a2c03 upgrades from d7e1a92c4f01 cleanly, preserves existing data, and downgrades cleanly."""
    db_file = tmp_path / "mig_arena.db"
    env = dict(os.environ)
    env["SECRET_KEY"] = "test-mig-secret-123456"
    env["DATABASE_URL"] = f"sqlite:///{db_file}"
    env["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file}"

    up1 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "d7e1a92c4f01"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    assert up1.returncode == 0, up1.stdout + up1.stderr

    conn = sqlite3.connect(str(db_file))
    conn.execute(
        "INSERT INTO users (username, password_hash, is_admin, active, storage_bytes, onboarding_done, must_change_password, timezone, created_at) "
        "VALUES ('mig_user', 'hash', 0, 1, 0, 1, 0, 'Asia/Kolkata', '2026-01-01 00:00:00')"
    )
    conn.commit()
    conn.close()

    up2 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "e9b4f18a2c03"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    assert up2.returncode == 0, up2.stdout + up2.stderr

    conn = sqlite3.connect(str(db_file))
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    for tbl in (
        "arena_subjects",
        "arena_topics",
        "arena_routines",
        "arena_tasks",
        "arena_time_logs",
        "arena_goals",
        "arena_milestones",
        "arena_affirmations",
        "arena_affirmation_logs",
        "arena_vision_items",
        "arena_daily_notes",
        "arena_achievements",
    ):
        assert tbl in tables
    row = conn.execute("SELECT username, timezone FROM users WHERE username='mig_user'").fetchone()
    assert row == ("mig_user", "Asia/Kolkata")
    conn.close()

    dn = subprocess.run(
        [sys.executable, "-m", "flask", "db", "downgrade", "d7e1a92c4f01"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    assert dn.returncode == 0, dn.stdout + dn.stderr

    up3 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "e9b4f18a2c03"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    assert up3.returncode == 0, up3.stdout + up3.stderr


def test_arena_tasks_routines_smart_parser_timer_4h_cap_and_timezone(app):
    """Verify routine materialization idempotency, smart parser, carry-over, 4h timer cap, and TZ boundaries."""
    uid, c = _reg_user(app, "arena_owner", tz="Asia/Kolkata")

    # Create subject
    s_resp = c.post("/api/arena/subjects", json={"name": "Physics", "color": "#2563eb"})
    assert s_resp.status_code == 201
    sid = s_resp.get_json()["subject"]["id"]

    # Create topic
    t_resp = c.post("/api/arena/topics", json={"subject_id": sid, "name": "Optics", "confidence": 4, "status": "in_progress"})
    assert t_resp.status_code == 201
    tid = t_resp.get_json()["topic"]["id"]

    # Create daily routine
    r_resp = c.post("/api/arena/routines", json={"title": "Revise flashcards", "subject_id": sid, "recurrence": "daily", "est_minutes": 25})
    assert r_resp.status_code == 201
    rid = r_resp.get_json()["routine"]["id"]

    # Repeated GET /api/arena/today materializes routine exactly once for that date
    d1 = c.get("/api/arena/today?date=2026-12-07")
    d2 = c.get("/api/arena/today?date=2026-12-07")
    assert d1.status_code == 200 and d2.status_code == 200
    assert len([t for t in d2.get_json()["tasks"] if t["routine_id"] == rid]) == 1

    # Smart-parsed task creation
    q_resp = c.post("/api/arena/tasks", json={"title": "Solve wave optics PYQs #Physics 45m !high", "date": "2026-12-07"})
    assert q_resp.status_code == 201
    tk = q_resp.get_json()["task"]
    assert tk["subject_id"] == sid
    assert tk["est_minutes"] == 45
    assert tk["priority"] == 1
    assert "45m" not in tk["title"] and "!high" not in tk["title"]

    # Reorder & carry over yesterday's unfinished task
    y_resp = c.post("/api/arena/tasks", json={"title": "Unfinished yesterday", "date": "2026-12-06"})
    assert y_resp.status_code == 201
    co = c.post("/api/arena/tasks/carry-over", json={"from_date": "2026-12-06", "to_date": "2026-12-07"})
    assert co.status_code == 200
    assert co.get_json()["moved_count"] == 1
    assert co.get_json()["tasks"][0]["carry_over_count"] == 1

    # Timer start/stop + single active timer + 4h cap enforcement
    st1 = c.post("/api/arena/timer/start", json={"task_id": tk["id"], "topic_id": tid})
    assert st1.status_code == 201
    st2 = c.post("/api/arena/timer/start", json={"task_id": tk["id"]})
    assert st2.status_code == 201
    with app.app_context():
        assert ArenaTimeLog.query.filter_by(user_id=uid, active=True).count() == 1
        # Simulate stale running timer > 6 hours -> auto-caps at MAX_TIMER_SEC (4h)
        active_row = ArenaTimeLog.query.filter_by(user_id=uid, active=True).first()
        active_row.started_at = utcnow() - timedelta(hours=6)
        db.session.commit()
        assert get_active_timer(uid) is None
        refreshed = db.session.get(ArenaTimeLog, active_row.id)
        assert refreshed.active is False
        assert refreshed.duration_sec == MAX_TIMER_SEC

    # Caps enforced on manual timelog (> 240 min rejected)
    bad_tl = c.post("/api/arena/timelogs", json={"minutes": 300, "subject_id": sid})
    assert bad_tl.status_code == 400


def test_arena_import_from_tests_goals_affirmations_notes_analytics_and_sync(app):
    """Verify importing subjects/topics from tests, goals/milestones, affirmations, notes, analytics ETag & outbox sync."""
    uid, c = _reg_user(app, "arena_scholar")

    # Seed user's own exam + error entry
    with app.app_context():
        ex = Exam(user_id=uid, title="ML Quiz", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q = Question(
            exam_id=ex.id,
            number=1,
            text="Define Backprop",
            options_json='{"A":"Grad","B":"Loss"}',
            correct_option="A",
            subject="Deep Learning",
            topic="Backprop",
            topic_path="Deep Learning / Optimization / Backprop",
        )
        db.session.add(q)
        db.session.flush()
        att = Attempt(user_id=uid, exam_id=ex.id, status="submitted", score=0.0, max_score=4.0)
        db.session.add(att)
        db.session.flush()
        err = ErrorEntry(user_id=uid, question_id=q.id, attempt_id=att.id, status="Unresolved")
        db.session.add(err)
        db.session.commit()
        eid = err.id

    imp = c.post("/api/arena/subjects/import-from-tests", json={})
    assert imp.status_code == 200
    assert imp.get_json()["added_subjects"] >= 1
    assert imp.get_json()["added_topics"] >= 1

    # Goal + Milestone + Affirmation repeat + Daily Note with error link
    g_resp = c.post(
        "/api/arena/goals",
        json={"title": "Score 90%+", "why": "Top rank", "target_value": 100, "milestones": ["Finish syllabus"]},
    )
    assert g_resp.status_code == 201
    goal = g_resp.get_json()["goal"]
    ms_id = goal["milestones"][0]["id"]
    assert c.patch(f"/api/arena/milestones/{ms_id}", json={"done": True}).get_json()["milestone"]["done"] is True

    aff_resp = c.post("/api/arena/affirmations", json={"text": "Calm focus under pressure.", "pinned": True})
    assert aff_resp.status_code == 201
    aid = aff_resp.get_json()["affirmation"]["id"]
    rep1 = c.post(f"/api/arena/affirmations/{aid}/repeat", json={})
    rep2 = c.post(f"/api/arena/affirmations/{aid}/repeat", json={})
    assert rep1.status_code == 200 and rep2.get_json()["affirmation"]["today_count"] == 2

    nt_resp = c.post(
        "/api/arena/notes",
        json={"title": "Day 1", "content_md": "Reviewed **backprop** cleanly.", "mood": 4, "energy": 5, "tags": ["dl"], "linked_error_ids": [eid]},
    )
    assert nt_resp.status_code == 201

    # Offline outbox sync replay
    sync_r = c.post(
        "/api/arena/sync",
        json={
            "ops": [
                {"op_id": "op1", "kind": "task_create", "payload": {"title": "Synced offline task", "status": "done"}},
                {"op_id": "op2", "kind": "timelog_create", "payload": {"minutes": 30, "source": "pomodoro"}},
                {"op_id": "op3", "kind": "affirmation_repeat", "target_id": aid, "payload": {}},
            ]
        },
    )
    assert sync_r.status_code == 200
    assert sync_r.get_json()["applied"] == ["op1", "op2", "op3"]

    # Analytics ETag + 304 + achievements + bootstrap summary
    an1 = c.get("/api/arena/analytics?days=30")
    assert an1.status_code == 200
    an_data = an1.get_json()
    assert an_data["kpis"]["tasks_done"] >= 1
    assert any(a["code"] == "first_task" for a in an_data["achievements"])
    etag = an1.headers.get("ETag")
    assert etag
    an2 = c.get("/api/arena/analytics?days=30", headers={"If-None-Match": etag})
    assert an2.status_code == 304

    boot = c.get("/api/bootstrap").get_json()["arena"]
    assert boot["today_done"] >= 1 and boot["streak"] >= 1


def test_arena_strict_owner_only_privacy_and_zero_admin_exposure(app, caplog):
    """PRIVACY: Another user or admin gets 403/404 on Arena IDs; Admin APIs/exports/backups/logs NEVER leak Arena data."""
    secret_phrase = "MY_PRIVATE_ARENA_SECRET_999"
    uid1, u1 = _reg_user(app, "priv_student1")
    uid2, u2 = _reg_user(app, "priv_student2")
    _admin_id, adm = _reg_user(app, "priv_admin", is_admin=True)

    with app.app_context():
        set_stored_pin_hash(hash_pin("849271"))

    # Unlock admin PIN for admin client
    assert adm.post("/api/admin/pin/unlock", json={"pin": "849271"}).status_code == 200

    # Student 1 creates private Arena records containing secret_phrase
    subj = u1.post("/api/arena/subjects", json={"name": "Secret Subject"}).get_json()["subject"]
    topic = u1.post("/api/arena/topics", json={"subject_id": subj["id"], "name": secret_phrase}).get_json()["topic"]
    task = u1.post("/api/arena/tasks", json={"title": secret_phrase, "notes": secret_phrase}).get_json()["task"]
    goal = u1.post("/api/arena/goals", json={"title": secret_phrase, "why": secret_phrase}).get_json()["goal"]
    aff = u1.post("/api/arena/affirmations", json={"text": secret_phrase}).get_json()["affirmation"]
    vis = u1.post("/api/arena/vision", json={"title": secret_phrase, "caption": secret_phrase}).get_json()["item"]
    note = u1.post("/api/arena/notes", json={"title": secret_phrase, "content_md": secret_phrase}).get_json()["note"]
    tl = u1.post("/api/arena/timelogs", json={"minutes": 15, "note": secret_phrase}).get_json()["log"]

    # Both Student 2 AND Admin must get 403/404 when touching Student 1's resources
    for other_client in (u2, adm):
        assert other_client.patch(f"/api/arena/subjects/{subj['id']}", json={"name": "hack"}).status_code in {403, 404}
        assert other_client.delete(f"/api/arena/subjects/{subj['id']}").status_code in {403, 404}
        assert other_client.patch(f"/api/arena/topics/{topic['id']}", json={"name": "hack"}).status_code in {403, 404}
        assert other_client.patch(f"/api/arena/tasks/{task['id']}", json={"status": "done"}).status_code in {403, 404}
        assert other_client.delete(f"/api/arena/tasks/{task['id']}").status_code in {403, 404}
        assert other_client.patch(f"/api/arena/goals/{goal['id']}", json={"title": "hack"}).status_code in {403, 404}
        assert other_client.post(f"/api/arena/affirmations/{aff['id']}/repeat", json={}).status_code in {403, 404}
        assert other_client.patch(f"/api/arena/vision/{vis['id']}", json={"title": "hack"}).status_code in {403, 404}
        assert other_client.patch(f"/api/arena/notes/{note['id']}", json={"content_md": "hack"}).status_code in {403, 404}
        assert other_client.delete(f"/api/arena/timelogs/{tl['id']}").status_code in {403, 404}
        # Cannot inject via sync batch or topic FK
        assert other_client.post("/api/arena/topics", json={"subject_id": subj["id"], "name": "steal"}).status_code in {403, 404}
        sync_bad = other_client.post(
            "/api/arena/sync",
            json={"ops": [{"op_id": "x1", "kind": "task_patch", "target_id": task["id"], "payload": {"status": "done"}}]},
        )
        assert sync_bad.status_code == 200
        assert sync_bad.get_json()["applied"] == []
        assert len(sync_bad.get_json()["errors"]) == 1

        # Own GETs show zero items from Student 1
        assert secret_phrase not in str(other_client.get("/api/arena/today").get_json())
        assert secret_phrase not in str(other_client.get("/api/arena/notes").get_json())
        assert secret_phrase not in str(other_client.get("/api/arena/goals").get_json())
        assert secret_phrase not in str(other_client.get("/api/arena/export").get_json())

    # Admin APIs, CSV exports, SQLite download, Full ZIP backup & Logs NEVER contain Arena data
    for admin_ep in (
        "/api/admin/users",
        "/api/admin/users/overview",
        f"/api/admin/users/{uid1}/detail",
        "/api/admin/users/export.csv",
        "/api/admin/security-log",
    ):
        resp = adm.get(admin_ep)
        assert resp.status_code == 200
        body_txt = resp.get_data(as_text=True)
        assert secret_phrase not in body_txt
        assert "arena_" not in body_txt.lower()

    # Admin SQLite snapshot download strips all arena_* rows
    db_dl = adm.get("/api/admin/backup")
    assert db_dl.status_code == 200
    assert secret_phrase.encode("utf-8") not in db_dl.data

    # Admin Full Backup ZIP strips all arena_* rows
    full_dl = adm.get("/api/admin/backup/full")
    assert full_dl.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(full_dl.data))
    for name in zf.namelist():
        assert secret_phrase.encode("utf-8") not in zf.read(name)

    # Zero secret leaks in application logs
    assert secret_phrase not in caplog.text

    # Deleting Student 1 from Admin cascades Arena tables cleanly without FK failure
    del_r = adm.delete(f"/api/admin/users/{uid1}")
    assert del_r.status_code == 200
    with app.app_context():
        assert ArenaTask.query.filter_by(user_id=uid1).count() == 0
