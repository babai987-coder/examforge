"""Owner-only Exam Targets, Countdown math, linear projection, and rule-based study planner."""

from __future__ import annotations

from datetime import date, timedelta
import math
from typing import Any

from sqlalchemy import func

from models import (
    ArenaGoal,
    ArenaSubject,
    ArenaTask,
    ArenaTimeLog,
    ArenaTopic,
    Attempt,
    Exam,
    ExamTarget,
    Question,
    Response,
    db,
    utcnow,
)
from services.analytics import get_zone, to_local_date

REMINDER_MILESTONES = (30, 14, 7, 3, 1)


def compute_days_left(exam_date: date, today_d: date) -> dict[str, Any]:
    """Return signed day difference, friendly heading label, and archive flag."""
    diff = (exam_date - today_d).days
    if diff == 0:
        label = "Exam today"
    elif diff > 0:
        label = f"{diff} day{'s' if diff != 1 else ''} left"
    else:
        ago = abs(diff)
        label = f"Exam was {ago} day{'s' if ago != 1 else ''} ago"
    return {
        "days_left": int(diff),
        "countdown_label": label,
        "is_today": diff == 0,
        "is_past": diff < 0,
        "archive_prompt": diff < 0,
    }


def compute_linear_projection(values: list[float], steps_ahead: int = 1, is_percent: bool = True) -> float | None:
    """Compute a simple OLS linear-trend projection from >=3 chronological attempt values."""
    clean = [float(v) for v in (values or []) if v is not None]
    n = len(clean)
    if n < 3:
        return None
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(clean) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = (sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, clean)) / denom) if denom > 0 else 0.0
    intercept = mean_y - slope * mean_x
    pred = intercept + slope * ((n - 1) + max(1, int(steps_ahead)))
    if is_percent:
        pred = max(0.0, min(100.0, pred))
    else:
        pred = max(0.0, pred)
    return round(pred, 1)


def compute_pace_and_status(
    *,
    target_metric: str,
    target_value: float,
    daily_questions_goal: int,
    daily_hours_goal: float,
    days_left: int,
    avg_last_5: float | None,
    projected_value: float | None,
    arena_topics_total: int,
    unmastered_topics: int,
    today_questions_done: int,
    today_minutes_done: int,
) -> dict[str, Any]:
    """Compute rule-based daily pace targets and On track / Slightly behind / Behind status."""
    is_pct = target_metric != "score"
    target_val = float(target_value or 0.0)
    reached = avg_last_5 is not None and float(avg_last_5) >= target_val

    base_q = max(0, int(daily_questions_goal or 0))
    base_hrs = max(0.0, float(daily_hours_goal or 0.0))

    if days_left <= 0:
        req_questions = min(base_q, 15) if reached else base_q
        req_hours = round(min(base_hrs, 1.0) if reached else base_hrs, 1)
    elif reached:
        req_questions = min(base_q, 15) if base_q else 10
        req_hours = round(min(base_hrs, 1.0) if base_hrs else 0.5, 1)
    else:
        gap_ratio = 0.0
        if avg_last_5 is not None and target_val > 0:
            gap_ratio = max(0.0, (target_val - float(avg_last_5)) / max(1.0, target_val))
        boost = 1.0 + min(0.35, gap_ratio * 0.6)
        req_questions = max(1, int(round((base_q or 25) * boost)))
        req_hours = round(min(12.0, max(0.5, (base_hrs or 2.0) * boost)), 1)

    req_topics_week: int | None = None
    if arena_topics_total > 0:
        weeks_left = max(1.0, max(1, days_left) / 7.0)
        req_topics_week = max(1, math.ceil(unmastered_topics / weeks_left)) if unmastered_topics > 0 else 0

    req_minutes = int(round(req_hours * 60))
    pace_items = [
        f"Solve about {req_questions} questions a day",
        f"Study about {req_hours:g} hour{'s' if req_hours != 1 else ''} a day",
    ]
    if req_topics_week is not None and req_topics_week > 0:
        pace_items.append(f"Master {req_topics_week} topic{'s' if req_topics_week != 1 else ''} a week")
    elif arena_topics_total > 0 and req_topics_week == 0:
        pace_items.append("All My Arena topics mastered")

    eval_score = projected_value if projected_value is not None else avg_last_5
    if reached:
        status_code = "on_track"
        status_label = "On track"
        status_icon = "bi-check-circle-fill"
        status_tone = "success"
    elif eval_score is None:
        if today_questions_done >= max(5, req_questions * 0.5) or today_minutes_done >= max(20, req_minutes * 0.5):
            status_code = "on_track"
            status_label = "On track"
            status_icon = "bi-check-circle-fill"
            status_tone = "success"
        else:
            status_code = "slightly_behind"
            status_label = "Slightly behind"
            status_icon = "bi-exclamation-triangle-fill"
            status_tone = "warning"
    else:
        rel_gap = ((target_val - float(eval_score)) / max(1.0, target_val)) * 100.0 if not is_pct else (target_val - float(eval_score))
        if rel_gap <= 4.0:
            status_code = "on_track"
            status_label = "On track"
            status_icon = "bi-check-circle-fill"
            status_tone = "success"
        elif rel_gap <= 14.0:
            status_code = "slightly_behind"
            status_label = "Slightly behind"
            status_icon = "bi-exclamation-triangle-fill"
            status_tone = "warning"
        else:
            status_code = "behind"
            status_label = "Behind"
            status_icon = "bi-exclamation-octagon-fill"
            status_tone = "danger"

    return {
        "target_reached": bool(reached),
        "required_questions_day": int(req_questions),
        "required_hours_day": float(req_hours),
        "required_minutes_day": int(req_minutes),
        "required_topics_week": req_topics_week,
        "pace_lines": pace_items,
        "status_code": status_code,
        "status_label": status_label,
        "status_icon": status_icon,
        "status_tone": status_tone,
    }


