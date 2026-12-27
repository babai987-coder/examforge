"""My Arena business logic: timezone day boundaries, lazy routines, 4h timer cap, cached analytics & privacy-safe insights."""

from __future__ import annotations

import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError

from models import (
    ArenaAchievement,
    ArenaAffirmationLog,
    ArenaDailyNote,
    ArenaGoal,
    ArenaRoutine,
    ArenaSubject,
    ArenaTask,
    ArenaTimeLog,
    ArenaTopic,
    Attempt,
    ErrorEntry,
    Exam,
    Question,
    Response,
    db,
    utcnow,
)
from services.analytics import get_zone, to_local_date, to_local_dt
from services.error_entries import apply_wrong_attempt_error_filter

MAX_TIMER_SEC = 4 * 3600  # 4 hours max per single focus session
_ANALYTICS_CACHE: dict[tuple[int, int, str], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SEC = 60.0

_DURATION_TOKEN_RE = re.compile(r"\b(\d{1,3})\s*(m|min|mins|h|hr|hrs)\b", re.IGNORECASE)
_PRIORITY_TOKEN_RE = re.compile(r"\s*!(high|med|medium|low|p1|p2|p3|1|2|3)\b", re.IGNORECASE)
_SUBJECT_TOKEN_RE = re.compile(r"\s*#([A-Za-z][A-Za-z0-9_-]{1,40})\b")


def invalidate_arena_cache(user_id: int) -> None:
    """Clear cached analytics for a user after any Arena write."""
    dead = [k for k in _ANALYTICS_CACHE if k[0] == user_id]
    for k in dead:
        _ANALYTICS_CACHE.pop(k, None)


def user_today_date(user_tz_name: str | None) -> date:
    tz = get_zone(user_tz_name or "UTC")
    return datetime.now(timezone.utc).astimezone(tz).date()


def parse_date_str(raw: str | None, fallback: date) -> date:
    if not raw:
        return fallback
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        return fallback


def parse_smart_task_title(
    raw_title: str,
    user_id: int,
    fallback_subject_id: int | None = None,
    fallback_est_min: int | None = None,
    fallback_priority: int = 2,
) -> tuple[str, int | None, int | None, int]:
    """Extract '#Subject', '45m'/'1h', and '!high/!low/!p1' tokens cleanly from quick-add input."""
    text = (raw_title or "").strip()
    est_min = fallback_est_min
    prio = fallback_priority
    subj_id = fallback_subject_id

    if est_min is None:
        m_dur = _DURATION_TOKEN_RE.search(text)
        if m_dur:
            val = int(m_dur.group(1))
            unit = m_dur.group(2).lower()
            mins = val * 60 if unit.startswith("h") else val
            if 1 <= mins <= 600:
                est_min = mins
            text = _DURATION_TOKEN_RE.sub("", text, count=1).strip()

    m_prio = _PRIORITY_TOKEN_RE.search(text)
    if m_prio:
        tok = m_prio.group(1).lower()
        if tok in {"high", "p1", "1"}:
            prio = 1
        elif tok in {"low", "p3", "3"}:
            prio = 3
        else:
            prio = 2
        text = _PRIORITY_TOKEN_RE.sub("", text, count=1).strip()

    m_subj = _SUBJECT_TOKEN_RE.search(text)
    if m_subj and subj_id is None:
        tag_name = m_subj.group(1).replace("_", " ").replace("-", " ").lower()
        subjects = ArenaSubject.query.filter_by(user_id=user_id, archived=False).all()
        for s in subjects:
            if s.name.lower() == tag_name or s.name.lower().startswith(tag_name):
                subj_id = s.id
                break
        text = _SUBJECT_TOKEN_RE.sub("", text, count=1).strip()

    cleaned = re.sub(r"\s{2,}", " ", text).strip() or (raw_title or "").strip()[:240]
    return cleaned[:240], subj_id, est_min, prio


def _routine_matches_date(routine: ArenaRoutine, target_date: date) -> bool:
    wd = target_date.weekday()  # 0=Mon..6=Sun
    if routine.recurrence == "daily":
        return True
    if routine.recurrence == "weekdays":
        return wd < 5
    allowed = {int(x.strip()) for x in (routine.days_mask or "").split(",") if x.strip().isdigit()}
    return wd in allowed


def materialize_routines_for_date(user_id: int, target_date: date) -> list[ArenaTask]:
    """Lazily materialize active routines into ArenaTask rows for target_date (idempotent via unique constraint)."""
    date_str = target_date.isoformat()
    routines = ArenaRoutine.query.filter_by(user_id=user_id, active=True).all()
    if not routines:
        return []
    existing_rids = {
        r[0]
        for r in db.session.query(ArenaTask.routine_id)
        .filter(ArenaTask.user_id == user_id, ArenaTask.date == date_str, ArenaTask.routine_id.isnot(None))
        .all()
    }
    created: list[ArenaTask] = []
    for rt in routines:
        if rt.id in existing_rids or not _routine_matches_date(rt, target_date):
            continue
        task = ArenaTask(
            user_id=user_id,
            routine_id=rt.id,
            subject_id=rt.subject_id,
            topic_id=rt.topic_id,
            title=rt.title,
            date=date_str,
            est_minutes=rt.est_minutes,
            priority=rt.priority,
            status="todo",
            sort_order=9000 + rt.id,
        )
        try:
            with db.session.begin_nested():
                db.session.add(task)
                db.session.flush()
            created.append(task)
        except IntegrityError:
            pass
    if created:
        db.session.commit()
    return created


def _finalize_timer_row(row: ArenaTimeLog, end_ts: datetime) -> int:
    elapsed = max(0, int((end_ts - row.started_at).total_seconds()))
    capped = min(elapsed, MAX_TIMER_SEC)
    row.duration_sec = capped
    row.ended_at = row.started_at + timedelta(seconds=capped) if elapsed > MAX_TIMER_SEC else end_ts
    row.active = False
    if row.task_id:
        t = ArenaTask.query.filter_by(id=row.task_id, user_id=row.user_id).first()
        if t:
            t.actual_minutes = int(t.actual_minutes or 0) + max(1, round(capped / 60.0)) if capped >= 30 else int(t.actual_minutes or 0)
    return capped


def stop_active_timers(user_id: int, now: datetime | None = None) -> ArenaTimeLog | None:
    """Stop any active timer for user_id (enforcing MAX_TIMER_SEC=14400) and return the last stopped log."""
    ts = now or utcnow()
    active_rows = ArenaTimeLog.query.filter_by(user_id=user_id, active=True).order_by(ArenaTimeLog.started_at.desc()).all()
    if not active_rows:
        return None
    for row in active_rows:
        _finalize_timer_row(row, ts)
    db.session.commit()
    invalidate_arena_cache(user_id)
    return active_rows[0]


def get_active_timer(user_id: int, now: datetime | None = None) -> dict[str, Any] | None:
    """Return active timer dict or auto-stop if it exceeded MAX_TIMER_SEC (4h)."""
    ts = now or utcnow()
    row = ArenaTimeLog.query.filter_by(user_id=user_id, active=True).order_by(ArenaTimeLog.started_at.desc()).first()
    if not row:
        return None
    elapsed = max(0, int((ts - row.started_at).total_seconds()))
    if elapsed >= MAX_TIMER_SEC:
        _finalize_timer_row(row, row.started_at + timedelta(seconds=MAX_TIMER_SEC))
        db.session.commit()
        invalidate_arena_cache(user_id)
        return None
    d = row.to_dict()
    d["elapsed_sec"] = elapsed
    d["cap_sec"] = MAX_TIMER_SEC
    return d


def compute_arena_streak(user_id: int, user_tz_name: str | None) -> int:
    """Count consecutive days ending today or yesterday with completed task, focus log, or exam attempt."""
    tz = get_zone(user_tz_name or "UTC")
    today = user_today_date(user_tz_name)
    active_days: set[date] = set()

    for (d_str,) in (
        db.session.query(ArenaTask.date)
        .filter(ArenaTask.user_id == user_id, ArenaTask.status == "done")
        .distinct()
        .all()
    ):
        try:
            active_days.add(date.fromisoformat(d_str))
        except Exception:
            pass

    for (d_str,) in (
        db.session.query(ArenaTimeLog.local_date)
        .filter(ArenaTimeLog.user_id == user_id, ArenaTimeLog.duration_sec >= 60)
        .distinct()
        .all()
    ):
        try:
            active_days.add(date.fromisoformat(d_str))
        except Exception:
            pass

    for (sub_at,) in (
        db.session.query(Attempt.submitted_at)
        .filter(Attempt.user_id == user_id, Attempt.status == "submitted", Attempt.submitted_at.isnot(None))
        .all()
    ):
        active_days.add(to_local_date(sub_at, tz))

    cursor = today if today in active_days else today - timedelta(days=1)
    streak = 0
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def get_arena_bootstrap_summary(user_id: int, user_tz_name: str | None) -> dict[str, Any]:
    """Fast bootstrap summary for /api/bootstrap without triggering heavy analytics."""
    today = user_today_date(user_tz_name)
    materialize_routines_for_date(user_id, today)
    today_str = today.isoformat()
    row = (
        db.session.query(
            func.count(ArenaTask.id),
            func.sum(case((ArenaTask.status == "done", 1), else_=0)),
        )
        .filter(ArenaTask.user_id == user_id, ArenaTask.date == today_str)
        .one()
    )
    total = int(row[0] or 0)
    done = int(row[1] or 0)
    return {
        "today_done": done,
        "today_total": total,
        "streak": compute_arena_streak(user_id, user_tz_name),
        "active_timer": get_active_timer(user_id),
    }


def import_subjects_from_tests(user_id: int) -> dict[str, Any]:
    """Create missing ArenaSubject and ArenaTopic rows from the user's own uploaded/published exams."""
    rows = (
        db.session.query(Question.subject, Question.topic, Question.topic_path)
        .join(Exam, Question.exam_id == Exam.id)
        .filter(Exam.user_id == user_id, Exam.deleted_at.is_(None), Question.deleted_at.is_(None))
        .distinct()
        .all()
    )
    palette = ["#4f46e5", "#0d9488", "#9333ea", "#d97706", "#0284c7", "#e11d48"]
    existing_subjs = {s.name.strip().lower(): s for s in ArenaSubject.query.filter_by(user_id=user_id).all()}
    existing_topics = {
        (t.subject_id, t.name.strip().lower()): t
        for t in ArenaTopic.query.filter_by(user_id=user_id).all()
    }
    added_subjs = 0
    added_topics = 0
    for s_raw, t_raw, tp_raw in rows:
        subj_name = (s_raw or "General").strip()[:100] or "General"
        s_key = subj_name.lower()
        subj_obj = existing_subjs.get(s_key)
        if not subj_obj:
            subj_obj = ArenaSubject(
                user_id=user_id,
                name=subj_name,
                color=palette[len(existing_subjs) % len(palette)],
                sort_order=len(existing_subjs),
            )
            db.session.add(subj_obj)
            db.session.flush()
            existing_subjs[s_key] = subj_obj
            added_subjs += 1

        topic_name = ""
        if tp_raw and "/" in tp_raw:
            parts = [p.strip() for p in tp_raw.split("/") if p.strip()]
            topic_name = " / ".join(parts[1:]) if len(parts) > 1 else parts[0]
        elif t_raw and t_raw.strip().lower() != subj_name.lower():
            topic_name = t_raw.strip()
        if topic_name:
            topic_name = topic_name[:160]
            t_key = (subj_obj.id, topic_name.lower())
            if t_key not in existing_topics:
                t_obj = ArenaTopic(
                    user_id=user_id,
                    subject_id=subj_obj.id,
                    name=topic_name,
                    sort_order=len(existing_topics),
                )
                db.session.add(t_obj)
                db.session.flush()
                existing_topics[t_key] = t_obj
                added_topics += 1

    if added_subjs or added_topics:
        db.session.commit()
        invalidate_arena_cache(user_id)
    return {"added_subjects": added_subjs, "added_topics": added_topics}


def sync_auto_metrics_and_achievements(user_id: int, user_tz_name: str | None) -> list[dict[str, Any]]:
    """Update goals backed by live exam/study metrics and award milestone badges (private, owner-only)."""
    goals = ArenaGoal.query.filter_by(user_id=user_id, status="active").all()
    if any(g.metric_type != "manual" for g in goals):
        tests_cnt = Attempt.query.filter_by(user_id=user_id, status="submitted", is_retry=False).count()
        q_solved = (
            db.session.query(func.count(Response.id))
            .join(Attempt, Response.attempt_id == Attempt.id)
            .filter(Attempt.user_id == user_id, Attempt.status == "submitted", Response.chosen_option.isnot(None))
            .scalar()
            or 0
        )
        total_sec = db.session.query(func.sum(ArenaTimeLog.duration_sec)).filter_by(user_id=user_id).scalar() or 0
        acc_row = (
            db.session.query(
                func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
                func.sum(case((Response.chosen_option.isnot(None), 1), else_=0)),
            )
            .join(Attempt, Response.attempt_id == Attempt.id)
            .filter(Attempt.user_id == user_id, Attempt.status == "submitted", Attempt.is_retry.is_(False))
            .one()
        )
        acc_pct = round((int(acc_row[0] or 0) / max(1, int(acc_row[1] or 0))) * 100.0, 1) if acc_row[1] else 0.0
        sub_atts = (
            Attempt.query.join(Exam, Attempt.exam_id == Exam.id)
            .filter(
                Attempt.user_id == user_id,
                Attempt.status == "submitted",
                Attempt.is_retry.is_(False),
                Exam.deleted_at.is_(None),
            )
            .order_by(Attempt.submitted_at.desc(), Attempt.id.desc())
            .limit(20)
            .all()
        )
        pct_vals = [
            max(0.0, min(100.0, (float(a.score or 0.0) / float(a.max_score)) * 100.0))
            for a in sub_atts
            if (a.max_score or 0) > 0
        ]
        avg_score_pct = round(sum(pct_vals) / len(pct_vals), 1) if pct_vals else 0.0
        metric_map = {
            "tests_completed": float(tests_cnt),
            "questions_solved": float(q_solved),
            "study_hours": round(float(total_sec) / 3600.0, 2),
            "accuracy_pct": acc_pct,
            "avg_score": avg_score_pct,
        }
        changed = False
        for g in goals:
            if g.metric_type in metric_map:
                g.current_value = metric_map[g.metric_type]
                changed = True
        if changed:
            db.session.commit()

    # Achievements check
    existing_codes = {a.code for a in ArenaAchievement.query.filter_by(user_id=user_id).all()}
    done_tasks = ArenaTask.query.filter_by(user_id=user_id, status="done").count()
    total_focus_sec = db.session.query(func.sum(ArenaTimeLog.duration_sec)).filter_by(user_id=user_id).scalar() or 0
    notes_cnt = ArenaDailyNote.query.filter_by(user_id=user_id).count()
    achieved_goals = ArenaGoal.query.filter_by(user_id=user_id, status="achieved").count()
    streak = compute_arena_streak(user_id, user_tz_name)

    candidates = [
        ("first_task", done_tasks >= 1, "First Step", "Completed your first study task in My Arena."),
        ("task_25", done_tasks >= 25, "Momentum Builder", "Completed 25 tasks in My Arena."),
        ("streak_3", streak >= 3, "3-Day Consistency", "Maintained a 3-day study/practice streak."),
        ("streak_7", streak >= 7, "7-Day Warrior", "Maintained a full week streak."),
        ("focus_10h", total_focus_sec >= 36000, "10 Hours Deep Work", "Logged 10+ focused hours in My Arena."),
        ("note_5", notes_cnt >= 5, "Reflective Scholar", "Captured 5+ daily study reflections."),
        ("goal_crushed", achieved_goals >= 1, "Goal Achiever", "Marked your first Manifestation goal achieved."),
    ]
    newly_added = False
    for code, cond, title, desc in candidates:
        if cond and code not in existing_codes:
            try:
                with db.session.begin_nested():
                    db.session.add(ArenaAchievement(user_id=user_id, code=code, title=title, description=desc))
                    db.session.flush()
                newly_added = True
            except IntegrityError:
                pass
    if newly_added:
        db.session.commit()
    return [a.to_dict() for a in ArenaAchievement.query.filter_by(user_id=user_id).order_by(ArenaAchievement.earned_at.desc()).all()]


def get_arena_analytics(user_id: int, days: int = 30, user_tz_name: str | None = None) -> dict[str, Any]:
    """Compute deep Arena + ExamForge analytics (7/30/90d) with per-user cache."""
    days = 7 if days <= 7 else (90 if days >= 90 else 30)
    tz_key = user_tz_name or "UTC"
    cache_key = (user_id, days, tz_key)
    cached = _ANALYTICS_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < _CACHE_TTL_SEC:
        return cached[1]

    tz = get_zone(tz_key)
    today = user_today_date(tz_key)
    start_date = today - timedelta(days=days - 1)
    start_str = start_date.isoformat()
    end_str = today.isoformat()

    subjects = {s.id: s for s in ArenaSubject.query.filter_by(user_id=user_id).all()}
    topics = ArenaTopic.query.filter_by(user_id=user_id).all()
    tasks = (
        ArenaTask.query.filter(ArenaTask.user_id == user_id, ArenaTask.date >= start_str, ArenaTask.date <= end_str)
        .all()
    )
    logs = (
        ArenaTimeLog.query.filter(
            ArenaTimeLog.user_id == user_id,
            ArenaTimeLog.local_date >= start_str,
            ArenaTimeLog.local_date <= end_str,
        ).all()
    )
    notes = (
        ArenaDailyNote.query.filter(
            ArenaDailyNote.user_id == user_id,
            ArenaDailyNote.local_date >= start_str,
            ArenaDailyNote.local_date <= end_str,
        ).all()
    )

    daily_map: dict[str, dict[str, Any]] = {}
    for offset in range(days):
        d_str = (start_date + timedelta(days=offset)).isoformat()
        daily_map[d_str] = {
            "date": d_str,
            "focus_min": 0.0,
            "tasks_total": 0,
            "tasks_done": 0,
            "mood": None,
            "energy": None,
            "exam_score_pct": None,
        }

    subj_min: dict[str, float] = defaultdict(float)
    hourly_min = [0.0] * 24
    source_min: dict[str, float] = defaultdict(float)
    total_focus_sec = 0

    for lg in logs:
        sec = int(lg.duration_sec or 0)
        total_focus_sec += sec
        mins = sec / 60.0
        if lg.local_date in daily_map:
            daily_map[lg.local_date]["focus_min"] = round(daily_map[lg.local_date]["focus_min"] + mins, 1)
        sname = subjects[lg.subject_id].name if lg.subject_id in subjects else "Unassigned"
        subj_min[sname] += mins
        source_min[lg.source or "manual"] += mins
        if lg.started_at:
            hr = to_local_dt(lg.started_at, tz).hour
            hourly_min[hr] = round(hourly_min[hr] + mins, 1)

    est_vs_actual: list[dict[str, Any]] = []
    done_tasks = 0
    total_tasks = len(tasks)
    for tk in tasks:
        if tk.date in daily_map:
            daily_map[tk.date]["tasks_total"] += 1
            if tk.status == "done":
                daily_map[tk.date]["tasks_done"] += 1
        if tk.status == "done":
            done_tasks += 1
            if tk.est_minutes and tk.actual_minutes:
                est_vs_actual.append({"title": tk.title[:40], "est": tk.est_minutes, "actual": tk.actual_minutes})

    for nt in notes:
        if nt.local_date in daily_map:
            if nt.mood is not None:
                daily_map[nt.local_date]["mood"] = nt.mood
            if nt.energy is not None:
                daily_map[nt.local_date]["energy"] = nt.energy

    # Exam integration within window
    attempts = (
        Attempt.query.filter(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            Attempt.is_retry.is_(False),
            Attempt.submitted_at.isnot(None),
        )
        .order_by(Attempt.submitted_at.asc())
        .all()
    )
    score_by_day: dict[str, list[float]] = defaultdict(list)
    for a in attempts:
        d_local = to_local_date(a.submitted_at, tz).isoformat()
        if d_local in daily_map and a.max_score:
            score_by_day[d_local].append((float(a.score or 0) / float(a.max_score)) * 100.0)
    for d_str, vals in score_by_day.items():
        daily_map[d_str]["exam_score_pct"] = round(sum(vals) / len(vals), 1)

    # Topic mastery breakdown + test accuracy per ArenaSubject
    subj_accuracy = {}
    q_acc_rows = (
        db.session.query(
            Question.subject,
            func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
            func.sum(case((Response.chosen_option.isnot(None), 1), else_=0)),
        )
        .join(Question, Response.question_id == Question.id)
        .join(Attempt, Response.attempt_id == Attempt.id)
        .filter(Attempt.user_id == user_id, Attempt.status == "submitted", Attempt.is_retry.is_(False))
        .group_by(Question.subject)
        .all()
    )
    for s_name, c_cnt, att_cnt in q_acc_rows:
        if att_cnt:
            subj_accuracy[str(s_name or "").strip().lower()] = round((int(c_cnt or 0) / int(att_cnt)) * 100.0, 1)

    topic_status_counts = defaultdict(int)
    for tp in topics:
        topic_status_counts[tp.status] += 1

    # Unresolved errors by subject
    err_counts = {
        str(subj or "General"): int(cnt)
        for subj, cnt in (
            apply_wrong_attempt_error_filter(
                db.session.query(Question.subject, func.count(ErrorEntry.id))
                .join(Question, ErrorEntry.question_id == Question.id)
                .filter(ErrorEntry.user_id == user_id, ErrorEntry.status != "Mastered")
            )
            .group_by(Question.subject)
            .all()
        )
    }

    affirm_logs_count = (
        db.session.query(func.sum(ArenaAffirmationLog.count))
        .filter(
            ArenaAffirmationLog.user_id == user_id,
            ArenaAffirmationLog.local_date >= start_str,
            ArenaAffirmationLog.local_date <= end_str,
        )
        .scalar()
        or 0
    )

    achievements = sync_auto_metrics_and_achievements(user_id, tz_key)
    goals = [g.to_dict() for g in ArenaGoal.query.filter_by(user_id=user_id).order_by(ArenaGoal.id.desc()).all()]
    streak = compute_arena_streak(user_id, tz_key)

    # Rule-based insights
    insights: list[dict[str, str]] = []
    completion_rate = round((done_tasks / total_tasks) * 100.0, 1) if total_tasks else 0.0
    if total_focus_sec > 0:
        peak_hr = max(range(24), key=lambda h: hourly_min[h])
        insights.append({
            "type": "info",
            "title": "Peak Focus Window",
            "text": f"Most of your deep study happens around {peak_hr:02d}:00–{(peak_hr + 1) % 24:02d}:00.",
        })
    if total_tasks > 0 and completion_rate < 60.0:
        insights.append({
            "type": "warning",
            "title": "Task Load Check",
            "text": f"You completed {completion_rate}% of planned tasks in the last {days}d — consider trimming daily task count or breaking tasks into 30m blocks.",
        })
    elif total_tasks >= 3 and completion_rate >= 80.0:
        insights.append({
            "type": "success",
            "title": "Strong Execution",
            "text": f"{completion_rate}% task completion rate across the last {days} days!",
        })
    if err_counts:
        worst_s, worst_n = max(err_counts.items(), key=lambda kv: kv[1])
        insights.append({
            "type": "primary",
            "title": "Highest Revision ROI",
            "text": f"{worst_s} has {worst_n} open Error Notebook item{'s' if worst_n != 1 else ''}; schedule a quick block today.",
        })
    if not insights:
        insights.append({
            "type": "info",
            "title": "Build Your Baseline",
            "text": "Log study sessions, check off daily tasks, and capture quick notes to unlock deeper patterns.",
        })

    payload = {
        "days": days,
        "range": {"start": start_str, "end": end_str},
        "kpis": {
            "total_focus_hours": round(total_focus_sec / 3600.0, 1),
            "total_focus_minutes": round(total_focus_sec / 60.0),
            "tasks_done": done_tasks,
            "tasks_total": total_tasks,
            "completion_pct": completion_rate,
            "streak_days": streak,
            "affirmation_repeats": int(affirm_logs_count),
            "notes_count": len(notes),
            "tests_in_window": sum(len(v) for v in score_by_day.values()),
        },
        "daily_series": [daily_map[k] for k in sorted(daily_map.keys())],
        "subject_focus": [
            {
                "subject": name,
                "minutes": round(mins, 1),
                "accuracy_pct": subj_accuracy.get(name.lower()),
            }
            for name, mins in sorted(subj_min.items(), key=lambda kv: -kv[1])
        ],
        "hourly_focus": [{"hour": f"{h:02d}:00", "minutes": hourly_min[h]} for h in range(24)],
        "source_mix": [{"source": k, "minutes": round(v, 1)} for k, v in sorted(source_min.items())],
        "topic_mastery": dict(topic_status_counts),
        "est_vs_actual": est_vs_actual[:12],
        "goals": goals,
        "achievements": achievements,
        "insights": insights,
    }
    _ANALYTICS_CACHE[cache_key] = (time.monotonic(), payload)
    return payload
