"""Owner-only REST API Blueprint for My Arena (/api/arena/*).

PRIVACY GUARANTEE: Every route enforces login_required and scopes every lookup
strictly to current_user.id. Cross-user access returns 403/404. No Arena
data is ever included in /api/admin/* responses, admin exports, or logs.
"""

from __future__ import annotations

from datetime import timedelta

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError

from models import (
    ArenaAchievement,
    ArenaAffirmation,
    ArenaAffirmationLog,
    ArenaDailyNote,
    ArenaGoal,
    ArenaMilestone,
    ArenaRoutine,
    ArenaSubject,
    ArenaTask,
    ArenaTimeLog,
    ArenaTopic,
    ArenaVisionItem,
    Attempt,
    ErrorEntry,
    Question,
    Response,
    db,
    utcnow,
)
from schemas_arena import (
    ArenaAffirmationCreateSchema,
    ArenaAffirmationUpdateSchema,
    ArenaCarryOverSchema,
    ArenaDailyNoteUpsertSchema,
    ArenaGoalCreateSchema,
    ArenaGoalUpdateSchema,
    ArenaMilestoneCreateSchema,
    ArenaMilestoneUpdateSchema,
    ArenaRoutineCreateSchema,
    ArenaRoutineUpdateSchema,
    ArenaSubjectCreateSchema,
    ArenaSubjectUpdateSchema,
    ArenaSyncBatchSchema,
    ArenaTaskCreateSchema,
    ArenaTaskReorderSchema,
    ArenaTaskUpdateSchema,
    ArenaTimeLogCreateSchema,
    ArenaTimerStartSchema,
    ArenaTopicCreateSchema,
    ArenaTopicUpdateSchema,
    ArenaVisionCreateSchema,
    ArenaVisionUpdateSchema,
)
from services.arena import (
    MAX_TIMER_SEC,
    compute_arena_streak,
    get_active_timer,
    get_arena_analytics,
    import_subjects_from_tests,
    invalidate_arena_cache,
    materialize_routines_for_date,
    parse_date_str,
    parse_smart_task_title,
    stop_active_timers,
    sync_auto_metrics_and_achievements,
    user_today_date,
)
from services.error_entries import apply_wrong_attempt_error_filter

bp = Blueprint("arena", __name__)


def _owned_or_403_404(model, item_id: int):
    row = db.session.get(model, item_id)
    if not row:
        return None, (jsonify({"error": "Not found."}), 404)
    if row.user_id != current_user.id:
        return None, (jsonify({"error": "Forbidden: resource belongs to another user."}), 403)
    return row, None


def _validate_owned_fk(model, fk_id: int | None, label: str):
    if fk_id is None:
        return None
    row = db.session.get(model, fk_id)
    if not row:
        raise ValueError(f"{label} not found.")
    if row.user_id != current_user.id:
        raise PermissionError(f"Forbidden {label}.")
    return row


def _today_str() -> str:
    return user_today_date(current_user.timezone).isoformat()


# ------------------------------------------------------------------
# Today Workspace
# ------------------------------------------------------------------


@bp.get("/api/arena/today")
@login_required
def arena_today():
    today_dt = user_today_date(current_user.timezone)
    target_dt = parse_date_str(request.args.get("date"), today_dt)
    date_str = target_dt.isoformat()

    materialize_routines_for_date(current_user.id, target_dt)
    tasks = (
        ArenaTask.query.filter_by(user_id=current_user.id, date=date_str)
        .order_by(ArenaTask.sort_order.asc(), ArenaTask.priority.asc(), ArenaTask.id.asc())
        .all()
    )
    subjects = [
        s.to_dict()
        for s in ArenaSubject.query.filter_by(user_id=current_user.id, archived=False)
        .order_by(ArenaSubject.sort_order.asc(), ArenaSubject.id.asc())
        .all()
    ]
    routines = [
        r.to_dict()
        for r in ArenaRoutine.query.filter_by(user_id=current_user.id, active=True)
        .order_by(ArenaRoutine.id.asc())
        .all()
    ]
    logs_today = (
        ArenaTimeLog.query.filter_by(user_id=current_user.id, local_date=date_str)
        .order_by(ArenaTimeLog.started_at.desc())
        .all()
    )
    focus_sec = sum(int(lg.duration_sec or 0) for lg in logs_today)
    done_cnt = sum(1 for t in tasks if t.status == "done")
    est_min = sum(int(t.est_minutes or 0) for t in tasks)
    pinned_aff = (
        ArenaAffirmation.query.filter_by(user_id=current_user.id, active=True)
        .order_by(ArenaAffirmation.pinned.desc(), ArenaAffirmation.id.desc())
        .all()
    )

    prev_dt = (target_dt - timedelta(days=1)).isoformat()
    carry_candidates = ArenaTask.query.filter(
        ArenaTask.user_id == current_user.id,
        ArenaTask.date == prev_dt,
        ArenaTask.status.in_(("todo", "doing")),
    ).count()

    return jsonify({
        "date": date_str,
        "today": today_dt.isoformat(),
        "tasks": [t.to_dict() for t in tasks],
        "subjects": subjects,
        "routines": routines,
        "logs": [lg.to_dict() for lg in logs_today],
        "active_timer": get_active_timer(current_user.id),
        "affirmations": [a.to_dict() for a in pinned_aff],
        "carry_over_available": carry_candidates,
        "summary": {
            "done": done_cnt,
            "total": len(tasks),
            "est_minutes": est_min,
            "focus_minutes": round(focus_sec / 60.0, 1),
            "streak": compute_arena_streak(current_user.id, current_user.timezone),
        },
    })


