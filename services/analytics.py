"""Per-user analytics using SQL aggregates, timezone conversion, and demo/retry exclusion."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import case, func
from sqlalchemy.orm import joinedload

from models import Attempt, ErrorEntry, Exam, Question, Response, Setting, db, utcnow
from services.error_entries import apply_wrong_attempt_error_filter

REVIEW_INTERVALS_DAYS = [1, 3, 7, 21]


def get_zone(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "UTC")
    except (ZoneInfoNotFoundError, Exception):
        return ZoneInfo("UTC")


def to_local_date(dt: datetime | None, tz: ZoneInfo) -> date:
    base = dt or utcnow()
    return base.replace(tzinfo=timezone.utc).astimezone(tz).date()


def to_local_dt(dt: datetime | None, tz: ZoneInfo) -> datetime:
    base = dt or utcnow()
    return base.replace(tzinfo=timezone.utc).astimezone(tz)


def compute_next_review_at(times_retried: int, base_time: datetime | None = None) -> datetime:
    now = base_time or utcnow()
    idx = min(max(times_retried, 0), len(REVIEW_INTERVALS_DAYS) - 1)
    return now + timedelta(days=REVIEW_INTERVALS_DAYS[idx])


def estimate_question_difficulty(time_spent_sec: int, ideal_sec: float, is_correct: bool | None) -> str:
    if is_correct is True:
        if time_spent_sec <= ideal_sec * 0.85:
            return "Easy"
        if time_spent_sec <= ideal_sec * 1.4:
            return "Medium"
        return "Hard"
    if is_correct is False:
        return "Medium" if time_spent_sec < ideal_sec * 0.6 else "Hard"
    return "Medium"


def _compute_streak_dates(active_days: set[date], today_local: date) -> int:
    if not active_days:
        return 0
    cursor = today_local if today_local in active_days else (today_local - timedelta(days=1))
    if cursor not in active_days:
        return 0
    streak = 0
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def get_dashboard_summary(user_id: int, exam_type: str = "all", user_tz_name: str = "UTC") -> dict:
    """Build hero stats, charts, heatmap, and insights via SQL aggregates (excludes is_retry & is_demo)."""
    tz = get_zone(user_tz_name)
    today_local = datetime.now(timezone.utc).astimezone(tz).date()

    att_query = (
        Attempt.query.join(Exam)
        .options(joinedload(Attempt.exam))
        .filter(
            Attempt.user_id == user_id,
            Attempt.status == "submitted",
            Attempt.is_retry.is_(False),
            Exam.is_demo.is_(False),
            Exam.deleted_at.is_(None),
        )
    )
    if exam_type in {"1h", "2h", "3h"}:
        att_query = att_query.filter(Exam.type == exam_type)
    attempts = att_query.order_by(Attempt.submitted_at.asc()).all()

    tests_taken = len(attempts)
    total_study_time_sec = sum(a.time_spent_sec or 0 for a in attempts)
    att_ids = [a.id for a in attempts]

    # SQL aggregate for response counts & timings across filtered attempts
    correct_total = 0
    wrong_total = 0
    skipped_total = 0
    avg_correct_time = 0.0
    avg_wrong_time = 0.0
    avg_time_per_q = 0.0
    subject_accuracy = []
    difficulty_accuracy = []
    topic_misses: dict[str, int] = {}

    if att_ids:
        agg_rows = (
            db.session.query(
                Response.attempt_id,
                Question.subject,
                Question.topic,
                Question.difficulty,
                func.count(Response.id),
                func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
                func.sum(case(((Response.chosen_option.isnot(None)) & (Response.is_correct.is_(False)), 1), else_=0)),
                func.sum(case((Response.chosen_option.is_(None), 1), else_=0)),
                func.sum(case((Response.is_correct.is_(True) & (Response.time_spent_sec > 0), Response.time_spent_sec), else_=0)),
                func.sum(case((Response.is_correct.is_(True) & (Response.time_spent_sec > 0), 1), else_=0)),
                func.sum(case((Response.chosen_option.isnot(None) & Response.is_correct.is_(False) & (Response.time_spent_sec > 0), Response.time_spent_sec), else_=0)),
                func.sum(case((Response.chosen_option.isnot(None) & Response.is_correct.is_(False) & (Response.time_spent_sec > 0), 1), else_=0)),
                func.sum(case((Response.chosen_option.isnot(None) & (Response.time_spent_sec > 0), Response.time_spent_sec), else_=0)),
                func.sum(case((Response.chosen_option.isnot(None) & (Response.time_spent_sec > 0), 1), else_=0)),
            )
            .join(Question, Response.question_id == Question.id)
            .filter(Response.attempt_id.in_(att_ids))
            .group_by(Response.attempt_id, Question.subject, Question.topic, Question.difficulty)
            .all()
        )
        subj_acc: dict[str, list[int]] = {}
        diff_acc: dict[str, list[int]] = {}
        per_att_counts: dict[int, tuple[int, int, int]] = {}
        corr_time_sum = corr_time_n = 0
        wrong_time_sum = wrong_time_n = 0
        q_time_sum = q_time_n = 0

        for (
            aid,
            subj,
            top,
            diff,
            tot_c,
            c_c,
            w_c,
            s_c,
            ct_sum,
            ct_n,
            wt_sum,
            wt_n,
            qt_sum,
            qt_n,
        ) in agg_rows:
            tot_i, c_i, w_i, s_i = int(tot_c or 0), int(c_c or 0), int(w_c or 0), int(s_c or 0)
            correct_total += c_i
            wrong_total += w_i
            skipped_total += s_i
            corr_time_sum += int(ct_sum or 0)
            corr_time_n += int(ct_n or 0)
            wrong_time_sum += int(wt_sum or 0)
            wrong_time_n += int(wt_n or 0)
            q_time_sum += int(qt_sum or 0)
            q_time_n += int(qt_n or 0)

            s_bucket = subj_acc.setdefault(subj, [0, 0, 0])
            s_bucket[0] += c_i
            s_bucket[1] += w_i
            s_bucket[2] += s_i

            if w_i > 0:
                tkey = f"{subj}: {top}"
                topic_misses[tkey] = topic_misses.get(tkey, 0) + w_i

            if diff is not None:
                d_bucket = diff_acc.setdefault(diff, [0, 0, 0])
                d_bucket[0] += c_i
                d_bucket[1] += w_i
                d_bucket[2] += s_i

            prev_c, prev_w, prev_tot = per_att_counts.get(aid, (0, 0, 0))
            per_att_counts[aid] = (prev_c + c_i, prev_w + w_i, prev_tot + tot_i)

        avg_correct_time = round(corr_time_sum / corr_time_n, 1) if corr_time_n else 0.0
        avg_wrong_time = round(wrong_time_sum / wrong_time_n, 1) if wrong_time_n else 0.0
        avg_time_per_q = round(q_time_sum / q_time_n, 1) if q_time_n else 0.0

        for subj in sorted(subj_acc.keys()):
            c_i, w_i, s_i = subj_acc[subj]
            att_cnt = c_i + w_i
            subject_accuracy.append({
                "subject": subj,
                "accuracy_pct": round((c_i / att_cnt) * 100, 1) if att_cnt else 0.0,
                "correct": c_i,
                "wrong": w_i,
                "skipped": s_i,
                "attempted": att_cnt,
            })

        diff_order = {"Easy": 0, "Medium": 1, "Hard": 2}
        for diff in sorted(diff_acc.keys(), key=lambda d: diff_order.get(d, 99)):
            c_i, w_i, s_i = diff_acc[diff]
            att_cnt = c_i + w_i
            difficulty_accuracy.append({
                "difficulty": diff,
                "accuracy_pct": round((c_i / att_cnt) * 100, 1) if att_cnt else 0.0,
                "correct": c_i,
                "wrong": w_i,
                "skipped": s_i,
                "attempted": att_cnt,
            })
    else:
        per_att_counts = {}

    score_pcts: list[float] = []
    score_trend: list[dict] = []
    ideal_times: list[float] = []
    for att in attempts:
        pct = round((att.score / att.max_score) * 100, 1) if att.max_score else 0.0
        score_pcts.append(pct)
        dt_label = to_local_dt(att.submitted_at or att.started_at, tz).strftime("%b %d")
        score_trend.append({
            "attempt_id": att.id,
            "label": f"{att.exam.title[:18]} ({dt_label})",
            "date": dt_label,
            "score_pct": pct,
            "score": round(att.score, 2),
            "max_score": round(att.max_score, 2),
            "exam_type": att.exam.type,
        })
        q_cnt = max(per_att_counts.get(att.id, (0, 0, 1))[2], 1)
        ideal_times.append((att.exam.duration_min * 60) / q_cnt)

    attempted_total = correct_total + wrong_total
    avg_score_pct = round(sum(score_pcts) / len(score_pcts), 1) if score_pcts else 0.0
    accuracy_pct = round((correct_total / attempted_total) * 100, 1) if attempted_total else 0.0
    ideal_time_per_q = round(sum(ideal_times) / len(ideal_times), 1) if ideal_times else 90.0

    # All non-demo, non-retry submitted attempts for streak, heatmap & today's count (in user's TZ)
    day_counts: dict[date, int] = defaultdict(int)
    today_q_count = 0
    if exam_type == "all":
        for att in attempts:
            d_local = to_local_date(att.submitted_at or att.started_at, tz)
            ans_cnt = per_att_counts.get(att.id, (0, 0, 0))[0] + per_att_counts.get(att.id, (0, 0, 0))[1]
            # per_att_counts stores (correct, wrong, total); include ungraded attempted below if needed via fast count
            day_counts[d_local] += max(ans_cnt, 1)
            if d_local == today_local:
                today_q_count += ans_cnt
    else:
        all_sub_rows = (
            db.session.query(
                Attempt.id,
                Attempt.submitted_at,
                Attempt.started_at,
                func.sum(case((Response.chosen_option.isnot(None), 1), else_=0)),
            )
            .join(Exam, Attempt.exam_id == Exam.id)
            .outerjoin(Response, Response.attempt_id == Attempt.id)
            .filter(
                Attempt.user_id == user_id,
                Attempt.status == "submitted",
                Attempt.is_retry.is_(False),
                Exam.is_demo.is_(False),
            )
            .group_by(Attempt.id)
            .all()
        )
        for _aid, sub_at, st_at, answered_cnt in all_sub_rows:
            d_local = to_local_date(sub_at or st_at, tz)
            cnt = int(answered_cnt or 0)
            day_counts[d_local] += max(cnt, 1)
            if d_local == today_local:
                today_q_count += cnt

    streak_days = _compute_streak_dates(set(day_counts.keys()), today_local)
    goal_row = Setting.query.filter_by(user_id=user_id, key="daily_goal_questions").first()
    daily_goal = int(goal_row.value) if goal_row and goal_row.value.isdigit() else 30

    heatmap = [{"date": (today_local - timedelta(days=o)).isoformat(), "count": day_counts.get(today_local - timedelta(days=o), 0)} for o in range(89, -1, -1)]

    insights: list[dict[str, str]] = []
    if topic_misses:
        worst_topic, worst_cnt = max(topic_misses.items(), key=lambda kv: kv[1])
        insights.append({"type": "warning", "title": "Biggest Mark Leak", "text": f"You lose most marks in {worst_topic} ({worst_cnt} wrong answers)."})
    if avg_correct_time > 0 and avg_wrong_time > avg_correct_time * 1.15:
        pct_longer = round(((avg_wrong_time - avg_correct_time) / avg_correct_time) * 100)
        insights.append({"type": "info", "title": "Pacing Signal", "text": f"Your wrong answers take {pct_longer}% longer ({avg_wrong_time:.0f}s) than your correct ones ({avg_correct_time:.0f}s)."})
    if len(score_pcts) >= 2:
        delta = round(score_pcts[-1] - score_pcts[-2], 1)
        if delta > 0:
            insights.append({"type": "success", "title": "Upward Momentum", "text": f"Your latest score improved by +{delta}% compared to your previous test."})
        elif delta < 0:
            insights.append({"type": "warning", "title": "Recent Dip", "text": f"Your latest score was {abs(delta)}% lower than your previous test."})

    # Spaced repetition due count using user's local end-of-day
    local_eod_utc = datetime.combine(today_local + timedelta(days=1), datetime.min.time(), tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    due_count = apply_wrong_attempt_error_filter(
        ErrorEntry.query.filter(
            ErrorEntry.user_id == user_id,
            ErrorEntry.status != "Mastered",
            (ErrorEntry.next_review_at.is_(None)) | (ErrorEntry.next_review_at < local_eod_utc),
        )
    ).count()
    if due_count > 0:
        insights.append({"type": "primary", "title": "Spaced Revision Due", "text": f"You have {due_count} error-notebook question{'s' if due_count != 1 else ''} scheduled for revision today."})
    if not insights:
        insights.append({"type": "info", "title": "Ready to Build Momentum", "text": "Complete a timed test to unlock personalized pacing and topic-level insights."})

    in_progress = (
        Attempt.query.join(Exam)
        .filter(
            Attempt.user_id == user_id,
            Attempt.status == "in_progress",
            Attempt.is_retry.is_(False),
            Exam.deleted_at.is_(None),
        )
        .order_by(Attempt.started_at.desc())
        .first()
    )

    recent_out = []
    for a in reversed(attempts[-50:]):
        c_cnt, w_cnt, tot_cnt = per_att_counts.get(a.id, (0, 0, 0))
        recent_out.append({
            "id": a.id,
            "exam_id": a.exam_id,
            "exam_title": a.exam.title if a.exam else "",
            "exam_type": a.exam.type if a.exam else "1h",
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "score": round(float(a.score or 0.0), 2),
            "max_score": round(float(a.max_score or 0.0), 2),
            "correct_count": c_cnt,
            "wrong_count": w_cnt,
            "total_questions": tot_cnt,
            "is_retry": False,
        })

    taxonomy = _build_taxonomy_analytics(att_ids)

    return {
        "hero": {
            "tests_taken": tests_taken,
            "avg_score_pct": avg_score_pct,
            "accuracy_pct": accuracy_pct,
            "total_study_time_sec": total_study_time_sec,
            "streak_days": streak_days,
            "today_questions": today_q_count,
            "daily_goal_questions": daily_goal,
        },
        "charts": {
            "score_trend": score_trend,
            "subject_accuracy": subject_accuracy,
            "difficulty_accuracy": difficulty_accuracy,
            "time_comparison": {
                "avg_time_per_q": avg_time_per_q,
                "ideal_time_per_q": ideal_time_per_q,
                "avg_correct_time": avg_correct_time,
                "avg_wrong_time": avg_wrong_time,
            },
            "breakdown": {"correct": correct_total, "wrong": wrong_total, "skipped": skipped_total},
        },
        "taxonomy": taxonomy,
        "heatmap": heatmap,
        "insights": insights,
        "resume_attempt": in_progress.to_dict() if in_progress else None,
        "recent_attempts": recent_out,
    }


def _build_taxonomy_analytics(att_ids: list[int]) -> dict:
    """Aggregate hierarchical topic_path tree plus tag, year, and source accuracy."""
    if not att_ids:
        return {
            "topic_tree": [],
            "weakest_topics": [],
            "tag_accuracy": [],
            "year_accuracy": [],
            "source_accuracy": [],
        }

    is_att_expr = (
        (Response.chosen_option.isnot(None) & (Response.chosen_option != ""))
        | (Response.answer_text.isnot(None) & (Response.answer_text != ""))
        | (Response.review_status == "done")
    )
    rows = (
        db.session.query(
            Question.subject,
            Question.topic,
            Question.topic_path,
            Question.tags_json,
            Question.year,
            Question.source,
            func.count(Response.id),
            func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
            func.sum(case((is_att_expr & (Response.is_correct.is_(False)), 1), else_=0)),
            func.sum(case((~is_att_expr & (Response.is_correct.is_(None)), 1), else_=0)),
            func.sum(func.coalesce(Response.time_spent_sec, 0)),
        )
        .join(Question, Response.question_id == Question.id)
        .filter(Response.attempt_id.in_(att_ids))
        .group_by(
            Question.subject,
            Question.topic,
            Question.topic_path,
            Question.tags_json,
            Question.year,
            Question.source,
        )
        .all()
    )

    node_stats: dict[str, dict] = {}
    tag_stats: dict[str, dict] = {}
    year_stats: dict[int, dict] = {}
    source_stats: dict[str, dict] = {}

    def _bump_counts(bucket: dict, tot_i: int, corr_i: int, wr_i: int, sk_i: int, time_sum_i: int) -> None:
        bucket["total"] += tot_i
        bucket["correct"] += corr_i
        bucket["wrong"] += wr_i
        bucket["skipped"] += sk_i
        bucket["time_sum"] += max(0, time_sum_i)

    def _new_stat(extra: dict) -> dict:
        return {"total": 0, "correct": 0, "wrong": 0, "skipped": 0, "time_sum": 0, **extra}

    for subj, top, tpath, tags_raw, yr, src, tot_c, c_c, w_c, s_c, ts_c in rows:
        tot_i = int(tot_c or 0)
        c_i = int(c_c or 0)
        w_i = int(w_c or 0)
        sk_i = int(s_c or 0)
        ts_i = int(ts_c or 0)
        raw_path = str(tpath or "").strip()
        if not raw_path:
            s_clean = str(subj or "General").strip() or "General"
            t_clean = str(top or "").strip()
            raw_path = f"{s_clean} / {t_clean}" if t_clean and t_clean.lower() != s_clean.lower() else s_clean
        parts = [p.strip() for p in raw_path.split("/") if p.strip()]
        if not parts:
            parts = ["General"]

        for depth in range(len(parts)):
            cur_path = " / ".join(parts[: depth + 1])
            parent_path = " / ".join(parts[:depth]) if depth > 0 else None
            if cur_path not in node_stats:
                node_stats[cur_path] = _new_stat({
                    "path": cur_path,
                    "name": parts[depth],
                    "level": depth,
                    "parent": parent_path,
                    "is_leaf": depth == len(parts) - 1,
                })
            if depth == len(parts) - 1:
                node_stats[cur_path]["is_leaf"] = True
            _bump_counts(node_stats[cur_path], tot_i, c_i, w_i, sk_i, ts_i)

        tags_list = []
        if tags_raw and tags_raw != "[]":
            try:
                parsed = json.loads(tags_raw)
                if isinstance(parsed, list):
                    tags_list = [str(t).strip() for t in parsed if str(t).strip()]
            except Exception:
                pass
        for tg in tags_list:
            k = tg.lower()
            if k not in tag_stats:
                tag_stats[k] = _new_stat({"tag": tg})
            _bump_counts(tag_stats[k], tot_i, c_i, w_i, sk_i, ts_i)

        if yr is not None:
            if yr not in year_stats:
                year_stats[yr] = _new_stat({"year": int(yr)})
            _bump_counts(year_stats[yr], tot_i, c_i, w_i, sk_i, ts_i)

        if src and str(src).strip():
            s_lbl = str(src).strip()
            if s_lbl not in source_stats:
                source_stats[s_lbl] = _new_stat({"source": s_lbl})
            _bump_counts(source_stats[s_lbl], tot_i, c_i, w_i, sk_i, ts_i)

    def _finalize(st: dict) -> dict:
        att = st["correct"] + st["wrong"]
        out = dict(st)
        out["attempted"] = att
        out["accuracy_pct"] = round((st["correct"] / att) * 100, 1) if att else 0.0
        out["avg_time_sec"] = round(st["time_sum"] / max(1, st["total"]), 1)
        out.pop("time_sum", None)
        return out

    final_nodes = {p: _finalize(st) for p, st in node_stats.items()}
    children_map: dict[str | None, list[dict]] = defaultdict(list)
    for node in final_nodes.values():
        node["children"] = []
        children_map[node["parent"]].append(node)
    for node in final_nodes.values():
        node["children"] = sorted(children_map.get(node["path"], []), key=lambda n: n["name"].lower())
    topic_tree = sorted(children_map.get(None, []), key=lambda n: n["name"].lower())

    weakest_topics = sorted(
        [n for n in final_nodes.values() if n["attempted"] > 0 and n["level"] >= 0],
        key=lambda n: (n["accuracy_pct"], -n["wrong"], -n["avg_time_sec"]),
    )[:12]

    tag_accuracy = sorted((_finalize(v) for v in tag_stats.values()), key=lambda x: (-x["total"], x["tag"].lower()))[:20]
    year_accuracy = sorted((_finalize(v) for v in year_stats.values()), key=lambda x: -x["year"])
    source_accuracy = sorted((_finalize(v) for v in source_stats.values()), key=lambda x: (-x["total"], x["source"].lower()))[:15]

    return {
        "topic_tree": topic_tree,
        "weakest_topics": weakest_topics,
        "tag_accuracy": tag_accuracy,
        "year_accuracy": year_accuracy,
        "source_accuracy": source_accuracy,
    }


def get_attempt_deep_analysis(attempt_id: int, user_id: int) -> dict:
    attempt = (
        Attempt.query.options(joinedload(Attempt.exam), joinedload(Attempt.responses).joinedload(Response.question))
        .filter_by(id=attempt_id, user_id=user_id)
        .first_or_404()
    )
    exam = attempt.exam
    responses = sorted(attempt.responses, key=lambda r: r.question.number if r.question else 0)
    q_count = max(len(responses), 1)
    ideal_sec = (exam.duration_min * 60) / q_count

    silly_mistakes = 0
    concept_gaps = 0
    question_rows = []

    for r in responses:
        q = r.question
        difficulty = estimate_question_difficulty(r.time_spent_sec, ideal_sec, r.is_correct)
        mistake_type = None
        if r.is_correct is False:
            if r.time_spent_sec < ideal_sec * 0.75:
                mistake_type = "Silly mistake"
                silly_mistakes += 1
            else:
                mistake_type = "Concept gap"
                concept_gaps += 1

        question_rows.append({
            "question_id": q.id if q else r.question_id,
            "number": q.number if q else 0,
            "subject": q.subject if q else "General",
            "topic": q.topic if q else "General",
            "chosen_option": r.chosen_option,
            "correct_option": q.correct_option if q else None,
            "is_correct": r.is_correct,
            "time_spent_sec": r.time_spent_sec,
            "ideal_sec": round(ideal_sec, 1),
            "difficulty": difficulty,
            "mistake_type": mistake_type,
        })

    other_attempts = (
        Attempt.query.join(Exam)
        .filter(Attempt.user_id == user_id, Attempt.status == "submitted", Attempt.is_retry.is_(False), Exam.is_demo.is_(False), Attempt.id != attempt.id)
        .all()
    )
    hist_pcts = [(a.score / a.max_score) * 100 for a in other_attempts if a.max_score]
    current_pct = round((attempt.score / attempt.max_score) * 100, 1) if attempt.max_score else 0.0
    hist_avg_pct = round(sum(hist_pcts) / len(hist_pcts), 1) if hist_pcts else current_pct

    return {
        "attempt": attempt.to_dict(),
        "ideal_sec_per_q": round(ideal_sec, 1),
        "current_pct": current_pct,
        "historical_avg_pct": hist_avg_pct,
        "delta_vs_history": round(current_pct - hist_avg_pct, 1),
        "silly_mistakes": silly_mistakes,
        "concept_gaps": concept_gaps,
        "questions": question_rows,
    }