def _last_5_attempt_metrics(user_id: int, target_metric: str) -> tuple[list[float], float | None, int]:
    rows = (
        Attempt.query.join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            Attempt.is_retry.is_(False),
            Exam.deleted_at.is_(None),
        )
        .order_by(Attempt.submitted_at.desc(), Attempt.id.desc())
        .limit(5)
        .all()
    )
    if not rows:
        return [], None, 0
    chronological = list(reversed(rows))
    vals: list[float] = []
    for att in chronological:
        if target_metric == "score":
            vals.append(round(float(att.score or 0.0), 2))
        else:
            max_s = float(att.max_score or 0.0)
            pct = (float(att.score or 0.0) / max_s * 100.0) if max_s > 0 else 0.0
            vals.append(round(max(0.0, min(100.0, pct)), 1))
    avg_val = round(sum(vals) / len(vals), 1)
    return vals, avg_val, len(vals)


def _today_actuals(user_id: int, today_d: date, tz_name: str | None) -> tuple[int, int]:
    tz = get_zone(tz_name)
    today_str = today_d.isoformat()

    today_atts = (
        Attempt.query.join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            Exam.deleted_at.is_(None),
        )
        .order_by(Attempt.submitted_at.desc(), Attempt.id.desc())
        .limit(40)
        .all()
    )
    today_att_ids = [
        a.id
        for a in today_atts
        if (a.local_date == today_d) or (a.submitted_at and to_local_date(a.submitted_at, tz) == today_d)
    ]
    today_q_done = 0
    today_exam_sec = 0
    if today_att_ids:
        today_q_done = int(
            Response.query.filter(
                Response.user_id == user_id,
                Response.attempt_id.in_(today_att_ids),
                Response.status.in_(["answered", "marked_answered"]),
            ).count()
        )
        today_exam_sec = sum(int(a.time_spent_sec or 0) for a in today_atts if a.id in today_att_ids)

    arena_task_min = int(
        db.session.query(func.coalesce(func.sum(ArenaTask.actual_minutes), 0))
        .filter(
            ArenaTask.user_id == user_id,
            ArenaTask.date == today_str,
            ArenaTask.status == "done",
        )
        .scalar()
        or 0
    )
    arena_log_sec = int(
        db.session.query(func.coalesce(func.sum(ArenaTimeLog.duration_sec), 0))
        .filter(
            ArenaTimeLog.user_id == user_id,
            ArenaTimeLog.local_date == today_str,
        )
        .scalar()
        or 0
    )
    study_minutes = max(arena_task_min, int(round(arena_log_sec / 60.0))) + int(round(today_exam_sec / 60.0))
    return today_q_done, max(0, study_minutes)


def _milestone_reminder(target: ExamTarget, days_left: int) -> dict[str, Any] | None:
    if days_left not in REMINDER_MILESTONES:
        return None
    day_word = "day" if days_left == 1 else "days"
    return {
        "days_left": int(days_left),
        "target_id": target.id,
        "target_name": target.name,
        "message": f"{target.name} is in {days_left} {day_word} — check your required pace and weak-topic plan.",
    }