# ------------------------------------------------------------------
# Tasks & Routines
# ------------------------------------------------------------------


@bp.post("/api/arena/tasks")
@login_required
def arena_create_task():
    body = ArenaTaskCreateSchema.model_validate(request.get_json(silent=True) or {})
    try:
        _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        _validate_owned_fk(ArenaTopic, body.topic_id, "Topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404

    target_date = body.date or _today_str()
    title = body.title
    subj_id = body.subject_id
    est_min = body.est_minutes
    prio = body.priority
    if body.smart_parse:
        title, subj_id, est_min, prio = parse_smart_task_title(
            body.title,
            current_user.id,
            fallback_subject_id=subj_id,
            fallback_est_min=est_min,
            fallback_priority=prio,
        )

    max_order = (
        db.session.query(func.max(ArenaTask.sort_order))
        .filter_by(user_id=current_user.id, date=target_date)
        .scalar()
        or 0
    )
    task = ArenaTask(
        user_id=current_user.id,
        subject_id=subj_id,
        topic_id=body.topic_id,
        title=title,
        date=target_date,
        due_at=body.due_at,
        est_minutes=est_min,
        priority=prio,
        status=body.status,
        sort_order=body.sort_order or (int(max_order) + 1),
        done_at=utcnow() if body.status == "done" else None,
        notes=body.notes,
    )
    db.session.add(task)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"task": task.to_dict()}), 201


@bp.patch("/api/arena/tasks/<int:task_id>")
@login_required
def arena_update_task(task_id: int):
    task, err = _owned_or_403_404(ArenaTask, task_id)
    if err:
        return err
    body = ArenaTaskUpdateSchema.model_validate(request.get_json(silent=True) or {})
    try:
        if body.subject_id is not None:
            _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        if body.topic_id is not None:
            _validate_owned_fk(ArenaTopic, body.topic_id, "Topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404

    if body.title is not None:
        task.title = body.title.strip()
    if body.date is not None:
        task.date = body.date
    if body.clear_subject:
        task.subject_id = None
    elif body.subject_id is not None:
        task.subject_id = body.subject_id
    if body.clear_topic:
        task.topic_id = None
    elif body.topic_id is not None:
        task.topic_id = body.topic_id
    if body.due_at is not None:
        task.due_at = body.due_at
    if body.est_minutes is not None:
        task.est_minutes = body.est_minutes
    if body.actual_minutes is not None:
        task.actual_minutes = body.actual_minutes
    if body.priority is not None:
        task.priority = body.priority
    if body.sort_order is not None:
        task.sort_order = body.sort_order
    if body.notes is not None:
        task.notes = body.notes
    if body.status is not None and body.status != task.status:
        task.status = body.status
        task.done_at = utcnow() if body.status == "done" else None

    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"task": task.to_dict()})


@bp.delete("/api/arena/tasks/<int:task_id>")
@login_required
def arena_delete_task(task_id: int):
    task, err = _owned_or_403_404(ArenaTask, task_id)
    if err:
        return err
    db.session.delete(task)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


@bp.post("/api/arena/tasks/reorder")
@login_required
def arena_reorder_tasks():
    body = ArenaTaskReorderSchema.model_validate(request.get_json(silent=True) or {})
    rows = ArenaTask.query.filter(ArenaTask.user_id == current_user.id, ArenaTask.id.in_(body.ordered_ids)).all()
    by_id = {r.id: r for r in rows}
    for idx, tid in enumerate(body.ordered_ids):
        if tid in by_id:
            by_id[tid].sort_order = idx
    db.session.commit()
    return jsonify({"reordered": len(by_id)})


@bp.post("/api/arena/tasks/carry-over")
@login_required
def arena_carry_over_tasks():
    body = ArenaCarryOverSchema.model_validate(request.get_json(silent=True) or {})
    today_dt = user_today_date(current_user.timezone)
    to_str = body.to_date or today_dt.isoformat()
    from_str = body.from_date or (parse_date_str(to_str, today_dt) - timedelta(days=1)).isoformat()
    query = ArenaTask.query.filter(
        ArenaTask.user_id == current_user.id,
        ArenaTask.date == from_str,
        ArenaTask.status.in_(("todo", "doing")),
    )
    if body.task_ids:
        query = query.filter(ArenaTask.id.in_(body.task_ids))
    rows = query.all()
    moved = []
    for t in rows:
        t.date = to_str
        t.routine_id = None  # Avoid unique constraint collision with target date's materialized routine
        t.carry_over_count = int(t.carry_over_count or 0) + 1
        moved.append(t.to_dict())
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"moved_count": len(moved), "tasks": moved})


@bp.get("/api/arena/routines")
@login_required
def arena_list_routines():
    rows = ArenaRoutine.query.filter_by(user_id=current_user.id).order_by(ArenaRoutine.id.asc()).all()
    return jsonify({"routines": [r.to_dict() for r in rows]})


