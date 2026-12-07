"""Reproducible benchmark for ExamForge import time, seeded API p95, and Mobile/Slow-4G CDP vitals."""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def measure_cold_import() -> dict:
    """Measure python -X importtime for app.create_app and child RSS memory."""
    code = (
        "import resource; "
        "from app import create_app; "
        "ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; "
        "mb = (ru / (1024*1024)) if ru > 10_000_000 else (ru / 1024); "
        "print(f'__RSS_MB__={mb:.2f}')"
    )
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-X", "importtime", "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    rss_mb = 0.0
    for line in proc.stdout.splitlines():
        if line.startswith("__RSS_MB__="):
            rss_mb = float(line.split("=", 1)[1])

    targets = {}
    for line in proc.stderr.splitlines():
        # importtime format: "import time:  self_us |  cum_us | module"
        m = re.match(r"import time:\s+(\d+)\s+\|\s+(\d+)\s+\|\s+(\S+)", line)
        if not m:
            continue
        mod = m.group(3)
        if mod in {"app", "pymupdf", "pdfplumber", "PIL", "pytesseract", "sqlalchemy", "pydantic", "flask", "werkzeug"}:
            targets[mod] = {
                "self_ms": round(int(m.group(1)) / 1000.0, 2),
                "cum_ms": round(int(m.group(2)) / 1000.0, 2),
            }
    return {
        "cold_process_ms": round(elapsed_ms, 1),
        "rss_mb": round(rss_mb, 2),
        "modules": targets,
    }


