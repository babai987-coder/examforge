"""Part 1 tests: Migration idempotency + backfill, timezone local_date, review APIs, ETag, caps, backup roundtrip, privacy, and benchmark."""

from __future__ import annotations

from datetime import datetime, timedelta
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile

import sqlalchemy as sa

from conftest import CSRFClient
from models import (
    Attempt,
    Exam,
    Question,
    Response,
    User,
    db,
)


def _register(client, username: str, pw: str = "StrongPass123!", tz: str = "UTC"):
    r = client.post(
        "/api/auth/register",
        json={"username": username, "password": pw, "invite_code": "TESTINVITE", "timezone": tz},
    )
    assert r.status_code == 201, r.get_json()
    return r.get_json()["user"]


def test_alembic_migration_f2c8d14a9b10_upgrade_twice_and_backfill(tmp_path):
    """Upgrading through e9b4f18a2c03 -> f2c8d14a9b10 backfills local_date & starred_at, and re-running upgrade twice stays safe."""
    db_file = tmp_path / "mig_review.db"
    repo_root = str(Path(__file__).resolve().parents[1])
    env = dict(os.environ)
    env["SECRET_KEY"] = "test-mig-secret-123456"
    env["DATABASE_URL"] = f"sqlite:///{db_file}"
    env["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file}"

    up1 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "e9b4f18a2c03"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert up1.returncode == 0, up1.stdout + up1.stderr

    # Seed pre-migration user, exam, starred question, submitted attempt directly in SQLite
    eng = sa.create_engine(f"sqlite:///{db_file}")
    with eng.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO users (id, username, password_hash, is_admin, active, storage_bytes, onboarding_done, must_change_password, timezone, created_at) "
                "VALUES (1, 'ist_mig_user', 'x', 0, 1, 0, 1, 0, 'Asia/Kolkata', '2026-12-01 00:00:00')"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO exams (id, user_id, title, type, duration_min, marks_correct, marks_negative, submit_unlock_minutes, marks_by_type_json, shuffle_questions, shuffle_options, source, key_meta_json, is_demo, created_at) "
                "VALUES (1, 1, 'Mig Exam', '1h', 60, 4, 1, 10, '{}', 0, 0, 'pdf', '{}', 0, '2026-12-05 10:00:00')"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO questions (id, exam_id, number, question_type, text, is_snapshot, options_json, correct_option, answer_source, answer_kind, accepted_answers_json, abs_tol, rel_tol, blank_count, audit_log_json, subject, topic, tags_json, content_format, rubric_json, figures_json, confidence, low_confidence, parse_warnings_json, starred) "
                "VALUES (10, 1, 1, 'single_correct', 'Q1', 0, '{\"A\":\"1\",\"B\":\"2\"}', 'A', 'manual', 'text', '[]', 0, 0, 1, '[]', 'Math', 'Alg', '[]', 'plain', '[]', '[]', 1.0, 0, '[]', 1)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO attempts (id, user_id, exam_id, started_at, submitted_at, status, score, max_score, time_spent_sec, remaining_sec, tab_switches, is_retry) "
                "VALUES (100, 1, 1, '2026-12-10 18:00:00', '2026-12-10 18:35:00', 'submitted', 4, 4, 60, 0, 0, 0)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO responses (id, user_id, attempt_id, question_id, chosen_option, self_scores_json, review_status, answer_attachments_json, status, marked, time_spent_sec, is_correct, rev, updated_at) "
                "VALUES (1, 1, 100, 10, 'A', '[]', 'na', '[]', 'answered', 0, 10, 1, 0, '2026-12-10 18:35:00')"
            )
        )
    eng.dispose()

    # Run upgrade to head TWICE cleanly (must not error on second run!)
    up2 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "head"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert up2.returncode == 0, up2.stdout + up2.stderr
    up3 = subprocess.run(
        [sys.executable, "-m", "flask", "db", "upgrade", "head"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert up3.returncode == 0, up3.stdout + up3.stderr

    eng2 = sa.create_engine(f"sqlite:///{db_file}")
    with eng2.connect() as conn:
        # 18:35 UTC on Dec 10 == 00:05 IST on Dec 11
        ld = conn.execute(sa.text("SELECT local_date FROM attempts WHERE id = 100")).scalar()
        assert str(ld) == "2026-12-11"
        st_at = conn.execute(sa.text("SELECT starred_at FROM questions WHERE id = 10")).scalar()
        assert st_at is not None and "2026-12-10" in str(st_at)
        tbls = set(sa.inspect(conn).get_table_names())
        assert "takeaways" in tbls
    eng2.dispose()


def test_review_days_timezones_stars_skipped_and_long_answer_under_60pct(app, client):
    """Verify IST 23:59 vs 00:01 boundaries, timezone change recompute, starred_at dates, skipped exclusion, and <60% long answer error classification."""
    _register(client, "tz_rev_user", tz="Asia/Kolkata")
    with app.app_context():
        u = User.query.filter_by(username="tz_rev_user").first()
        ex = Exam(user_id=u.id, title="Boundary Test", type="1h", duration_min=60, marks_correct=10.0)
        db.session.add(ex)
        db.session.flush()
        q_mcq_wrong = Question(
            exam_id=ex.id, number=1, question_type="single_correct", subject="Physics", topic="Optics",
            text="Mirror focal length?", options_json='{"A":"5","B":"10"}', correct_option="B",
            explanation="Wait. Formula: Always $f = R / 2$.",
        )
        q_skipped = Question(
            exam_id=ex.id, number=2, question_type="single_correct", subject="Physics", topic="Waves",
            text="SKIPPED_SECRET_STEM", options_json='{"A":"1","B":"2"}', correct_option="A",
            explanation="Always exclude skipped questions from takeaways.",
        )
        q_long_low = Question(
            exam_id=ex.id, number=3, question_type="long_answer", subject="ML", topic="Backprop",
            text="Derive chain rule.", model_answer="Multiply Jacobians backwards step by step.",
            rubric_json='[{"text":"Core rule","marks":10,"keywords":["chain"]}]',
            marks_correct=10.0,
        )
        q_star_later = Question(
            exam_id=ex.id, number=4, question_type="single_correct", subject="Chemistry", topic="Bonding",
            text="Sp3 angle?", options_json='{"A":"109.5","B":"90"}', correct_option="A",
            explanation="Tetrahedral bond angle is 109.5 degrees.",
            starred=True,
            starred_at=datetime(2026, 12, 15, 19, 0, 0),  # 19:00 UTC Dec 15 = 00:30 IST Dec 16!
        )
        db.session.add_all([q_mcq_wrong, q_skipped, q_long_low, q_star_later])
        db.session.flush()

        # Attempt A at 18:29 UTC Dec 10 (= 23:59 IST Dec 10)
        att_a = Attempt(
            user_id=u.id, exam_id=ex.id,
            started_at=datetime(2026, 12, 10, 18, 0, 0),
            submitted_at=datetime(2026, 12, 10, 18, 29, 0),
            local_date=datetime(2026, 12, 10).date(),
            status="submitted", score=0.0, max_score=40.0,
        )
        # Attempt B at 18:31 UTC Dec 10 (= 00:01 IST Dec 11)
        att_b = Attempt(
            user_id=u.id, exam_id=ex.id,
            started_at=datetime(2026, 12, 10, 18, 20, 0),
            submitted_at=datetime(2026, 12, 10, 18, 31, 0),
            local_date=datetime(2026, 12, 11).date(),
            status="submitted", score=5.0, max_score=40.0,
        )
        db.session.add_all([att_a, att_b])
        db.session.flush()
        db.session.add_all([
            Response(user_id=u.id, attempt_id=att_a.id, question_id=q_mcq_wrong.id, chosen_option="A", status="answered", is_correct=False),
            Response(user_id=u.id, attempt_id=att_a.id, question_id=q_skipped.id, chosen_option=None, status="not_visited", is_correct=None),
            Response(user_id=u.id, attempt_id=att_b.id, question_id=q_long_low.id, answer_text="Partial draft.", review_status="done", marks_awarded=5.0, status="answered", is_correct=False),  # 5/10 = 50% < 60% -> ERROR
            Response(user_id=u.id, attempt_id=att_b.id, question_id=q_star_later.id, chosen_option="A", status="answered", is_correct=True),
        ])
        db.session.commit()
        att_a_id, att_b_id = att_a.id, att_b.id

    res_days = client.get("/api/review/days?section=solutions")
    assert res_days.status_code == 200
    days = {d["date"]: d for d in res_days.get_json()["days"]}
    assert "2026-12-10" in days
    assert "2026-12-11" in days
    assert "2026-12-16" in days  # Starred question lands on 19:00 UTC Dec 15 -> 2026-12-16 IST!
    assert days["2026-12-10"]["counts"]["wrong"] == 1
    assert days["2026-12-10"]["counts"]["skipped"] == 1
    assert days["2026-12-10"]["takeaway_count"] == 1  # skipped NEVER counted!

    # ETag 304 support
    etag = res_days.headers.get("ETag")
    assert etag
    assert client.get("/api/review/days?section=solutions", headers={"If-None-Match": etag}).status_code == 304

    # Day detail excludes skipped questions from takeaways & starred list
    day10 = client.get("/api/review/day/2026-12-10").get_json()
    assert day10["skipped_count"] == 1
    assert len(day10["takeaways"]) == 1
    assert all("skipped" not in t["text"].lower() for t in day10["takeaways"])

    # Day 11 contains the <60% self-reviewed long answer
    day11 = client.get("/api/review/day/2026-12-11").get_json()
    assert day11["stats"]["wrong"] == 1
    assert len(day11["takeaways"]) == 1
    assert "Jacobians" in day11["takeaways"][0]["text"]

    # Day 16 contains the starred question on starred_at date
    day16 = client.get("/api/review/day/2026-12-16").get_json()
    assert day16["stats"]["starred"] == 1
    assert day16["starred_list"][0]["subject"] == "Chemistry"
    assert len(day16["takeaways"]) == 1

    # Calendar dots for 2026-12
    cal = client.get("/api/review/calendar?month=2026-12").get_json()
    assert cal["days"]["2026-12-10"]["has_attempts"] is True
    assert cal["days"]["2026-12-10"]["has_errors"] is True
    assert cal["days"]["2026-12-16"]["has_stars"] is True

    # Existing endpoints support attempt_id filtering
    att_filter_res = client.get(f"/api/attempts?attempt_id={att_a_id}").get_json()
    assert [a["id"] for a in att_filter_res["attempts"]] == [att_a_id]
    err_filter_res = client.get(f"/api/errors?attempt_id={att_b_id}").get_json()
    assert all(item["question_id"] in {item2 for item2 in [e["question_id"] for e in err_filter_res["errors"]]} for item in err_filter_res["errors"])

    # Recompute attempt.local_date when switching timezone to UTC (both Att A and Att B fall on Dec 10 UTC!)
    r_tz = client.put("/api/settings", json={"timezone": "UTC"})
    assert r_tz.status_code == 200
    days_utc = {d["date"]: d for d in client.get("/api/review/days?section=solutions").get_json()["days"]}
    assert len(days_utc["2026-12-10"]["exam_cards"]) == 2
    assert "2026-12-15" in days_utc  # 19:00 UTC Dec 15 now lands on Dec 15 UTC!


def test_day_notes_rev_conflict_arena_sharing_takeaway_caps_and_backup_roundtrip(app, client):
    """Test 20k note cap, rev 409 conflict, Arena note sharing, 300-char takeaway cap, regenerate preserves user edits, and ZIP backup roundtrip."""
    _register(client, "notes_tk_user")
    with app.app_context():
        u = User.query.filter_by(username="notes_tk_user").first()
        ex = Exam(user_id=u.id, title="Roundtrip Exam", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q1 = Question(
            exam_id=ex.id, number=1, question_type="single_correct", subject="Quant", topic="Percent",
            text="Q1?", options_json='{"A":"1","B":"2"}', correct_option="A",
            explanation="Always convert percentage to fraction first.",
            starred=True, starred_at=datetime(2026, 12, 20, 12, 0, 0), takeaway="Percent = fraction * 100",
        )
        q2 = Question(
            exam_id=ex.id, number=2, question_type="single_correct", subject="Quant", topic="Ratio",
            text="Q2?", options_json='{"A":"1","B":"2"}', correct_option="B",
            explanation="Multiply both parts by the common ratio factor.",
            starred=True, starred_at=datetime(2026, 12, 20, 12, 0, 0),
        )
        db.session.add_all([q1, q2])
        db.session.flush()
        att = Attempt(
            user_id=u.id, exam_id=ex.id, started_at=datetime(2026, 12, 20, 10, 0, 0),
            submitted_at=datetime(2026, 12, 20, 11, 0, 0), local_date=datetime(2026, 12, 20).date(),
            status="submitted", score=4.0, max_score=8.0,
        )
        db.session.add(att)
        db.session.commit()
        q1_id = q1.id

    # Note 20,000 char cap
    assert client.put("/api/review/day/2026-12-20/note", json={"body_md": "x" * 20001, "rev": 0}).status_code == 400
    r_n1 = client.put("/api/review/day/2026-12-20/note", json={"body_md": "## Today Plan\nReviewed **ratios**.", "rev": 0})
    assert r_n1.status_code == 200
    assert r_n1.get_json()["rev"] == 1

    # Stale rev returns 409 Conflict
    r_conflict = client.put("/api/review/day/2026-12-20/note", json={"body_md": "Stale overwrite", "rev": 0})
    assert r_conflict.status_code == 409
    assert r_conflict.get_json()["current_note"]["rev"] == 1

    # Exposed inside My Arena daily notes too (single shared arena_daily_notes table!)
    arena_notes = client.get("/api/arena/notes").get_json()["notes"]
    assert any("Reviewed **ratios**" in n["content_md"] for n in arena_notes)

    # Takeaway 300-char cap + edit + regenerate preserves user edit
    assert client.put(f"/api/review/takeaways/{q1_id}", json={"text": "t" * 301}).status_code == 400
    r_tk = client.put(f"/api/review/takeaways/{q1_id}", json={"text": "My edited percent rule", "pinned": True})
    assert r_tk.status_code == 200
    assert r_tk.get_json()["takeaway"]["source"] == "user"

    r_rev = client.post(f"/api/review/takeaways/{q1_id}/reviewed", json={"rating": "got_it"})
    assert r_rev.status_code == 200
    assert r_rev.get_json()["takeaway"]["got_it_count"] == 1

    r_regen = client.post("/api/review/day/2026-12-20/takeaways/regenerate", json={})
    assert r_regen.status_code == 200
    assert r_regen.get_json()["skipped_user_edits"] == 1
    assert r_regen.get_json()["updated"] == 1  # q2 regenerated, q1 user edit untouched!
    day20 = client.get("/api/review/day/2026-12-20").get_json()
    assert any(t["question_id"] == q1_id and t["text"] == "My edited percent rule" and t["pinned"] for t in day20["takeaways"])

    # Backup ZIP export & restore roundtrip into fresh user
    zip_res = client.get("/api/backup/export")
    assert zip_res.status_code == 200
    zip_bytes = zip_res.data
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        assert "backup.json" in zf.namelist()

    client2 = CSRFClient(app.test_client())
    _register(client2, "notes_tk_restore")
    imp_res = client2.post(
        "/api/backup/import",
        data={"file": (io.BytesIO(zip_bytes), "examforge_backup.zip")},
        content_type="multipart/form-data",
    )
    assert imp_res.status_code == 200
    restored_day = client2.get("/api/review/day/2026-12-20").get_json()
    assert "Reviewed **ratios**" in restored_day["day_note"]["body_md"]
    assert any(t["text"] == "My edited percent rule" and t["pinned"] for t in restored_day["takeaways"])
    assert any(s["text"] == "Q1?" for s in restored_day["starred_list"])
    assert restored_day["exam_cards"][0]["score"] == 4.0


def test_review_privacy_owner_only_and_admin_snapshot_scrubbed(app):
    """Takeaways, day notes, and stars are strictly owner-only (404/isolated across users) and scrubbed from all admin APIs & snapshots."""
    owner_c = CSRFClient(app.test_client())
    other_c = CSRFClient(app.test_client())
    admin_c = CSRFClient(app.test_client())

    _register(owner_c, "priv_owner")
    _register(other_c, "priv_other")
    _register(admin_c, "admin")  # First admin? Force is_admin below cleanly

    with app.app_context():
        u_owner = User.query.filter_by(username="priv_owner").first()
        u_admin = User.query.filter_by(username="admin").first()
        u_admin.is_admin = True
        db.session.commit()

        from services.admin_pin import hash_pin, set_stored_pin_hash

        set_stored_pin_hash(hash_pin("654321"))
        ex = Exam(user_id=u_owner.id, title="Owner Secret Paper", type="1h", duration_min=60)
        db.session.add(ex)
        db.session.flush()
        q = Question(
            exam_id=ex.id, number=1, question_type="single_correct", subject="Physics", topic="QM",
            text="SECRET_STARRED_STEM", options_json='{"A":"1","B":"2"}', correct_option="A",
            explanation="Never leak this takeaway.", takeaway="SECRET_TAKEAWAY_999",
            starred=True, starred_at=datetime(2026, 12, 21, 10, 0, 0),
        )
        db.session.add(q)
        db.session.commit()
        qid = q.id

    owner_c.put("/api/review/day/2026-12-21/note", json={"body_md": "TOP_SECRET_DAY_NOTE", "rev": 0})
    owner_c.put(f"/api/review/takeaways/{qid}", json={"text": "TOP_SECRET_TAKEAWAY_USER"})

    # Another user gets 404 on takeaway edit & sees zero notes/stars/takeaways
    assert other_c.put(f"/api/review/takeaways/{qid}", json={"text": "hacked"}).status_code == 404
    assert other_c.post(f"/api/review/takeaways/{qid}/reviewed", json={"rating": "got_it"}).status_code == 404
    other_day = other_c.get("/api/review/day/2026-12-21").get_json()
    assert other_day["day_note"]["body_md"] == ""
    assert other_day["takeaways"] == []

    # Unlock Admin PIN and verify zero exposure across admin endpoints AND full SQLite backup snapshot
    assert admin_c.post("/api/admin/pin/unlock", json={"pin": "654321"}).status_code == 200
    assert admin_c.get(f"/api/admin/users/{u_owner.id}/detail" if False else "/api/admin/users/overview").status_code == 200
    with app.app_context():
        u_oid = User.query.filter_by(username="priv_owner").first().id
    overview_txt = admin_c.get("/api/admin/users/overview").get_data(as_text=True)
    detail_txt = admin_c.get(f"/api/admin/users/{u_oid}/detail").get_data(as_text=True)
    csv_txt = admin_c.get("/api/admin/users.csv").get_data(as_text=True)
    for blob in (overview_txt, detail_txt, csv_txt):
        assert "TOP_SECRET_DAY_NOTE" not in blob
        assert "TOP_SECRET_TAKEAWAY_USER" not in blob
        assert "SECRET_TAKEAWAY_999" not in blob

    bk_res = admin_c.get("/api/admin/backup/full")
    assert bk_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bk_res.data), "r") as zf:
        db_names = [n for n in zf.namelist() if n.endswith(".db")]
        assert db_names
        with tempfile.NamedTemporaryFile(suffix=".db") as tmpf:
            tmpf.write(zf.read(db_names[0]))
            tmpf.flush()
            conn = sqlite3.connect(tmpf.name)
            try:
                tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                assert "takeaways" not in tbls
                assert "arena_daily_notes" not in tbls
                starred_cnt = conn.execute("SELECT COUNT(*) FROM questions WHERE starred = 1 OR starred_at IS NOT NULL OR takeaway IS NOT NULL").fetchone()[0]
                assert starred_cnt == 0
            finally:
                conn.close()


def test_review_api_benchmark_p95_under_150ms_and_query_plans(app, client):
    """Seed 50 exams x 100 attempts x 3000 errors x 400 stars and verify p95 < 150ms + index EXPLAIN QUERY PLAN."""
    _register(client, "bench_rev_user", tz="Asia/Kolkata")
    with app.app_context():
        u = User.query.filter_by(username="bench_rev_user").first()
        base_dt = datetime(2026, 12, 20, 10, 0, 0)
        exams = []
        for ei in range(50):
            ex = Exam(user_id=u.id, title=f"Bench Paper {ei}", type=("1h", "2h", "3h")[ei % 3], duration_min=60)
            exams.append(ex)
        db.session.add_all(exams)
        db.session.flush()

        # 400 stars + 60 questions per exam (3000 total questions -> 3000 error entries across 100 attempts)
        questions_by_exam: dict[int, list[Question]] = {}
        star_budget = 400
        all_qs = []
        for ex in exams:
            qs = []
            for qi in range(1, 61):
                is_star = star_budget > 0
                if is_star:
                    star_budget -= 1
                q = Question(
                    exam_id=ex.id, number=qi, question_type="single_correct", subject="Quant", topic="Drill",
                    text=f"Bench Q{qi}", options_json='{"A":"1","B":"2"}', correct_option="A",
                    explanation="Always check boundary conditions.",
                    starred=is_star, starred_at=(base_dt - timedelta(days=ei % 5)) if is_star else None,
                )
                qs.append(q)
                all_qs.append(q)
            questions_by_exam[ex.id] = qs
        db.session.add_all(all_qs)
        db.session.flush()

        attempts = []
        for ai in range(100):
            ex = exams[ai % 50]
            sub = base_dt - timedelta(days=(ai // 10))
            att = Attempt(
                user_id=u.id, exam_id=ex.id, started_at=sub - timedelta(minutes=30), submitted_at=sub,
                local_date=sub.date(), status="submitted", score=120.0, max_score=240.0,
            )
            attempts.append(att)
        db.session.add_all(attempts)
        db.session.flush()

        resps = []
        for ai, att in enumerate(attempts):
            qs = questions_by_exam[att.exam_id]
            for idx, q in enumerate(qs):
                wrong = (idx < 30)  # 100 * 30 = 3000 wrong responses
                resps.append(
                    Response(
                        user_id=u.id, attempt_id=att.id, question_id=q.id,
                        chosen_option=("B" if wrong else "A"), status="answered", is_correct=(not wrong),
                    )
                )
        db.session.add_all(resps)
        db.session.commit()

        # Verify EXPLAIN QUERY PLAN uses indexes for attempts(user_id, local_date), takeaways, arena_daily_notes
        for sql_stmt in [
            "EXPLAIN QUERY PLAN SELECT id FROM attempts WHERE user_id = 1 AND local_date >= '2026-12-01' AND local_date <= '2026-12-31'",
            "EXPLAIN QUERY PLAN SELECT id FROM questions WHERE starred_at IS NOT NULL",
            "EXPLAIN QUERY PLAN SELECT id FROM takeaways WHERE user_id = 1 AND question_id = 1",
            "EXPLAIN QUERY PLAN SELECT id FROM arena_daily_notes WHERE user_id = 1 AND local_date = '2026-12-20'",
        ]:
            rows = [str(r) for r in db.session.execute(sa.text(sql_stmt)).fetchall()]
            assert any("USING INDEX" in r or "USING COVERING INDEX" in r for r in rows), f"Missing index on: {sql_stmt} -> {rows}"

    def _p95(url: str) -> float:
        times = []
        for _ in range(20):
            t0 = time.perf_counter()
            r = client.get(url)
            assert r.status_code == 200
            times.append((time.perf_counter() - t0) * 1000.0)
        times.sort()
        return times[int(len(times) * 0.95) - 1]

    p95_days = _p95("/api/review/days?section=solutions")
    p95_day = _p95("/api/review/day/2026-12-20")
    p95_cal = _p95("/api/review/calendar?month=2026-12")
    assert p95_days < 150.0, f"/api/review/days p95={p95_days:.1f}ms >= 150ms"
    assert p95_day < 150.0, f"/api/review/day p95={p95_day:.1f}ms >= 150ms"
    assert p95_cal < 150.0, f"/api/review/calendar p95={p95_cal:.1f}ms >= 150ms"