@bp.post("/api/arena/routines")
@login_required
def arena_create_routine():
    body = ArenaRoutineCreateSchema.model_validate(request.get_json(silent=True) or {})
    try:
        _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        _validate_owned_fk(ArenaTopic, body.topic_id, "Topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    rt = ArenaRoutine(
        user_id=current_user.id,
        title=body.title.strip(),
        subject_id=body.subject_id,
        topic_id=body.topic_id,
        recurrence=body.recurrence,
        days_mask=body.days_mask,
        est_minutes=body.est_minutes,
        priority=body.priority,
        active=body.active,
    )
    db.session.add(rt)
    db.session.commit()
    materialize_routines_for_date(current_user.id, user_today_date(current_user.timezone))
    return jsonify({"routine": rt.to_dict()}), 201


@bp.patch("/api/arena/routines/<int:rid>")
@login_required
def arena_update_routine(rid: int):
    rt, err = _owned_or_403_404(ArenaRoutine, rid)
    if err:
        return err
    body = ArenaRoutineUpdateSchema.model_validate(request.get_json(silent=True) or {})
    for f in ("title", "subject_id", "topic_id", "recurrence", "days_mask", "est_minutes", "priority", "active"):
        val = getattr(body, f)
        if val is not None:
            setattr(rt, f, val.strip() if isinstance(val, str) and f == "title" else val)
    db.session.commit()
    return jsonify({"routine": rt.to_dict()})


@bp.delete("/api/arena/routines/<int:rid>")
@login_required
def arena_delete_routine(rid: int):
    rt, err = _owned_or_403_404(ArenaRoutine, rid)
    if err:
        return err
    db.session.delete(rt)
    db.session.commit()
    return jsonify({"deleted": True})


# ------------------------------------------------------------------
# Subjects & Topics
# ------------------------------------------------------------------


@bp.get("/api/arena/subjects")
@login_required
def arena_list_subjects():
    include_archived = request.args.get("archived") == "1"
    q = ArenaSubject.query.filter_by(user_id=current_user.id)
    if not include_archived:
        q = q.filter_by(archived=False)
    subjects = q.order_by(ArenaSubject.sort_order.asc(), ArenaSubject.id.asc()).all()
    topics = (
        ArenaTopic.query.filter_by(user_id=current_user.id)
        .order_by(ArenaTopic.sort_order.asc(), ArenaTopic.id.asc())
        .all()
    )
    # Test accuracy per subject & topic_path (from user's own exams only)
    subj_acc_map = {}
    for s_name, c_cnt, att_cnt in (
        db.session.query(
            Question.subject,
            func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
            func.sum(case((Response.chosen_option.isnot(None), 1), else_=0)),
        )
        .join(Question, Response.question_id == Question.id)
        .join(Attempt, Response.attempt_id == Attempt.id)
        .filter(Attempt.user_id == current_user.id, Attempt.status == "submitted", Attempt.is_retry.is_(False))
        .group_by(Question.subject)
        .all()
    ):
        if att_cnt:
            subj_acc_map[str(s_name or "").strip().lower()] = {
                "accuracy_pct": round((int(c_cnt or 0) / int(att_cnt)) * 100.0, 1),
                "attempted": int(att_cnt),
            }

    err_by_subj = {
        str(s or "").strip().lower(): int(cnt)
        for s, cnt in (
            apply_wrong_attempt_error_filter(
                db.session.query(Question.subject, func.count(ErrorEntry.id))
                .join(Question, ErrorEntry.question_id == Question.id)
                .filter(ErrorEntry.user_id == current_user.id, ErrorEntry.status != "Mastered")
            )
            .group_by(Question.subject)
            .all()
        )
    }

    topics_by_subj: dict[int, list[dict]] = {}
    for tp in topics:
        topics_by_subj.setdefault(tp.subject_id, []).append(tp.to_dict())

    out = []
    for s in subjects:
        sd = s.to_dict()
        sd["topics"] = topics_by_subj.get(s.id, [])
        acc_info = subj_acc_map.get(s.name.strip().lower())
        sd["test_accuracy_pct"] = acc_info["accuracy_pct"] if acc_info else None
        sd["test_attempted"] = acc_info["attempted"] if acc_info else 0
        sd["unresolved_errors"] = err_by_subj.get(s.name.strip().lower(), 0)
        out.append(sd)
    return jsonify({"subjects": out})


@bp.post("/api/arena/subjects")
@login_required
def arena_create_subject():
    body = ArenaSubjectCreateSchema.model_validate(request.get_json(silent=True) or {})
    subj = ArenaSubject(
        user_id=current_user.id,
        name=body.name.strip(),
        color=body.color,
        icon=body.icon,
        sort_order=body.sort_order,
    )
    db.session.add(subj)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    sd = subj.to_dict()
    sd["topics"] = []
    return jsonify({"subject": sd}), 201


@bp.patch("/api/arena/subjects/<int:sid>")
@login_required
def arena_update_subject(sid: int):
    subj, err = _owned_or_403_404(ArenaSubject, sid)
    if err:
        return err
    body = ArenaSubjectUpdateSchema.model_validate(request.get_json(silent=True) or {})
    for f in ("name", "color", "icon", "sort_order", "archived"):
        val = getattr(body, f)
        if val is not None:
            setattr(subj, f, val.strip() if isinstance(val, str) and f == "name" else val)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"subject": subj.to_dict()})