def seed_benchmark_db(db_path: Path, upload_dir: Path) -> dict:
    """Seed 50 exams x 180 questions (9,000 Qs), 100 attempts, and 3,000 error entries."""
    from app import create_app
    from models import Attempt, ErrorEntry, Exam, Question, Response, Setting, User, db, utcnow

    if db_path.exists():
        db_path.unlink()
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
            "UPLOAD_FOLDER": str(upload_dir),
            "SECRET_KEY": "perf-bench-secret-key",
            "INVITE_CODE": "BENCH",
        }
    )

    with app.app_context():
        admin = User(username="bench_admin", is_admin=True, active=True, onboarding_done=True, timezone="Asia/Kolkata")
        admin.set_password("BenchAdmin123!")
        student = User(username="bench_student", is_admin=False, active=True, onboarding_done=True, timezone="Asia/Kolkata")
        student.set_password("BenchUser123!")
        db.session.add_all([admin, student])
        db.session.flush()
        Setting.set_many(student.id, {"theme": "light", "accent": "indigo"})

        now = utcnow()
        exams = []
        for idx in range(50):
            etype = ["1h", "2h", "3h"][idx % 3]
            exams.append(
                Exam(
                    user_id=student.id,
                    title=f"Benchmark Mock {idx + 1}",
                    type=etype,
                    duration_min=60 if etype == "1h" else (120 if etype == "2h" else 180),
                    source="pdf",
                    created_at=now - timedelta(days=50 - idx),
                )
            )
        db.session.add_all(exams)
        db.session.flush()

        subjects = ["Physics", "Chemistry", "Mathematics"]
        topics = ["Mechanics", "Optics", "Thermodynamics", "Linear Algebra", "Probability"]
        opts_json = json.dumps({"A": "Alpha", "B": "Beta", "C": "Gamma", "D": "Delta"})
        questions = []
        for e_idx, ex in enumerate(exams):
            subj = subjects[e_idx % 3]
            top = topics[e_idx % 5]
            for q_num in range(1, 181):
                questions.append(
                    Question(
                        exam_id=ex.id,
                        number=q_num,
                        question_type="single_correct",
                        text=f"Sample benchmark question {q_num} on {top} in {subj}.",
                        options_json=opts_json,
                        correct_option="ABCD"[q_num % 4],
                        subject=subj,
                        topic=top,
                        topic_path=f"{subj} / {top}",
                        content_format="plain",
                    )
                )
        db.session.bulk_save_objects(questions)
        db.session.flush()
        all_q_ids = [r[0] for r in db.session.query(Question.id, Question.exam_id).order_by(Question.id).all()]
        exam_first_q = {ex.id: [] for ex in exams}
        for row_id, ex_id in db.session.query(Question.id, Question.exam_id).all():
            exam_first_q[ex_id].append(row_id)

        attempts = []
        for a_idx in range(100):
            ex = exams[a_idx % 50]
            is_active = a_idx == 99
            attempts.append(
                Attempt(
                    user_id=student.id,
                    exam_id=ex.id,
                    started_at=now - timedelta(hours=100 - a_idx),
                    ends_at=(now + timedelta(minutes=45)) if is_active else (now - timedelta(hours=99 - a_idx)),
                    submitted_at=None if is_active else (now - timedelta(hours=99 - a_idx)),
                    status="in_progress" if is_active else "submitted",
                    score=0.0 if is_active else float(120 + (a_idx % 60)),
                    max_score=720.0,
                    time_spent_sec=900 if is_active else 3200,
                    remaining_sec=2700 if is_active else 0,
                )
            )
        db.session.add_all(attempts)
        db.session.flush()

        # Populate responses for the last 5 attempts (900 rows) + 1 per remaining attempt for fast realistic analytics
        responses = []
        for a_idx, att in enumerate(attempts):
            qids = exam_first_q[att.exam_id]
            take = qids if a_idx >= 95 else qids[:20]
            for j, qid in enumerate(take):
                responses.append(
                    Response(
                        user_id=student.id,
                        attempt_id=att.id,
                        question_id=qid,
                        chosen_option="A" if j % 2 == 0 else "B",
                        status="answered",
                        time_spent_sec=25,
                        is_correct=(j % 2 == 0),
                    )
                )
        db.session.bulk_save_objects(responses)

        # 3,000 unique ErrorEntry rows
        errs = []
        for idx, qid in enumerate(all_q_ids[:3000]):
            errs.append(
                ErrorEntry(
                    user_id=student.id,
                    question_id=qid,
                    attempt_id=attempts[idx % 99].id,
                    last_attempt_id=attempts[idx % 99].id,
                    miss_count=1 + (idx % 3),
                    exam_type=["1h", "2h", "3h"][idx % 3],
                    reason_tag=["Concept gap", "Silly mistake", "Time pressure"][idx % 3],
                    status=["Unresolved", "Revised", "Mastered"][idx % 3],
                )
            )
        db.session.bulk_save_objects(errs)

        # Seed realistic Arena workspace for student (10 subjects, 300 tasks, 300 logs, 30 notes)
        from models import ArenaSubject, ArenaTask, ArenaTimeLog, ArenaDailyNote
        a_subjs = [ArenaSubject(user_id=student.id, name=f"Subject {i}", color="#0072B2") for i in range(10)]
        db.session.add_all(a_subjs)
        db.session.flush()
        today_dt = now.date()
        a_tasks = []
        a_logs = []
        a_notes = []
        for idx in range(300):
            d_str = (today_dt - timedelta(days=idx % 45)).isoformat()
            a_tasks.append(
                ArenaTask(
                    user_id=student.id,
                    date=d_str,
                    subject_id=a_subjs[idx % 10].id,
                    title=f"Drill Task {idx}",
                    est_minutes=30,
                    actual_minutes=25 if idx % 2 == 0 else 0,
                    status="done" if idx % 2 == 0 else "todo",
                    priority=1 + (idx % 3),
                )
            )
            a_logs.append(
                ArenaTimeLog(
                    user_id=student.id,
                    subject_id=a_subjs[idx % 10].id,
                    source="timer",
                    started_at=now - timedelta(days=idx % 45, minutes=30),
                    ended_at=now - timedelta(days=idx % 45),
                    duration_sec=1800,
                    local_date=d_str,
                )
            )
        for idx in range(30):
            d_str = (today_dt - timedelta(days=idx)).isoformat()
            a_notes.append(
                ArenaDailyNote(
                    user_id=student.id,
                    local_date=d_str,
                    title=f"Study Reflection {idx}",
                    content_md="Reviewed **key formulas** cleanly.",
                    mood=4,
                    energy=4,
                )
            )
        db.session.bulk_save_objects(a_tasks)
        db.session.bulk_save_objects(a_logs)
        db.session.bulk_save_objects(a_notes)
        db.session.commit()

        meta = {
            "exam_id": exams[0].id,
            "submitted_attempt_id": attempts[98].id,
            "active_attempt_id": attempts[99].id,
            "error_count": 3000,
            "question_count": 9000,
            "exam_count": 50,
            "attempt_count": 100,
        }
    return {"app": app, "meta": meta}