def _select_active_target(targets: list[ExamTarget], target_id: int | None = None) -> ExamTarget | None:
    if target_id is not None:
        for t in targets:
            if t.id == target_id:
                return t
    active_list = [t for t in targets if t.active]
    pool = active_list if active_list else targets
    if not pool:
        return None
    for t in pool:
        if t.pinned:
            return t
    return pool[0]


def get_bootstrap_countdown_summary(user_id: int, tz_name: str | None = None) -> dict[str, Any] | None:
    """Fast single-row countdown summary for /api/bootstrap and sidebar chip."""
    tz = get_zone(tz_name)
    today_d = to_local_date(utcnow(), tz)
    row = (
        ExamTarget.query.filter_by(user_id=user_id, active=True)
        .order_by(ExamTarget.pinned.desc(), ExamTarget.exam_date.asc(), ExamTarget.id.asc())
        .first()
    )
    if not row:
        return None
    d_info = compute_days_left(row.exam_date, today_d)
    return {
        "id": row.id,
        "name": row.name,
        "exam_date": row.exam_date.isoformat(),
        "pinned": bool(row.pinned),
        **d_info,
    }


def get_user_targets_payload(user_id: int, tz_name: str | None = None, target_id: int | None = None) -> dict[str, Any]:
    """Return all user exam targets plus full Countdown card metrics for the selected/pinned target."""
    tz = get_zone(tz_name)
    today_d = to_local_date(utcnow(), tz)
    targets = (
        ExamTarget.query.filter_by(user_id=user_id)
        .order_by(ExamTarget.active.desc(), ExamTarget.pinned.desc(), ExamTarget.exam_date.asc(), ExamTarget.id.asc())
        .all()
    )
    selected = _select_active_target(targets, target_id)
    if not selected:
        return {
            "today": today_d.isoformat(),
            "targets": [],
            "countdown": None,
        }

    d_info = compute_days_left(selected.exam_date, today_d)
    vals, avg_last_5, last_5_count = _last_5_attempt_metrics(user_id, selected.target_metric)
    steps_ahead = max(1, min(6, round(max(1, d_info["days_left"]) / 7))) if d_info["days_left"] > 0 else 1
    projected = compute_linear_projection(vals, steps_ahead=steps_ahead, is_percent=(selected.target_metric != "score"))

    arena_topics_total = int(ArenaTopic.query.filter_by(user_id=user_id).count())
    unmastered_topics = int(
        ArenaTopic.query.filter(ArenaTopic.user_id == user_id, ArenaTopic.status != "mastered").count()
    )
    today_q_done, today_min_done = _today_actuals(user_id, today_d, tz_name)

    pace = compute_pace_and_status(
        target_metric=selected.target_metric,
        target_value=selected.target_value,
        daily_questions_goal=selected.daily_questions_goal,
        daily_hours_goal=selected.daily_hours_goal,
        days_left=d_info["days_left"],
        avg_last_5=avg_last_5,
        projected_value=projected,
        arena_topics_total=arena_topics_total,
        unmastered_topics=unmastered_topics,
        today_questions_done=today_q_done,
        today_minutes_done=today_min_done,
    )

    reminder = _milestone_reminder(selected, d_info["days_left"]) if selected.active else None

    countdown = {
        "target": selected.to_dict(),
        **d_info,
        "last_5_values": vals,
        "last_5_count": last_5_count,
        "current_avg_last_5": avg_last_5,
        "projected_score": projected,
        "projection_message": None if projected is not None else "Take more tests to see a projection",
        "arena_topics_total": arena_topics_total,
        "unmastered_topics": unmastered_topics,
        "today_actual_questions": today_q_done,
        "today_actual_minutes": today_min_done,
        "today_actual_hours": round(today_min_done / 60.0, 1),
        "reminder": reminder,
        **pace,
    }
    return {
        "today": today_d.isoformat(),
        "targets": [t.to_dict() for t in targets],
        "countdown": countdown,
    }