@bp.delete("/api/arena/subjects/<int:sid>")
@login_required
def arena_delete_subject(sid: int):
    subj, err = _owned_or_403_404(ArenaSubject, sid)
    if err:
        return err
    db.session.delete(subj)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


@bp.post("/api/arena/subjects/import-from-tests")
@login_required
def arena_import_subjects_from_tests():
    res = import_subjects_from_tests(current_user.id)
    return jsonify(res)


@bp.post("/api/arena/topics")
@login_required
def arena_create_topic():
    body = ArenaTopicCreateSchema.model_validate(request.get_json(silent=True) or {})
    try:
        _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        if body.parent_id is not None:
            _validate_owned_fk(ArenaTopic, body.parent_id, "Parent topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    tp = ArenaTopic(
        user_id=current_user.id,
        subject_id=body.subject_id,
        parent_id=body.parent_id,
        name=body.name.strip(),
        status=body.status,
        confidence=body.confidence,
        est_minutes=body.est_minutes,
        notes=body.notes,
        sort_order=body.sort_order,
    )
    db.session.add(tp)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"topic": tp.to_dict()}), 201


@bp.patch("/api/arena/topics/<int:tid>")
@login_required
def arena_update_topic(tid: int):
    tp, err = _owned_or_403_404(ArenaTopic, tid)
    if err:
        return err
    body = ArenaTopicUpdateSchema.model_validate(request.get_json(silent=True) or {})
    for f in ("subject_id", "parent_id", "name", "status", "confidence", "est_minutes", "notes", "sort_order"):
        val = getattr(body, f)
        if val is not None:
            setattr(tp, f, val.strip() if isinstance(val, str) and f == "name" else val)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"topic": tp.to_dict()})


@bp.delete("/api/arena/topics/<int:tid>")
@login_required
def arena_delete_topic(tid: int):
    tp, err = _owned_or_403_404(ArenaTopic, tid)
    if err:
        return err
    db.session.delete(tp)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


# ------------------------------------------------------------------
# Timers & Time Logs (single-session 4h cap)
# ------------------------------------------------------------------


@bp.post("/api/arena/timer/start")
@login_required
def arena_start_timer():
    body = ArenaTimerStartSchema.model_validate(request.get_json(silent=True) or {})
    try:
        task_obj = _validate_owned_fk(ArenaTask, body.task_id, "Task")
        _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        _validate_owned_fk(ArenaTopic, body.topic_id, "Topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404

    stop_active_timers(current_user.id)
    lg = ArenaTimeLog(
        user_id=current_user.id,
        task_id=body.task_id,
        subject_id=body.subject_id or (task_obj.subject_id if task_obj else None),
        topic_id=body.topic_id or (task_obj.topic_id if task_obj else None),
        source=body.source,
        started_at=utcnow(),
        active=True,
        duration_sec=0,
        note=body.note,
        local_date=_today_str(),
    )
    if task_obj and task_obj.status == "todo":
        task_obj.status = "doing"
    db.session.add(lg)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"timer": get_active_timer(current_user.id), "cap_sec": MAX_TIMER_SEC}), 201


@bp.post("/api/arena/timer/stop")
@login_required
def arena_stop_timer():
    stopped = stop_active_timers(current_user.id)
    return jsonify({"stopped": stopped.to_dict() if stopped else None})


@bp.get("/api/arena/timelogs")
@login_required
def arena_list_timelogs():
    date_q = request.args.get("date")
    q = ArenaTimeLog.query.filter_by(user_id=current_user.id)
    if date_q:
        q = q.filter_by(local_date=date_q[:10])
    rows = q.order_by(ArenaTimeLog.started_at.desc()).limit(200).all()
    return jsonify({"logs": [r.to_dict() for r in rows], "active_timer": get_active_timer(current_user.id)})


@bp.post("/api/arena/timelogs")
@login_required
def arena_create_timelog():
    body = ArenaTimeLogCreateSchema.model_validate(request.get_json(silent=True) or {})
    try:
        task_obj = _validate_owned_fk(ArenaTask, body.task_id, "Task")
        _validate_owned_fk(ArenaSubject, body.subject_id, "Subject")
        _validate_owned_fk(ArenaTopic, body.topic_id, "Topic")
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404

    sec = min(int(body.minutes) * 60, MAX_TIMER_SEC)
    now = utcnow()
    lg = ArenaTimeLog(
        user_id=current_user.id,
        task_id=body.task_id,
        subject_id=body.subject_id or (task_obj.subject_id if task_obj else None),
        topic_id=body.topic_id or (task_obj.topic_id if task_obj else None),
        source=body.source,
        started_at=now - timedelta(seconds=sec),
        ended_at=now,
        duration_sec=sec,
        active=False,
        note=body.note,
        local_date=body.local_date or _today_str(),
    )
    if task_obj:
        task_obj.actual_minutes = int(task_obj.actual_minutes or 0) + int(body.minutes)
    db.session.add(lg)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"log": lg.to_dict()}), 201


@bp.delete("/api/arena/timelogs/<int:lid>")
@login_required
def arena_delete_timelog(lid: int):
    lg, err = _owned_or_403_404(ArenaTimeLog, lid)
    if err:
        return err
    db.session.delete(lg)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


# ------------------------------------------------------------------
# Week Overview
# ------------------------------------------------------------------