def _csrf_login(client, username: str, password: str) -> None:
    me = client.get("/api/auth/me").get_json() or {}
    tok = me.get("csrf_token") or ""
    r = client.post("/api/auth/login", json={"username": username, "password": password}, headers={"X-CSRF-Token": tok})
    assert r.status_code == 200, f"Login failed for {username}: {r.status_code} {r.data}"


def measure_api_endpoints(app, meta: dict, iterations: int = 12) -> list[dict]:
    """Measure latency (p50, p95, mean ms) and byte sizes across top 15 endpoints."""
    student_client = app.test_client()
    _csrf_login(student_client, "bench_student", "BenchUser123!")

    admin_client = app.test_client()
    _csrf_login(admin_client, "bench_admin", "BenchAdmin123!")

    endpoints = [
        ("GET /health", student_client, "/health"),
        ("GET /api/config", student_client, "/api/config"),
        ("GET /api/auth/me", student_client, "/api/auth/me"),
        ("GET /api/settings", student_client, "/api/settings"),
        ("GET /api/exams", student_client, "/api/exams"),
        (f"GET /api/exams/{meta['exam_id']}", student_client, f"/api/exams/{meta['exam_id']}"),
        ("GET /api/attempts", student_client, "/api/attempts"),
        (f"GET /api/attempts/{meta['submitted_attempt_id']}", student_client, f"/api/attempts/{meta['submitted_attempt_id']}"),
        ("GET /api/analytics/summary?type=all", student_client, "/api/analytics/summary?type=all"),
        (f"GET /api/analytics/attempt/{meta['submitted_attempt_id']}", student_client, f"/api/analytics/attempt/{meta['submitted_attempt_id']}"),
        ("GET /api/errors", student_client, "/api/errors"),
        ("GET /api/search?q=Optics", student_client, "/api/search?q=Optics"),
        ("GET /api/diagnostics", student_client, "/api/diagnostics"),
        ("GET /api/admin/hosting/reminder", admin_client, "/api/admin/hosting/reminder"),
        ("GET /api/bootstrap", student_client, "/api/bootstrap"),
        ("GET /api/arena/today", student_client, "/api/arena/today"),
        ("GET /api/arena/analytics?days=30", student_client, "/api/arena/analytics?days=30"),
    ]

    results = []
    for label, client, path in endpoints:
        # Warm 1 request first (detect 404 cleanly for /api/bootstrap before Part 1)
        warm = client.get(path, headers={"Accept-Encoding": "gzip"})
        if warm.status_code == 404:
            results.append({"endpoint": label, "status": 404, "p50_ms": None, "p95_ms": None, "bytes": 0, "server_timing": False})
            continue
        latencies = []
        last_len = len(warm.data)
        has_st = "Server-Timing" in warm.headers
        has_etag = "ETag" in warm.headers
        for _ in range(iterations):
            t0 = time.perf_counter()
            resp = client.get(path, headers={"Accept-Encoding": "gzip"})
            dt = (time.perf_counter() - t0) * 1000.0
            latencies.append(dt)
            last_len = len(resp.data)
        lat_sorted = sorted(latencies)
        p50 = statistics.median(lat_sorted)
        p95_idx = min(len(lat_sorted) - 1, max(0, int(0.95 * len(lat_sorted)) - 1))
        results.append(
            {
                "endpoint": label,
                "status": warm.status_code,
                "p50_ms": round(p50, 2),
                "p95_ms": round(lat_sorted[p95_idx], 2),
                "mean_ms": round(statistics.mean(lat_sorted), 2),
                "bytes": last_len,
                "server_timing": has_st,
                "etag": has_etag,
            }
        )
    return results