def _collect_weak_topics(user_id: int) -> list[dict[str, Any]]:
    """Combine test topic accuracy + My Arena topic confidence sorted weakest first."""
    acc_map: dict[tuple[str, str], dict[str, Any]] = {}
    q_stats = (
        db.session.query(Question.subject, Question.topic, Response.is_correct)
        .join(Response, Response.question_id == Question.id)
        .join(Attempt, Response.attempt_id == Attempt.id)
        .join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            Attempt.is_retry.is_(False),
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            Response.status.in_(["answered", "marked_answered"]),
        )
        .all()
    )
    for subj, top, ok in q_stats:
        s_clean = (subj or "General").strip() or "General"
        t_clean = (top or "Core Concepts").strip() or "Core Concepts"
        key = (s_clean.lower(), t_clean.lower())
        entry = acc_map.setdefault(
            key,
            {"subject": s_clean, "topic": t_clean, "attempted": 0, "correct": 0},
        )
        entry["attempted"] += 1
        if ok is True:
            entry["correct"] += 1

    arena_topics = (
        db.session.query(ArenaTopic, ArenaSubject.name)
        .join(ArenaSubject, ArenaTopic.subject_id == ArenaSubject.id)
        .filter(ArenaTopic.user_id == user_id, ArenaTopic.status != "mastered")
        .all()
    )

    items: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    for at, subj_name in arena_topics:
        s_clean = (subj_name or "General").strip() or "General"
        t_clean = (at.name or "Topic").strip() or "Topic"
        key = (s_clean.lower(), t_clean.lower())
        seen_keys.add(key)
        st = acc_map.get(key)
        acc_pct = round(st["correct"] / st["attempted"] * 100.0, 1) if st and st["attempted"] > 0 else None
        conf = int(at.confidence or 3)
        weakness = (6 - conf) * 20.0 + ((100.0 - acc_pct) if acc_pct is not None else 45.0)
        reason = f"Confidence {conf}/5" + (f" · {acc_pct:.0f}% test accuracy" if acc_pct is not None else "")
        items.append({
            "subject": s_clean,
            "topic": t_clean,
            "subject_id": at.subject_id,
            "topic_id": at.id,
            "confidence": conf,
            "accuracy_pct": acc_pct,
            "weakness_score": weakness,
            "reason": reason,
        })

    for key, st in acc_map.items():
        if key in seen_keys or st["attempted"] <= 0:
            continue
        acc_pct = round(st["correct"] / st["attempted"] * 100.0, 1)
        if acc_pct >= 85.0 and st["attempted"] >= 3:
            continue
        weakness = 30.0 + (100.0 - acc_pct)
        items.append({
            "subject": st["subject"],
            "topic": st["topic"],
            "subject_id": None,
            "topic_id": None,
            "confidence": None,
            "accuracy_pct": acc_pct,
            "weakness_score": weakness,
            "reason": f"{acc_pct:.0f}% test accuracy ({st['correct']}/{st['attempted']})",
        })

    items.sort(key=lambda x: (-float(x["weakness_score"]), x["subject"].lower(), x["topic"].lower()))
    return items


def build_rule_based_study_plan(user_id: int, target_id: int, tz_name: str | None = None) -> dict[str, Any]:
    """Generate a deterministic day-by-day plan from today to exam_date (weak topics first + periodic full mocks)."""
    target = ExamTarget.query.filter_by(id=target_id, user_id=user_id).first()
    if not target:
        return {"error": "Exam target not found."}

    tz = get_zone(tz_name)
    today_d = to_local_date(utcnow(), tz)
    raw_days = (target.exam_date - today_d).days
    horizon_days = max(1, min(raw_days if raw_days > 0 else 1, 45))

    if raw_days <= 7:
        mock_every = 2
    elif raw_days <= 21:
        mock_every = 3
    elif raw_days <= 45:
        mock_every = 5
    else:
        mock_every = 7

    weak_topics = _collect_weak_topics(user_id)
    if not weak_topics:
        weak_topics = [
            {
                "subject": "Core Syllabus",
                "topic": f"{target.name} High-Yield Revision",
                "subject_id": None,
                "topic_id": None,
                "reason": "General target preparation",
            }
        ]

    base_q = max(10, int(target.daily_questions_goal or 30))
    daily_study_min = max(30, min(180, int(round(float(target.daily_hours_goal or 2.0) * 60))))

    items: list[dict[str, Any]] = []
    topic_idx = 0
    for offset in range(horizon_days):
        day_d = today_d + timedelta(days=offset)
        day_str = day_d.isoformat()
        is_mock_day = (offset > 0 and offset % mock_every == 0) or (raw_days >= 1 and day_d == target.exam_date - timedelta(days=1))
        if is_mock_day and day_d != target.exam_date:
            items.append({
                "date": day_str,
                "kind": "mock",
                "title": f"Full Mock & Review ({target.name})",
                "subject": "Full Mock",
                "topic": target.name,
                "subject_id": None,
                "topic_id": None,
                "est_minutes": 90,
                "reason": f"Scheduled every {mock_every} days",
                "plan_key": f"mock:{day_str}",
            })
        else:
            wt = weak_topics[topic_idx % len(weak_topics)]
            topic_idx += 1
            items.append({
                "date": day_str,
                "kind": "revise",
                "title": f"Practice {wt['topic']} ({wt['subject']}, {base_q} Qs)",
                "subject": wt["subject"],
                "topic": wt["topic"],
                "subject_id": wt.get("subject_id"),
                "topic_id": wt.get("topic_id"),
                "est_minutes": min(daily_study_min, 60),
                "reason": wt["reason"],
                "plan_key": f"revise:{day_str}:{wt['subject']}:{wt['topic']}",
            })

    return {
        "target": target.to_dict(),
        "today": today_d.isoformat(),
        "mock_every_days": mock_every,
        "weak_topics_used": weak_topics[:8],
        "items": items,
    }