@bp.get("/api/arena/week")
@login_required
def arena_week():
    today_dt = user_today_date(current_user.timezone)
    start_dt = parse_date_str(request.args.get("start"), today_dt - timedelta(days=today_dt.weekday()))
    days_out = []
    start_str = start_dt.isoformat()
    end_str = (start_dt + timedelta(days=6)).isoformat()

    for offset in range(7):
        d = start_dt + timedelta(days=offset)
        materialize_routines_for_date(current_user.id, d)

    tasks = ArenaTask.query.filter(
        ArenaTask.user_id == current_user.id,
        ArenaTask.date >= start_str,
        ArenaTask.date <= end_str,
    ).order_by(ArenaTask.sort_order.asc(), ArenaTask.id.asc()).all()

    logs = ArenaTimeLog.query.filter(
        ArenaTimeLog.user_id == current_user.id,
        ArenaTimeLog.local_date >= start_str,
        ArenaTimeLog.local_date <= end_str,
    ).all()

    tasks_by_day: dict[str, list[dict]] = {}
    for t in tasks:
        tasks_by_day.setdefault(t.date, []).append(t.to_dict())
    mins_by_day: dict[str, float] = {}
    for lg in logs:
        mins_by_day[lg.local_date] = mins_by_day.get(lg.local_date, 0.0) + (int(lg.duration_sec or 0) / 60.0)

    for offset in range(7):
        d_str = (start_dt + timedelta(days=offset)).isoformat()
        day_tasks = tasks_by_day.get(d_str, [])
        days_out.append({
            "date": d_str,
            "tasks": day_tasks,
            "done": sum(1 for t in day_tasks if t["status"] == "done"),
            "total": len(day_tasks),
            "focus_minutes": round(mins_by_day.get(d_str, 0.0), 1),
        })

    # 90-day focus + task heatmap
    hm_start = (today_dt - timedelta(days=89)).isoformat()
    hm_tasks = (
        db.session.query(ArenaTask.date, func.count(ArenaTask.id))
        .filter(ArenaTask.user_id == current_user.id, ArenaTask.date >= hm_start, ArenaTask.status == "done")
        .group_by(ArenaTask.date)
        .all()
    )
    hm_logs = (
        db.session.query(ArenaTimeLog.local_date, func.sum(ArenaTimeLog.duration_sec))
        .filter(ArenaTimeLog.user_id == current_user.id, ArenaTimeLog.local_date >= hm_start)
        .group_by(ArenaTimeLog.local_date)
        .all()
    )
    t_map = {d: int(c) for d, c in hm_tasks}
    l_map = {d: round(int(s or 0) / 60.0) for d, s in hm_logs}
    heatmap = []
    for o in range(89, -1, -1):
        d_str = (today_dt - timedelta(days=o)).isoformat()
        heatmap.append({
            "date": d_str,
            "tasks_done": t_map.get(d_str, 0),
            "focus_minutes": l_map.get(d_str, 0),
        })

    return jsonify({"start": start_str, "end": end_str, "today": today_dt.isoformat(), "days": days_out, "heatmap": heatmap})


# ------------------------------------------------------------------
# Goals, Milestones, Affirmations & Vision Board
# ------------------------------------------------------------------


@bp.get("/api/arena/goals")
@login_required
def arena_list_goals():
    sync_auto_metrics_and_achievements(current_user.id, current_user.timezone)
    rows = ArenaGoal.query.filter_by(user_id=current_user.id).order_by(ArenaGoal.id.desc()).all()
    return jsonify({"goals": [g.to_dict() for g in rows]})


@bp.post("/api/arena/goals")
@login_required
def arena_create_goal():
    body = ArenaGoalCreateSchema.model_validate(request.get_json(silent=True) or {})
    goal = ArenaGoal(
        user_id=current_user.id,
        title=body.title.strip(),
        why=body.why.strip(),
        category=body.category.strip() or "Exam",
        target_date=body.target_date,
        metric_type=body.metric_type,
        target_value=body.target_value,
        current_value=body.current_value,
    )
    db.session.add(goal)
    db.session.flush()
    for idx, m_title in enumerate(body.milestones):
        clean_t = str(m_title or "").strip()
        if clean_t:
            db.session.add(ArenaMilestone(user_id=current_user.id, goal_id=goal.id, title=clean_t[:200], sort_order=idx))
    db.session.commit()
    sync_auto_metrics_and_achievements(current_user.id, current_user.timezone)
    invalidate_arena_cache(current_user.id)
    return jsonify({"goal": goal.to_dict()}), 201


@bp.patch("/api/arena/goals/<int:gid>")
@login_required
def arena_update_goal(gid: int):
    goal, err = _owned_or_403_404(ArenaGoal, gid)
    if err:
        return err
    body = ArenaGoalUpdateSchema.model_validate(request.get_json(silent=True) or {})
    for f in ("title", "why", "category", "target_date", "metric_type", "target_value", "current_value"):
        val = getattr(body, f)
        if val is not None:
            setattr(goal, f, val.strip() if isinstance(val, str) and f in {"title", "why", "category"} else val)
    if body.status is not None:
        goal.status = body.status
        goal.achieved_at = utcnow() if body.status == "achieved" else None
    db.session.commit()
    sync_auto_metrics_and_achievements(current_user.id, current_user.timezone)
    invalidate_arena_cache(current_user.id)
    return jsonify({"goal": goal.to_dict()})