def measure_frontend_views(app, meta: dict) -> list[dict]:
    """Measure Mobile (Moto G 390x844, CPU 4x, Slow 4G) first-load bytes, requests, LCP, CLS, INP."""
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    from werkzeug.serving import make_server
    from playwright.sync_api import sync_playwright

    server = make_server("127.0.0.1", 0, app, threaded=True)
    port = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{port}"

    views = [
        ("login", f"{base_url}/#/", False),
        ("dashboard", f"{base_url}/#/", True),
        ("take-test", f"{base_url}/#/take-test", True),
        ("exam-runner", f"{base_url}/#/exam/{meta['active_attempt_id']}", True),
        ("solutions", f"{base_url}/#/solutions", True),
        ("notes-pdf", f"{base_url}/#/notes-pdf", True),
        ("arena", f"{base_url}/#/arena", True),
    ]

    rows = []
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    try:
        with sync_playwright() as p:
            browser = (
                p.chromium.launch(executable_path=chrome_path, headless=True)
                if os.path.exists(chrome_path)
                else p.chromium.launch(headless=True)
            )
            # Sign in once to harvest session cookies cleanly
            auth_ctx = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            auth_pg = auth_ctx.new_page()
            auth_pg.goto(base_url, wait_until="networkidle")
            auth_pg.fill("#authUsername", "bench_student")
            auth_pg.fill("#authPassword", "BenchUser123!")
            auth_pg.locator("form button[type='submit']").click()
            auth_pg.wait_for_selector("header.ef-header", timeout=15000)
            cookies = auth_ctx.cookies()
            auth_ctx.close()

            for name, url, authenticated in views:
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, service_workers="block")
                if authenticated:
                    ctx.add_cookies(cookies)
                page = ctx.new_page()
                cdp = ctx.new_cdp_session(page)
                cdp.send("Network.enable")
                cdp.send(
                    "Network.emulateNetworkConditions",
                    {
                        "offline": False,
                        "latency": 150,
                        "downloadThroughput": int(1638400 / 8),
                        "uploadThroughput": int(750000 / 8),
                    },
                )
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})

                req_meta = {}
                transferred_by_req = {}
                cdp.on(
                    "Network.responseReceived",
                    lambda ev: req_meta.__setitem__(
                        ev["requestId"],
                        {
                            "url": ev["response"]["url"],
                            "type": ev.get("type", "Other"),
                            "mime": ev["response"].get("mimeType", ""),
                        },
                    ),
                )
                cdp.on(
                    "Network.loadingFinished",
                    lambda ev: transferred_by_req.__setitem__(ev["requestId"], int(ev.get("encodedDataLength", 0))),
                )

                page.add_init_script("""(function() {
                    window.__efPerf = { lcp: 0, cls: 0 };
                    try {
                      window.__efLcpObs = new PerformanceObserver((list) => {
                        const entries = list.getEntries();
                        if (entries.length) {
                          window.__efPerf.lcp = entries[entries.length - 1].startTime;
                        }
                      });
                      window.__efLcpObs.observe({ type: 'largest-contentful-paint', buffered: true });
                      window.__efClsObs = new PerformanceObserver((list) => {
                        for (const entry of list.getEntries()) {
                          if (!entry.hadRecentInput) window.__efPerf.cls += entry.value;
                        }
                      });
                      window.__efClsObs.observe({ type: 'layout-shift', buffered: true });
                    } catch (_) {}
                })();""")

                t_start = time.perf_counter()
                page.goto(url, wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(450)
                load_ms = (time.perf_counter() - t_start) * 1000.0
                # Finalize LCP entry via harmless pointer click (Web Vitals standard finalization)
                try:
                    page.mouse.click(2, 2)
                    page.wait_for_timeout(80)
                except Exception:
                    pass

                # Measure simple interactive click latency (INP proxy on visible interactive button)
                inp_ms = page.evaluate("""async () => {
                    const t0 = performance.now();
                    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
                    return Math.round((performance.now() - t0) * 10) / 10;
                }""")

                vitals = page.evaluate("""() => {
                    try {
                      const recs = window.__efLcpObs ? window.__efLcpObs.takeRecords() : [];
                      if (recs.length) window.__efPerf.lcp = recs[recs.length - 1].startTime;
                      const crecs = window.__efClsObs ? window.__efClsObs.takeRecords() : [];
                      for (const e of crecs) { if (!e.hadRecentInput) window.__efPerf.cls += e.value; }
                    } catch (_) {}
                    const fcpEntry = (performance.getEntriesByType('paint') || []).find(e => e.name === 'first-contentful-paint');
                    return {
                      fcp: fcpEntry ? fcpEntry.startTime : 0,
                      lcp: window.__efPerf?.lcp || 0,
                      cls: window.__efPerf?.cls || 0,
                    };
                }""")
                total_bytes = sum(transferred_by_req.values())
                js_bytes = sum(
                    transferred_by_req.get(rid, 0)
                    for rid, m in req_meta.items()
                    if "javascript" in m["mime"] or m["url"].split("?")[0].endswith(".js")
                )
                rows.append(
                    {
                        "view": name,
                        "requests": len(req_meta),
                        "transferred_kb": round(total_bytes / 1024.0, 1),
                        "js_transferred_kb": round(js_bytes / 1024.0, 1),
                        "fcp_ms": round(float(vitals.get("fcp") or 0.0), 1),
                        "lcp_ms": round(float(vitals.get("lcp") or load_ms), 1),
                        "cls": round(float(vitals.get("cls") or 0.0), 4),
                        "inp_frame_ms": inp_ms,
                    }
                )
                ctx.close()
            browser.close()
    finally:
        server.shutdown()
    return rows


def audit_query_plans(app) -> list[dict]:
    """Run SQLite EXPLAIN QUERY PLAN on hot ExamForge and Arena queries."""
    from sqlalchemy import text
    from models import db

    queries = [
        ("arena_tasks_by_user_date", "SELECT id, title FROM arena_tasks WHERE user_id = 1 AND date = '2026-12-07'"),
        ("arena_logs_by_user_date", "SELECT id, duration_sec FROM arena_time_logs WHERE user_id = 1 AND local_date >= '2026-11-01'"),
        ("arena_notes_by_user_date", "SELECT id, title FROM arena_daily_notes WHERE user_id = 1 AND local_date >= '2026-11-01'"),
        ("questions_by_exam", "SELECT id FROM questions WHERE exam_id = 1 AND deleted_at IS NULL"),
        ("responses_by_attempt", "SELECT id, question_id FROM responses WHERE attempt_id = 1"),
        ("error_entries_by_user", "SELECT id, status FROM error_entries WHERE user_id = 1"),
    ]
    out = []
    with app.app_context():
        for name, sql in queries:
            rows = db.session.execute(text(f"EXPLAIN QUERY PLAN {sql}")).fetchall()
            detail = " | ".join(str(r[-1]) for r in rows)
            out.append({"query": name, "plan": detail, "uses_index": ("USING INDEX" in detail or "SEARCH" in detail)})
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="ef_perf_") as td:
        td_path = Path(td)
        imp = measure_cold_import()
        seeded = seed_benchmark_db(td_path / "bench.db", td_path / "uploads")
        plans = audit_query_plans(seeded["app"])
        apis = measure_api_endpoints(seeded["app"], seeded["meta"])
        views = measure_frontend_views(seeded["app"], seeded["meta"])
        payload = {"import": imp, "query_plans": plans, "apis": apis, "views": views}
        print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