def add_plan_to_arena_idempotent(user_id: int, target_id: int, tz_name: str | None = None) -> dict[str, Any]:
    """Create My Arena tasks from the study plan without duplicating on repeated runs."""
    plan = build_rule_based_study_plan(user_id, target_id, tz_name)
    if "error" in plan:
        return plan

    items = plan["items"]
    dates = sorted({it["date"] for it in items})
    existing_rows = (
        ArenaTask.query.filter(
            ArenaTask.user_id == user_id,
            ArenaTask.date.in_(dates),
        ).all()
        if dates
        else []
    )
    existing_pairs = {(row.date, row.title.strip().lower()) for row in existing_rows}
    existing_markers = set()
    for row in existing_rows:
        for line in (row.notes or "").splitlines():
            if line.startswith("[target:"):
                existing_markers.add(line.strip())

    created: list[dict[str, Any]] = []
    skipped = 0
    for idx, it in enumerate(items):
        marker = f"[target:{target_id}:{it['plan_key']}]"
        pair = (it["date"], it["title"].strip().lower())
        if marker in existing_markers or pair in existing_pairs:
            skipped += 1
            continue
        task = ArenaTask(
            user_id=user_id,
            subject_id=it.get("subject_id"),
            topic_id=it.get("topic_id"),
            title=it["title"][:240],
            date=it["date"],
            est_minutes=int(it.get("est_minutes") or 45),
            priority=3 if it["kind"] == "mock" else 2,
            status="todo",
            sort_order=idx,
            notes=f"{marker}\n{it.get('reason') or ''}".strip(),
        )
        db.session.add(task)
        db.session.flush()
        existing_pairs.add(pair)
        existing_markers.add(marker)
        created.append(task.to_dict())

    db.session.commit()
    return {
        "created_count": len(created),
        "skipped_existing_count": skipped,
        "total_items": len(items),
        "tasks": created,
    }


def create_goal_from_target(user_id: int, target_id: int, tz_name: str | None = None) -> dict[str, Any]:
    """Create (or reuse existing matching) My Arena Goal with avg_score auto metric from an exam target."""
    from services.arena import sync_auto_metrics_and_achievements

    target = ExamTarget.query.filter_by(id=target_id, user_id=user_id).first()
    if not target:
        return {"error": "Exam target not found."}

    goal_title = f"Target: {target.name}"[:200]
    existing = ArenaGoal.query.filter_by(
        user_id=user_id,
        title=goal_title,
        metric_type="avg_score",
    ).first()
    created = False
    if not existing:
        existing = ArenaGoal(
            user_id=user_id,
            title=goal_title,
            why=f"Stay on track for {target.name} ({target.exam_date.isoformat()})",
            category="Exam",
            target_date=target.exam_date.isoformat(),
            metric_type="avg_score",
            target_value=float(target.target_value or 80.0),
            current_value=0.0,
            status="active",
        )
        db.session.add(existing)
        db.session.commit()
        created = True

    sync_auto_metrics_and_achievements(user_id, tz_name)
    db.session.refresh(existing)
    return {
        "created": created,
        "goal": existing.to_dict(),
    }