@bp.delete("/api/arena/goals/<int:gid>")
@login_required
def arena_delete_goal(gid: int):
    goal, err = _owned_or_403_404(ArenaGoal, gid)
    if err:
        return err
    db.session.delete(goal)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


@bp.post("/api/arena/goals/<int:gid>/milestones")
@login_required
def arena_add_milestone(gid: int):
    goal, err = _owned_or_403_404(ArenaGoal, gid)
    if err:
        return err
    body = ArenaMilestoneCreateSchema.model_validate(request.get_json(silent=True) or {})
    ms = ArenaMilestone(user_id=current_user.id, goal_id=goal.id, title=body.title.strip(), sort_order=body.sort_order)
    db.session.add(ms)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"milestone": ms.to_dict()}), 201


@bp.patch("/api/arena/milestones/<int:mid>")
@login_required
def arena_update_milestone(mid: int):
    ms, err = _owned_or_403_404(ArenaMilestone, mid)
    if err:
        return err
    body = ArenaMilestoneUpdateSchema.model_validate(request.get_json(silent=True) or {})
    if body.title is not None:
        ms.title = body.title.strip()
    if body.sort_order is not None:
        ms.sort_order = body.sort_order
    if body.done is not None:
        ms.done = body.done
        ms.done_at = utcnow() if body.done else None
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"milestone": ms.to_dict()})


@bp.delete("/api/arena/milestones/<int:mid>")
@login_required
def arena_delete_milestone(mid: int):
    ms, err = _owned_or_403_404(ArenaMilestone, mid)
    if err:
        return err
    db.session.delete(ms)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


@bp.get("/api/arena/affirmations")
@login_required
def arena_list_affirmations():
    today_str = _today_str()
    rows = ArenaAffirmation.query.filter_by(user_id=current_user.id).order_by(ArenaAffirmation.pinned.desc(), ArenaAffirmation.id.desc()).all()
    today_counts = {
        lg.affirmation_id: int(lg.count or 0)
        for lg in ArenaAffirmationLog.query.filter_by(user_id=current_user.id, local_date=today_str).all()
    }
    out = []
    for a in rows:
        d = a.to_dict()
        d["today_count"] = today_counts.get(a.id, 0)
        out.append(d)
    return jsonify({"affirmations": out})


@bp.post("/api/arena/affirmations")
@login_required
def arena_create_affirmation():
    body = ArenaAffirmationCreateSchema.model_validate(request.get_json(silent=True) or {})
    aff = ArenaAffirmation(user_id=current_user.id, text=body.text.strip(), pinned=body.pinned, active=body.active)
    db.session.add(aff)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    d = aff.to_dict()
    d["today_count"] = 0
    return jsonify({"affirmation": d}), 201


@bp.patch("/api/arena/affirmations/<int:aid>")
@login_required
def arena_update_affirmation(aid: int):
    aff, err = _owned_or_403_404(ArenaAffirmation, aid)
    if err:
        return err
    body = ArenaAffirmationUpdateSchema.model_validate(request.get_json(silent=True) or {})
    if body.text is not None:
        aff.text = body.text.strip()
    if body.pinned is not None:
        aff.pinned = body.pinned
    if body.active is not None:
        aff.active = body.active
    db.session.commit()
    return jsonify({"affirmation": aff.to_dict()})


@bp.delete("/api/arena/affirmations/<int:aid>")
@login_required
def arena_delete_affirmation(aid: int):
    aff, err = _owned_or_403_404(ArenaAffirmation, aid)
    if err:
        return err
    db.session.delete(aff)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


@bp.post("/api/arena/affirmations/<int:aid>/repeat")
@login_required
def arena_repeat_affirmation(aid: int):
    aff, err = _owned_or_403_404(ArenaAffirmation, aid)
    if err:
        return err
    today_str = _today_str()
    aff.repeat_count = int(aff.repeat_count or 0) + 1
    log_row = ArenaAffirmationLog.query.filter_by(user_id=current_user.id, affirmation_id=aff.id, local_date=today_str).first()
    if log_row:
        log_row.count = int(log_row.count or 0) + 1
        log_row.logged_at = utcnow()
    else:
        log_row = ArenaAffirmationLog(user_id=current_user.id, affirmation_id=aff.id, local_date=today_str, count=1)
        try:
            with db.session.begin_nested():
                db.session.add(log_row)
                db.session.flush()
        except IntegrityError:
            log_row = ArenaAffirmationLog.query.filter_by(user_id=current_user.id, affirmation_id=aff.id, local_date=today_str).first()
            if log_row:
                log_row.count = int(log_row.count or 0) + 1
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    d = aff.to_dict()
    d["today_count"] = int(log_row.count if log_row else 1)
    return jsonify({"affirmation": d})


@bp.get("/api/arena/vision")
@login_required
def arena_list_vision():
    rows = ArenaVisionItem.query.filter_by(user_id=current_user.id).order_by(ArenaVisionItem.sort_order.asc(), ArenaVisionItem.id.asc()).all()
    return jsonify({"items": [v.to_dict() for v in rows]})


@bp.post("/api/arena/vision")
@login_required
def arena_create_vision():
    body = ArenaVisionCreateSchema.model_validate(request.get_json(silent=True) or {})
    item = ArenaVisionItem(
        user_id=current_user.id,
        title=body.title.strip(),
        caption=body.caption.strip(),
        image_key=body.image_key,
        image_url=body.image_url,
        sort_order=body.sort_order,
    )
    db.session.add(item)
    db.session.commit()
    return jsonify({"item": item.to_dict()}), 201


@bp.patch("/api/arena/vision/<int:vid>")
@login_required
def arena_update_vision(vid: int):
    item, err = _owned_or_403_404(ArenaVisionItem, vid)
    if err:
        return err
    body = ArenaVisionUpdateSchema.model_validate(request.get_json(silent=True) or {})
    for f in ("title", "caption", "image_key", "image_url", "sort_order"):
        val = getattr(body, f)
        if val is not None:
            setattr(item, f, val.strip() if isinstance(val, str) and f in {"title", "caption"} else val)
    db.session.commit()
    return jsonify({"item": item.to_dict()})


@bp.delete("/api/arena/vision/<int:vid>")
@login_required
def arena_delete_vision(vid: int):
    item, err = _owned_or_403_404(ArenaVisionItem, vid)
    if err:
        return err
    db.session.delete(item)
    db.session.commit()
    return jsonify({"deleted": True})


# ------------------------------------------------------------------
# Daily Quick Notes
# ------------------------------------------------------------------


@bp.get("/api/arena/notes")
@login_required
def arena_list_notes():
    q_text = (request.args.get("q") or "").strip().lower()
    tag = (request.args.get("tag") or "").strip().lower()
    date_filter = (request.args.get("date") or "").strip()[:10]
    query = ArenaDailyNote.query.filter_by(user_id=current_user.id)
    if date_filter:
        query = query.filter_by(local_date=date_filter)
    rows = query.order_by(ArenaDailyNote.local_date.desc(), ArenaDailyNote.updated_at.desc()).limit(250).all()
    out = []
    for n in rows:
        if tag and tag not in [t.lower() for t in n.tags]:
            continue
        if q_text and q_text not in (n.title or "").lower() and q_text not in (n.content_md or "").lower():
            continue
        out.append(n.to_dict())

    # "On this day" memories (past months/years matching same day-of-month)
    today_dt = user_today_date(current_user.timezone)
    suffix = today_dt.isoformat()[4:]  # "-MM-DD"
    on_this_day = [
        n.to_dict()
        for n in ArenaDailyNote.query.filter(
            ArenaDailyNote.user_id == current_user.id,
            ArenaDailyNote.local_date < today_dt.isoformat(),
            ArenaDailyNote.local_date.like(f"%{suffix}"),
        )
        .order_by(ArenaDailyNote.local_date.desc())
        .limit(10)
        .all()
    ]
    return jsonify({"notes": out, "on_this_day": on_this_day})


@bp.post("/api/arena/notes")
@login_required
def arena_create_note():
    body = ArenaDailyNoteUpsertSchema.model_validate(request.get_json(silent=True) or {})
    # Validate linked_error_ids belong to current user
    if body.linked_error_ids:
        owned_errs = {
            e.id
            for e in ErrorEntry.query.filter(
                ErrorEntry.user_id == current_user.id,
                ErrorEntry.id.in_(body.linked_error_ids),
            ).all()
        }
        if len(owned_errs) != len(set(body.linked_error_ids)):
            return jsonify({"error": "Forbidden: error entry belongs to another user or does not exist."}), 403

    note = ArenaDailyNote(
        user_id=current_user.id,
        local_date=body.local_date or _today_str(),
        title=body.title.strip(),
        content_md=body.content_md,
        mood=body.mood,
        energy=body.energy,
    )
    note.tags = body.tags
    note.linked_error_ids = body.linked_error_ids
    note.attachments = body.attachments
    db.session.add(note)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"note": note.to_dict()}), 201


@bp.route("/api/arena/notes/<int:nid>", methods=["PATCH", "PUT"])
@login_required
def arena_update_note(nid: int):
    note, err = _owned_or_403_404(ArenaDailyNote, nid)
    if err:
        return err
    body = ArenaDailyNoteUpsertSchema.model_validate(request.get_json(silent=True) or {})
    if body.linked_error_ids:
        owned_errs = {
            e.id
            for e in ErrorEntry.query.filter(
                ErrorEntry.user_id == current_user.id,
                ErrorEntry.id.in_(body.linked_error_ids),
            ).all()
        }
        if len(owned_errs) != len(set(body.linked_error_ids)):
            return jsonify({"error": "Forbidden: error entry belongs to another user."}), 403

    if body.local_date is not None:
        note.local_date = body.local_date
    note.title = body.title.strip()
    note.content_md = body.content_md
    note.mood = body.mood
    note.energy = body.energy
    note.tags = body.tags
    note.linked_error_ids = body.linked_error_ids
    note.attachments = body.attachments
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"note": note.to_dict()})


@bp.delete("/api/arena/notes/<int:nid>")
@login_required
def arena_delete_note(nid: int):
    note, err = _owned_or_403_404(ArenaDailyNote, nid)
    if err:
        return err
    db.session.delete(note)
    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"deleted": True})


# ------------------------------------------------------------------
# Analytics, Achievements & Offline Outbox Replay
# ------------------------------------------------------------------


@bp.get("/api/arena/analytics")
@login_required
def arena_analytics():
    days_raw = request.args.get("days", "30")
    days = int(days_raw) if str(days_raw).isdigit() else 30
    return jsonify(get_arena_analytics(current_user.id, days=days, user_tz_name=current_user.timezone))


@bp.get("/api/arena/achievements")
@login_required
def arena_achievements():
    items = sync_auto_metrics_and_achievements(current_user.id, current_user.timezone)
    return jsonify({"achievements": items})


@bp.post("/api/arena/sync")
@login_required
def arena_sync_outbox():
    """Replay queued offline Arena mutations in chronological order."""
    body = ArenaSyncBatchSchema.model_validate(request.get_json(silent=True) or {})
    applied: list[str] = []
    errors: list[dict[str, str]] = []

    for op in body.ops:
        try:
            p = op.payload or {}
            if op.kind == "task_create":
                d = ArenaTaskCreateSchema.model_validate(p)
                t_title, s_id, est_m, prio = parse_smart_task_title(
                    d.title, current_user.id, fallback_subject_id=d.subject_id, fallback_est_min=d.est_minutes, fallback_priority=d.priority
                )
                t = ArenaTask(
                    user_id=current_user.id,
                    title=t_title,
                    date=d.date or _today_str(),
                    subject_id=s_id,
                    topic_id=d.topic_id,
                    est_minutes=est_m,
                    priority=prio,
                    status=d.status,
                    done_at=utcnow() if d.status == "done" else None,
                    notes=d.notes,
                )
                db.session.add(t)
                db.session.flush()
            elif op.kind == "task_patch" and op.target_id:
                t, err = _owned_or_403_404(ArenaTask, op.target_id)
                if err:
                    raise PermissionError("Not authorized for task.")
                d = ArenaTaskUpdateSchema.model_validate(p)
                if d.status is not None:
                    t.status = d.status
                    t.done_at = utcnow() if d.status == "done" else None
                if d.title is not None:
                    t.title = d.title.strip()
                if d.notes is not None:
                    t.notes = d.notes
            elif op.kind == "task_delete" and op.target_id:
                t, err = _owned_or_403_404(ArenaTask, op.target_id)
                if err:
                    raise PermissionError("Not authorized for task.")
                db.session.delete(t)
            elif op.kind == "note_upsert":
                d = ArenaDailyNoteUpsertSchema.model_validate(p)
                if op.target_id:
                    n, err = _owned_or_403_404(ArenaDailyNote, op.target_id)
                    if err:
                        raise PermissionError("Not authorized for note.")
                    n.title = d.title.strip()
                    n.content_md = d.content_md
                    n.mood = d.mood
                    n.energy = d.energy
                    n.tags = d.tags
                else:
                    n = ArenaDailyNote(
                        user_id=current_user.id,
                        local_date=d.local_date or _today_str(),
                        title=d.title.strip(),
                        content_md=d.content_md,
                        mood=d.mood,
                        energy=d.energy,
                    )
                    n.tags = d.tags
                    db.session.add(n)
            elif op.kind == "timelog_create":
                d = ArenaTimeLogCreateSchema.model_validate(p)
                sec = min(int(d.minutes) * 60, MAX_TIMER_SEC)
                now = utcnow()
                db.session.add(
                    ArenaTimeLog(
                        user_id=current_user.id,
                        task_id=d.task_id,
                        subject_id=d.subject_id,
                        topic_id=d.topic_id,
                        source=d.source,
                        started_at=now - timedelta(seconds=sec),
                        ended_at=now,
                        duration_sec=sec,
                        active=False,
                        note=d.note,
                        local_date=d.local_date or _today_str(),
                    )
                )
            elif op.kind == "affirmation_repeat" and op.target_id:
                aff, err = _owned_or_403_404(ArenaAffirmation, op.target_id)
                if err:
                    raise PermissionError("Not authorized for affirmation.")
                aff.repeat_count = int(aff.repeat_count or 0) + 1
            applied.append(op.op_id)
        except Exception as exc:
            errors.append({"op_id": op.op_id, "error": str(exc)})

    db.session.commit()
    invalidate_arena_cache(current_user.id)
    return jsonify({"applied": applied, "errors": errors})


# Owner-only JSON export for a student's own Arena data
@bp.get("/api/arena/export")
@login_required
def arena_export_owner():
    return jsonify({
        "exported_at": utcnow().isoformat(),
        "subjects": [s.to_dict() for s in ArenaSubject.query.filter_by(user_id=current_user.id).all()],
        "topics": [t.to_dict() for t in ArenaTopic.query.filter_by(user_id=current_user.id).all()],
        "routines": [r.to_dict() for r in ArenaRoutine.query.filter_by(user_id=current_user.id).all()],
        "tasks": [t.to_dict() for t in ArenaTask.query.filter_by(user_id=current_user.id).all()],
        "timelogs": [lg.to_dict() for lg in ArenaTimeLog.query.filter_by(user_id=current_user.id).all()],
        "goals": [g.to_dict() for g in ArenaGoal.query.filter_by(user_id=current_user.id).all()],
        "affirmations": [a.to_dict() for a in ArenaAffirmation.query.filter_by(user_id=current_user.id).all()],
        "vision": [v.to_dict() for v in ArenaVisionItem.query.filter_by(user_id=current_user.id).all()],
        "notes": [n.to_dict() for n in ArenaDailyNote.query.filter_by(user_id=current_user.id).all()],
        "achievements": [a.to_dict() for a in ArenaAchievement.query.filter_by(user_id=current_user.id).all()],
    })
