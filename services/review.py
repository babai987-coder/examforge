"""Owner-only date-wise review timeline, calendar, takeaway persistence, and day notes service."""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any

from sqlalchemy import and_, case, func, or_

from models import (
    ArenaDailyNote,
    Attempt,
    Exam,
    Question,
    Response,
    Takeaway,
    User,
    db,
    utcnow,
)
from services.analytics import REVIEW_INTERVALS_DAYS, get_zone, to_local_date
from services.takeaways import dedupe_takeaways, resolve_question_takeaway

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


def parse_ymd(raw: str) -> date | None:
    s = (raw or "").strip()
    if not _DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def compute_etag(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return '"' + hashlib.sha256(encoded).hexdigest()[:24] + '"'


def attempt_local_date(att: Attempt, tz_name: str | None) -> date:
    """Resolve an attempt's canonical local date in the user's timezone."""
    if att.status == "submitted" and att.local_date is not None:
        return att.local_date
    tz = get_zone(tz_name)
    dt = att.submitted_at if (att.status == "submitted" and att.submitted_at) else att.started_at
    return to_local_date(dt, tz)


def recompute_user_attempt_local_dates(user_id: int, tz_name: str | None) -> int:
    """Recompute attempts.local_date for all submitted attempts when user changes timezone."""
    tz = get_zone(tz_name)
    atts = Attempt.query.filter_by(user_id=user_id, status="submitted").all()
    changed = 0
    for att in atts:
        if att.submitted_at is None:
            continue
        new_ld = to_local_date(att.submitted_at, tz)
        if att.local_date != new_ld:
            att.local_date = new_ld
            changed += 1
    if changed:
        db.session.commit()
    return changed


def format_day_label(day_d: date, today_d: date) -> tuple[str, str]:
    """Return (short_label, full_heading) e.g. ('Today', 'Today, 27 Dec 2026') or ('Monday', 'Mon, 21 Dec 2026')."""
    pretty = f"{day_d.day} {day_d.strftime('%b %Y')}"
    if day_d == today_d:
        return "Today", f"Today, {pretty}"
    if day_d == today_d - timedelta(days=1):
        return "Yesterday", f"Yesterday, {pretty}"
    return day_d.strftime("%A"), f"{day_d.strftime('%a')}, {pretty}"


def _attempted_sql_expr():
    return or_(
        func.length(func.trim(func.coalesce(Response.chosen_option, ""))) > 0,
        func.length(func.trim(func.coalesce(Response.answer_text, ""))) > 0,
        and_(
            Response.answer_attachments_json.isnot(None),
            Response.answer_attachments_json != "",
            Response.answer_attachments_json != "[]",
        ),
    )


def _strip_md_preview(md: str, limit: int = 120) -> str:
    txt = re.sub(r"```[\s\S]*?```", " ", md or "")
    txt = re.sub(r"[#>*`_~\[\]()]+", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) <= limit:
        return txt
    return txt[: limit - 1].rstrip() + "…"


def _aggregate_attempt_stats(attempt_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Compute per-attempt response stats in a single SQL GROUP BY query (zero N+1)."""
    if not attempt_ids:
        return {}
    attempted_expr = _attempted_sql_expr()
    has_q_key_expr = or_(
        and_(Question.correct_option.isnot(None), func.length(func.trim(Question.correct_option)) > 0),
        and_(Question.accepted_answers_json.isnot(None), Question.accepted_answers_json != "[]", Question.accepted_answers_json != ""),
        and_(
            Question.question_type.in_(("short_answer", "long_answer")),
            or_(
                and_(Question.model_answer.isnot(None), func.length(func.trim(Question.model_answer)) > 0),
                and_(Question.rubric_json.isnot(None), Question.rubric_json != "[]", Question.rubric_json != ""),
            ),
        ),
    )
    rows = (
        db.session.query(
            Response.attempt_id,
            func.count(Response.id),
            func.sum(case((attempted_expr, 1), else_=0)),
            func.sum(case((Response.is_correct.is_(True), 1), else_=0)),
            func.sum(case((and_(attempted_expr, Response.is_correct.is_(False)), 1), else_=0)),
            func.sum(
                case(
                    (and_(attempted_expr, Response.is_correct.is_(None), func.coalesce(Response.review_status, "na") != "done"), 1),
                    else_=0,
                )
            ),
            func.max(case((has_q_key_expr, 1), else_=0)),
            func.max(case((Question.answer_source == "pdf_unverified", 1), else_=0)),
            func.sum(case((Question.starred.is_(True), 1), else_=0)),
        )
        .join(Question, Response.question_id == Question.id)
        .filter(Response.attempt_id.in_(attempt_ids), Question.deleted_at.is_(None))
        .group_by(Response.attempt_id)
        .all()
    )
    out: dict[int, dict[str, Any]] = {}
    for aid, tot, att_c, corr_c, wr_c, unsc_c, has_key_flag, pdf_unv_flag, star_c in rows:
        t = int(tot or 0)
        at = int(att_c or 0)
        out[int(aid)] = {
            "total_questions": t,
            "attempted": at,
            "skipped": max(0, t - at),
            "correct": int(corr_c or 0),
            "wrong": int(wr_c or 0),
            "unscored": int(unsc_c or 0),
            "has_key": bool(has_key_flag),
            "has_pdf_unverified": bool(pdf_unv_flag),
            "starred_in_exam": int(star_c or 0),
        }
    return out


def _primary_day_note_map(user_id: int, date_strs: list[str] | None = None) -> dict[str, ArenaDailyNote]:
    q = ArenaDailyNote.query.filter_by(user_id=user_id)
    if date_strs is not None:
        if not date_strs:
            return {}
        q = q.filter(ArenaDailyNote.local_date.in_(date_strs))
    rows = q.order_by(ArenaDailyNote.is_day_note.desc(), ArenaDailyNote.id.asc()).all()
    out: dict[str, ArenaDailyNote] = {}
    for row in rows:
        if row.local_date not in out:
            out[row.local_date] = row
    return out


def _exam_card_dict(att: Attempt, exam: Exam, stats: dict[str, Any], tz_name: str | None) -> dict[str, Any]:
    tz = get_zone(tz_name)
    dt = att.submitted_at if (att.status == "submitted" and att.submitted_at) else att.started_at
    local_time_str = dt.replace(tzinfo=timezone.utc).astimezone(tz).strftime("%H:%M") if dt else ""
    max_sc = round(float(att.max_score or 0.0), 2)
    sc = round(float(att.score or 0.0), 2)
    pct = round((sc / max_sc) * 100.0, 1) if max_sc > 0 and stats.get("has_key") else None
    has_key = bool(stats.get("has_key"))
    unverified = bool((exam.key_meta or {}).get("unverified") or stats.get("has_pdf_unverified"))
    key_status = "none" if not has_key else ("from PDF, unverified" if unverified else "verified")
    return {
        "attempt_id": att.id,
        "exam_id": exam.id,
        "title": exam.title,
        "type": exam.type,
        "duration_min": int(exam.duration_min or 60),
        "time": local_time_str,
        "time_spent_sec": int(att.time_spent_sec or 0),
        "score": sc,
        "max_score": max_sc,
        "percent": pct,
        "correct": int(stats.get("correct") or 0),
        "wrong": int(stats.get("wrong") or 0),
        "skipped": int(stats.get("skipped") or 0),
        "unscored": int(stats.get("unscored") or 0),
        "starred": int(stats.get("starred_in_exam") or 0),
        "has_key": has_key,
        "key_status": key_status,
        "is_retry": bool(att.is_retry),
        "in_progress": att.status != "submitted",
        "total_questions": int(stats.get("total_questions") or 0),
    }


def get_review_days(
    user: User,
    *,
    section: str = "solutions",
    from_date: str | None = None,
    to_date: str | None = None,
    exam_type: str = "all",
    q_text: str = "",
    cursor: str | None = None,
) -> dict[str, Any]:
    """Return newest-first date groups paginated by month for Solutions and Error Analysis."""
    tz_name = user.timezone or "UTC"
    tz = get_zone(tz_name)
    today_d = to_local_date(utcnow(), tz)

    d_from = parse_ymd(from_date or "")
    d_to = parse_ymd(to_date or "")
    q_clean = (q_text or "").strip().lower()
    sec = "errors" if section == "errors" else "solutions"

    att_q = (
        db.session.query(Attempt, Exam)
        .join(Exam, Attempt.exam_id == Exam.id)
        .filter(Attempt.user_id == user.id, Exam.deleted_at.is_(None))
    )
    if exam_type in ("1h", "2h", "3h"):
        att_q = att_q.filter(Exam.type == exam_type)
    att_rows = att_q.order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc(), Attempt.id.desc()).all()

    att_ids = [a.id for a, _ in att_rows]
    stats_map = _aggregate_attempt_stats(att_ids)

    # Query starred questions owned by user (non-deleted)
    star_q = (
        db.session.query(Question, Exam)
        .join(Exam, Question.exam_id == Exam.id)
        .filter(
            Exam.user_id == user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            Question.starred.is_(True),
        )
    )
    if exam_type in ("1h", "2h", "3h"):
        star_q = star_q.filter(Exam.type == exam_type)
    starred_rows = star_q.all()

    # Load excluded takeaways so takeaway_count reflects active non-excluded items
    excluded_qids = {
        qid
        for (qid,) in db.session.query(Takeaway.question_id)
        .filter(Takeaway.user_id == user.id, Takeaway.excluded.is_(True))
        .all()
    }

    # Pre-fetch distinct wrong question_ids per submitted attempt for takeaway_count (single SQL query)
    err_qids_by_day: dict[str, set[int]] = defaultdict(set)
    if att_ids:
        attempted_expr = _attempted_sql_expr()
        wrong_pairs = (
            db.session.query(Response.attempt_id, Response.question_id)
            .join(Question, Response.question_id == Question.id)
            .filter(
                Response.attempt_id.in_(att_ids),
                Question.deleted_at.is_(None),
                attempted_expr,
                Response.is_correct.is_(False),
            )
            .all()
        )
        att_day_lookup = {a.id: attempt_local_date(a, tz_name).isoformat() for a, _ in att_rows}
        for aid, qid in wrong_pairs:
            d_str = att_day_lookup.get(int(aid))
            if d_str and int(qid) not in excluded_qids:
                err_qids_by_day[d_str].add(int(qid))

    stars_by_day: dict[str, set[int]] = defaultdict(set)
    star_search_by_day: dict[str, str] = defaultdict(str)
    for sq, sex in starred_rows:
        dt = sq.starred_at or sex.created_at
        ld_str = to_local_date(dt, tz).isoformat()
        if q_clean:
            hay = f"{sex.title} {sq.subject} {sq.topic} {sq.topic_path or ''} {sq.text}".lower()
            if q_clean not in hay:
                continue
        stars_by_day[ld_str].add(sq.id)
        star_search_by_day[ld_str] += f" {sex.title} {sq.subject} {sq.text}"

    # Group exam cards by local date string
    cards_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    counts_by_day: dict[str, dict[str, int]] = defaultdict(
        lambda: {"wrong": 0, "starred": 0, "skipped": 0, "correct": 0, "unscored": 0}
    )

    for att, ex in att_rows:
        st = stats_map.get(att.id, {"total_questions": 0, "skipped": 0, "correct": 0, "wrong": 0, "unscored": 0, "starred_in_exam": 0})
        if sec == "errors" and int(st.get("wrong") or 0) == 0:
            # In Error Analysis, only keep exam card if it has mistakes OR starred questions in that exam
            if int(st.get("starred_in_exam") or 0) == 0:
                continue
        if q_clean and q_clean not in (ex.title or "").lower() and q_clean not in (ex.type or "").lower():
            continue
        ld_d = attempt_local_date(att, tz_name)
        ld_str = ld_d.isoformat()
        card = _exam_card_dict(att, ex, st, tz_name)
        cards_by_day[ld_str].append(card)
        c = counts_by_day[ld_str]
        c["wrong"] += card["wrong"]
        c["skipped"] += card["skipped"]
        c["correct"] += card["correct"]
        c["unscored"] += card["unscored"]

    candidate_dates: set[str] = set(cards_by_day.keys()) | set(stars_by_day.keys())
    note_map = _primary_day_note_map(user.id, list(candidate_dates)) if candidate_dates else {}

    # Filter date strings by bounds & section rules
    all_days: list[dict[str, Any]] = []
    for d_str in sorted(candidate_dates, reverse=True):
        day_d = date.fromisoformat(d_str)
        if d_from and day_d < d_from:
            continue
        if d_to and day_d > d_to:
            continue
        star_qids = stars_by_day.get(d_str, set())
        c = counts_by_day[d_str]
        c["starred"] = len(star_qids)
        if sec == "errors" and c["wrong"] == 0 and c["starred"] == 0:
            continue
        active_star_qids = {qid for qid in star_qids if qid not in excluded_qids}
        takeaway_qids = err_qids_by_day.get(d_str, set()) | active_star_qids

        note_obj = note_map.get(d_str)
        note_body = (note_obj.content_md or "").strip() if note_obj else ""
        has_note = bool(note_body)
        if q_clean and not cards_by_day.get(d_str) and not star_qids and q_clean not in note_body.lower():
            continue

        short_lbl, full_lbl = format_day_label(day_d, today_d)
        all_days.append({
            "date": d_str,
            "label": short_lbl,
            "heading": full_lbl,
            "has_note": has_note,
            "note_preview": _strip_md_preview(note_body) if has_note else "",
            "takeaway_count": len(takeaway_qids),
            "counts": dict(c),
            "exam_cards": cards_by_day.get(d_str, []),
        })

    # Month pagination
    months: list[str] = []
    seen_m: set[str] = set()
    for d in all_days:
        m = d["date"][:7]
        if m not in seen_m:
            seen_m.add(m)
            months.append(m)

    if d_from or d_to:
        paged_days = all_days
        active_month = months[0] if months else None
        next_cursor = None
    else:
        req_cursor = (cursor or "").strip()
        if not req_cursor:
            active_month = months[0] if months else None
        elif _MONTH_RE.match(req_cursor):
            active_month = req_cursor
        else:
            active_month = months[0] if months else None

        if active_month:
            paged_days = [d for d in all_days if d["date"].startswith(active_month)]
            older_months = [m for m in months if m < active_month]
            next_cursor = older_months[0] if older_months else None
        else:
            paged_days = []
            next_cursor = None

    return {
        "section": sec,
        "month": active_month,
        "next_cursor": next_cursor,
        "available_months": months,
        "total_days": len(all_days),
        "days": paged_days,
    }


class _QuickQuestion:
    """Lightweight projection of Question fields needed by takeaway resolution."""

    __slots__ = ("id", "number", "subject", "topic", "topic_path", "takeaway", "explanation", "question_type", "model_answer", "text", "starred")

    def __init__(self, id, number, subject, topic, topic_path, takeaway, explanation, question_type, model_answer, starred, text=None):
        self.id = id
        self.number = number
        self.subject = subject
        self.topic = topic
        self.topic_path = topic_path
        self.takeaway = takeaway
        self.explanation = explanation
        self.question_type = question_type
        self.model_answer = model_answer
        self.starred = starred
        self.text = text


def _day_wrong_and_starred_questions(user: User, day_d: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], int]:
    """Load day's exam cards, (ERROR | STARRED) source question payloads (never skipped), starred list, and skipped_count."""
    tz_name = user.timezone or "UTC"
    tz = get_zone(tz_name)

    atts_and_exams = (
        db.session.query(Attempt, Exam)
        .join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == user.id,
            Exam.deleted_at.is_(None),
            or_(Attempt.local_date == day_d, Attempt.local_date.is_(None)),
        )
        .order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc(), Attempt.id.desc())
        .all()
    )
    day_atts: list[tuple[Attempt, Exam]] = []
    for att, ex in atts_and_exams:
        if attempt_local_date(att, tz_name) == day_d:
            day_atts.append((att, ex))

    day_att_ids = [a.id for a, _ in day_atts]
    stats_map = _aggregate_attempt_stats(day_att_ids)
    exam_cards = [_exam_card_dict(att, ex, stats_map.get(att.id, {}), tz_name) for att, ex in day_atts]
    skipped_count = sum(c["skipped"] for c in exam_cards)

    # Error (answered + wrong) responses from attempts on this day
    err_items_by_qid: dict[int, dict[str, Any]] = {}
    if day_att_ids:
        attempted_expr = _attempted_sql_expr()
        wrong_rows = (
            db.session.query(
                Question.id,
                Question.number,
                Question.subject,
                Question.topic,
                Question.topic_path,
                Question.takeaway,
                Question.explanation,
                Question.question_type,
                Question.model_answer,
                Question.text,
                Question.starred,
                Attempt.id,
                Exam.id,
                Exam.title,
            )
            .select_from(Response)
            .join(Question, Response.question_id == Question.id)
            .join(Attempt, Response.attempt_id == Attempt.id)
            .join(Exam, Attempt.exam_id == Exam.id)
            .filter(
                Response.attempt_id.in_(day_att_ids),
                Question.deleted_at.is_(None),
                attempted_expr,
                Response.is_correct.is_(False),
            )
            .all()
        )
        for qid, qnum, qsubj, qtop, qtpath, qtk, qexp, qtype, qma, qtxt, qstar, att_id, ex_id, ex_title in wrong_rows:
            if qid not in err_items_by_qid:
                q_obj = _QuickQuestion(qid, qnum, qsubj, qtop, qtpath, qtk, qexp, qtype, qma, qstar, text=qtxt)
                err_items_by_qid[qid] = {
                    "question": q_obj,
                    "attempt_id": att_id,
                    "exam_id": ex_id,
                    "exam_title": ex_title,
                    "is_error": True,
                    "is_starred": bool(qstar),
                }

    # Starred questions whose starred_at resolves to this day (filter +/- 2 days in UTC before TZ check)
    win_start = datetime(day_d.year, day_d.month, day_d.day) - timedelta(days=2)
    win_end = datetime(day_d.year, day_d.month, day_d.day) + timedelta(days=2)
    star_candidates = (
        db.session.query(
            Question.id,
            Question.number,
            Question.subject,
            Question.topic,
            Question.topic_path,
            Question.takeaway,
            Question.explanation,
            Question.question_type,
            Question.model_answer,
            Question.text,
            Question.starred,
            Question.starred_at,
            Exam.id,
            Exam.title,
            Exam.created_at,
        )
        .join(Exam, Question.exam_id == Exam.id)
        .filter(
            Exam.user_id == user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            Question.starred.is_(True),
            or_(
                Question.starred_at.is_(None),
                and_(Question.starred_at >= win_start, Question.starred_at < win_end),
            ),
        )
        .all()
    )
    starred_on_day: list[tuple[Any, ...]] = []
    for row in star_candidates:
        star_dt = row[11] or row[14]
        if to_local_date(star_dt, tz) == day_d:
            starred_on_day.append(row)

    # Map starred question -> latest attempt_id for deep links
    star_qids = [row[0] for row in starred_on_day]
    star_att_map: dict[int, int] = {}
    if star_qids:
        resp_links = (
            db.session.query(Response.question_id, Response.attempt_id)
            .join(Attempt, Response.attempt_id == Attempt.id)
            .filter(
                Response.user_id == user.id,
                Response.question_id.in_(star_qids),
            )
            .order_by(Attempt.is_retry.asc(), Attempt.submitted_at.desc(), Response.id.desc())
            .all()
        )
        for qid, aid in resp_links:
            if qid not in star_att_map:
                star_att_map[int(qid)] = int(aid)

    starred_list: list[dict[str, Any]] = []
    for row in starred_on_day:
        qid, qnum, qsubj, qtop, qtpath, qtk, qexp, qtype, qma, qtxt, qstar, qstar_at, ex_id, ex_title, ex_created = row
        star_dt = qstar_at or ex_created
        starred_list.append({
            "question_id": qid,
            "number": qnum,
            "exam_id": ex_id,
            "exam_title": ex_title,
            "attempt_id": star_att_map.get(qid),
            "subject": qsubj,
            "topic": qtop,
            "topic_path": qtpath,
            "text": qtxt,
            "starred_at": star_dt.isoformat() if star_dt else None,
        })
        if qid in err_items_by_qid:
            err_items_by_qid[qid]["is_starred"] = True
        else:
            q_obj = _QuickQuestion(qid, qnum, qsubj, qtop, qtpath, qtk, qexp, qtype, qma, qstar, text=qtxt)
            err_items_by_qid[qid] = {
                "question": q_obj,
                "attempt_id": star_att_map.get(qid),
                "exam_id": ex_id,
                "exam_title": ex_title,
                "is_error": False,
                "is_starred": True,
            }

    return exam_cards, list(err_items_by_qid.values()), starred_list, skipped_count


def _build_takeaway_items(user_id: int, source_items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load persisted Takeaway overrides, resolve each non-skipped item, dedupe active ones, and separate excluded."""
    if not source_items:
        return [], []
    qids = [it["question"].id for it in source_items]
    saved_map: dict[int, Takeaway] = {
        t.question_id: t
        for t in Takeaway.query.filter(Takeaway.user_id == user_id, Takeaway.question_id.in_(qids)).all()
    }

    active_raw: list[dict[str, Any]] = []
    excluded_list: list[dict[str, Any]] = []
    for it in source_items:
        q = it["question"]
        tk = saved_map.get(q.id)
        txt, src = resolve_question_takeaway(
            user_text=(tk.text if tk else None),
            user_source=(tk.source if tk else None),
            author_field=q.takeaway,
            explanation=q.explanation,
            question_type=q.question_type,
            model_answer=q.model_answer,
            question_text=getattr(q, "text", None),
        )
        row_dict = {
            "id": tk.id if tk else None,
            "question_id": q.id,
            "number": q.number,
            "attempt_id": it.get("attempt_id"),
            "exam_id": it.get("exam_id"),
            "exam_title": it.get("exam_title") or "",
            "subject": q.subject or "General",
            "topic": q.topic or "General",
            "topic_path": q.topic_path,
            "text": txt,
            "source": src,
            "excluded": bool(tk.excluded) if tk else False,
            "pinned": bool(tk.pinned) if tk else False,
            "got_it_count": int(tk.got_it_count or 0) if tk else 0,
            "last_reviewed_at": tk.last_reviewed_at.isoformat() if tk and tk.last_reviewed_at else None,
            "due_at": tk.due_at.isoformat() if tk and tk.due_at else None,
            "is_error": bool(it.get("is_error")),
            "is_starred": bool(it.get("is_starred")),
        }
        if row_dict["excluded"]:
            row_dict["occurrences"] = 1
            row_dict["sources"] = [{
                "question_id": q.id,
                "number": q.number,
                "attempt_id": it.get("attempt_id"),
                "exam_id": it.get("exam_id"),
                "exam_title": it.get("exam_title") or "",
                "is_error": row_dict["is_error"],
                "is_starred": row_dict["is_starred"],
            }]
            excluded_list.append(row_dict)
        else:
            active_raw.append(row_dict)

    deduped = dedupe_takeaways(active_raw, threshold=0.8)
    deduped.sort(key=lambda r: (not bool(r.get("pinned")), not bool(r.get("is_error")), str(r.get("subject") or ""), int(r.get("number") or 0)))
    return deduped, excluded_list


def _group_takeaways_subject_topic(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    subj_map: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for item in items:
        subj = item.get("subject") or "General"
        topic = item.get("topic") or "General"
        subj_map[subj][topic].append(item)
    out = []
    for subj in sorted(subj_map.keys()):
        topics = [{"topic": tp, "items": subj_map[subj][tp]} for tp in sorted(subj_map[subj].keys())]
        out.append({"subject": subj, "topics": topics})
    return out


def get_review_day_detail(user: User, day_d: date) -> dict[str, Any]:
    """Return full day summary, grouped takeaways, starred list, exam cards, day note, Arena notes, and skipped count."""
    tz = get_zone(user.timezone or "UTC")
    today_d = to_local_date(utcnow(), tz)
    d_str = day_d.isoformat()
    short_lbl, full_lbl = format_day_label(day_d, today_d)

    exam_cards, source_items, starred_list, skipped_count = _day_wrong_and_starred_questions(user, day_d)
    takeaways, excluded_takeaways = _build_takeaway_items(user.id, source_items)
    grouped = _group_takeaways_subject_topic(takeaways)

    arena_notes_rows = (
        ArenaDailyNote.query.filter_by(user_id=user.id, local_date=d_str)
        .order_by(ArenaDailyNote.is_day_note.desc(), ArenaDailyNote.id.asc())
        .all()
    )
    primary = arena_notes_rows[0] if arena_notes_rows else None
    day_note = (
        {
            "id": primary.id,
            "local_date": primary.local_date,
            "title": primary.title or "",
            "body_md": primary.content_md or "",
            "rev": int(primary.rev or 0),
            "mood": primary.mood,
            "energy": primary.energy,
            "tags": primary.tags,
            "updated_at": primary.updated_at.isoformat() if primary.updated_at else None,
        }
        if primary
        else {
            "id": None,
            "local_date": d_str,
            "title": "",
            "body_md": "",
            "rev": 0,
            "mood": None,
            "energy": None,
            "tags": [],
            "updated_at": None,
        }
    )

    stats = {
        "attempt_count": len(exam_cards),
        "correct": sum(c["correct"] for c in exam_cards),
        "wrong": sum(c["wrong"] for c in exam_cards),
        "skipped": skipped_count,
        "unscored": sum(c["unscored"] for c in exam_cards),
        "starred": len(starred_list),
        "takeaway_count": len(takeaways),
    }

    return {
        "date": d_str,
        "label": short_lbl,
        "heading": full_lbl,
        "prev_date": (day_d - timedelta(days=1)).isoformat(),
        "next_date": (day_d + timedelta(days=1)).isoformat(),
        "stats": stats,
        "exam_cards": exam_cards,
        "takeaways": takeaways,
        "takeaways_grouped": grouped,
        "excluded_takeaways": excluded_takeaways,
        "starred_list": starred_list,
        "day_note": day_note,
        "arena_notes": [n.to_dict() for n in arena_notes_rows],
        "skipped_count": skipped_count,
    }


def upsert_day_note(
    user_id: int,
    day_d: date,
    *,
    body_md: str,
    rev: int | None = None,
    title: str | None = None,
    mood: int | None = None,
    energy: int | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Upsert day note inside arena_daily_notes with rev conflict handling. Returns (result_dict, conflict_dict)."""
    d_str = day_d.isoformat()
    note = (
        ArenaDailyNote.query.filter_by(user_id=user_id, local_date=d_str)
        .order_by(ArenaDailyNote.is_day_note.desc(), ArenaDailyNote.id.asc())
        .first()
    )
    if note is None:
        if rev is not None and int(rev) != 0:
            return None, {"error": "Day note conflict detected.", "current_note": None}
        note = ArenaDailyNote(
            user_id=user_id,
            local_date=d_str,
            title=(title or "").strip()[:160] or f"Study Note · {d_str}",
            content_md=body_md or "",
            mood=mood,
            energy=energy,
            rev=1,
            is_day_note=True,
        )
        db.session.add(note)
        db.session.commit()
    else:
        cur_rev = int(note.rev or 0)
        if rev is not None and int(rev) != cur_rev:
            return None, {
                "error": "Day note was updated in another session.",
                "current_note": {
                    "id": note.id,
                    "local_date": note.local_date,
                    "title": note.title or "",
                    "body_md": note.content_md or "",
                    "rev": cur_rev,
                    "mood": note.mood,
                    "energy": note.energy,
                    "updated_at": note.updated_at.isoformat() if note.updated_at else None,
                },
            }
        note.content_md = body_md or ""
        note.is_day_note = True
        note.rev = cur_rev + 1
        if title is not None:
            note.title = title.strip()[:160]
        if mood is not None:
            note.mood = mood
        if energy is not None:
            note.energy = energy
        note.updated_at = utcnow()
        db.session.commit()

    return {
        "note": {
            "id": note.id,
            "local_date": note.local_date,
            "title": note.title or "",
            "body_md": note.content_md or "",
            "rev": int(note.rev or 0),
            "mood": note.mood,
            "energy": note.energy,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        },
        "rev": int(note.rev or 0),
    }, None


def upsert_takeaway(
    user_id: int,
    q: Question,
    *,
    text: str | None = None,
    excluded: bool | None = None,
    pinned: bool | None = None,
) -> dict[str, Any]:
    tk = Takeaway.query.filter_by(user_id=user_id, question_id=q.id).first()
    if tk is None:
        init_txt, init_src = resolve_question_takeaway(
            author_field=q.takeaway,
            explanation=q.explanation,
            question_type=q.question_type,
            model_answer=q.model_answer,
            question_text=getattr(q, "text", None),
        )
        tk = Takeaway(
            user_id=user_id,
            question_id=q.id,
            text=init_txt,
            source="author" if init_src == "author" else "auto",
            excluded=False,
            pinned=False,
            got_it_count=0,
        )
        db.session.add(tk)

    if text is not None:
        tk.text = text.strip()[:300]
        tk.source = "user"
    if excluded is not None:
        tk.excluded = bool(excluded)
    if pinned is not None:
        tk.pinned = bool(pinned)
    tk.updated_at = utcnow()
    db.session.commit()
    return tk.to_dict()


def mark_takeaway_reviewed(user_id: int, q: Question, rating: str = "got_it") -> dict[str, Any]:
    tk = Takeaway.query.filter_by(user_id=user_id, question_id=q.id).first()
    if tk is None:
        init_txt, init_src = resolve_question_takeaway(
            author_field=q.takeaway,
            explanation=q.explanation,
            question_type=q.question_type,
            model_answer=q.model_answer,
            question_text=getattr(q, "text", None),
        )
        tk = Takeaway(
            user_id=user_id,
            question_id=q.id,
            text=init_txt,
            source="author" if init_src == "author" else "auto",
            got_it_count=0,
        )
        db.session.add(tk)

    now = utcnow()
    if rating == "got_it":
        tk.got_it_count = int(tk.got_it_count or 0) + 1
        idx = min(max(tk.got_it_count - 1, 0), len(REVIEW_INTERVALS_DAYS) - 1)
        tk.due_at = now + timedelta(days=REVIEW_INTERVALS_DAYS[idx])
    else:
        tk.due_at = now + timedelta(days=1)
    tk.last_reviewed_at = now
    tk.updated_at = now
    db.session.commit()
    return tk.to_dict()


def regenerate_day_takeaways(user: User, day_d: date) -> dict[str, Any]:
    """Recompute auto/author takeaways for a date without overwriting any user edits."""
    _cards, source_items, _starred, _skipped = _day_wrong_and_starred_questions(user, day_d)
    if not source_items:
        return {"updated": 0, "skipped_user_edits": 0}
    qids = [it["question"].id for it in source_items]
    saved_map = {
        t.question_id: t
        for t in Takeaway.query.filter(Takeaway.user_id == user.id, Takeaway.question_id.in_(qids)).all()
    }
    updated = 0
    preserved = 0
    now = utcnow()
    for it in source_items:
        q = it["question"]
        tk = saved_map.get(q.id)
        if tk and tk.source == "user":
            preserved += 1
            continue
        new_txt, new_src = resolve_question_takeaway(
            author_field=q.takeaway,
            explanation=q.explanation,
            question_type=q.question_type,
            model_answer=q.model_answer,
            question_text=getattr(q, "text", None),
        )
        if new_src == "none" and not new_txt:
            continue
        if tk is None:
            tk = Takeaway(
                user_id=user.id,
                question_id=q.id,
                text=new_txt,
                source="author" if new_src == "author" else "auto",
                updated_at=now,
            )
            db.session.add(tk)
        else:
            tk.text = new_txt
            tk.source = "author" if new_src == "author" else "auto"
            tk.updated_at = now
        updated += 1
    db.session.commit()
    return {"updated": updated, "skipped_user_edits": preserved}


def get_review_calendar(user: User, month_str: str | None = None) -> dict[str, Any]:
    """Return per-day activity dots (has_attempts, has_errors, has_stars, has_note) for a YYYY-MM month."""
    tz_name = user.timezone or "UTC"
    tz = get_zone(tz_name)
    today_d = to_local_date(utcnow(), tz)
    if month_str and _MONTH_RE.match(month_str.strip()):
        yy, mm = map(int, month_str.strip().split("-"))
    else:
        yy, mm = today_d.year, today_d.month
    if mm < 1 or mm > 12:
        yy, mm = today_d.year, today_d.month
    _, last_day = calendar.monthrange(yy, mm)
    start_d = date(yy, mm, 1)
    end_d = date(yy, mm, last_day)
    ym = f"{yy:04d}-{mm:02d}"

    # Submitted attempts in month using indexed (user_id, local_date) + any fallback attempts
    att_rows = (
        db.session.query(Attempt, Exam)
        .join(Exam, Attempt.exam_id == Exam.id)
        .filter(
            Attempt.user_id == user.id,
            Exam.deleted_at.is_(None),
            or_(
                and_(Attempt.local_date >= start_d, Attempt.local_date <= end_d),
                Attempt.local_date.is_(None),
            ),
        )
        .all()
    )
    month_atts: list[tuple[Attempt, str]] = []
    for att, _ex in att_rows:
        ld = attempt_local_date(att, tz_name)
        if start_d <= ld <= end_d:
            month_atts.append((att, ld.isoformat()))

    stats_map = _aggregate_attempt_stats([a.id for a, _ in month_atts])

    days: dict[str, dict[str, Any]] = {}

    def _slot(d_s: str) -> dict[str, Any]:
        if d_s not in days:
            days[d_s] = {
                "has_attempts": False,
                "has_errors": False,
                "has_stars": False,
                "has_note": False,
                "attempt_count": 0,
                "error_count": 0,
                "star_count": 0,
            }
        return days[d_s]

    for att, d_s in month_atts:
        sl = _slot(d_s)
        sl["has_attempts"] = True
        sl["attempt_count"] += 1
        err_c = int((stats_map.get(att.id) or {}).get("wrong") or 0)
        if err_c > 0:
            sl["has_errors"] = True
            sl["error_count"] += err_c

    # Starred questions falling in this month
    star_rows = (
        db.session.query(Question.starred_at, Exam.created_at)
        .join(Exam, Question.exam_id == Exam.id)
        .filter(
            Exam.user_id == user.id,
            Exam.deleted_at.is_(None),
            Question.deleted_at.is_(None),
            Question.starred.is_(True),
        )
        .all()
    )
    for st_at, ex_cr in star_rows:
        ld = to_local_date(st_at or ex_cr, tz)
        if start_d <= ld <= end_d:
            sl = _slot(ld.isoformat())
            sl["has_stars"] = True
            sl["star_count"] += 1

    # Day notes in this month
    note_dates = (
        db.session.query(ArenaDailyNote.local_date)
        .filter(
            ArenaDailyNote.user_id == user.id,
            ArenaDailyNote.local_date.like(f"{ym}-%"),
            func.length(func.trim(func.coalesce(ArenaDailyNote.content_md, ""))) > 0,
        )
        .distinct()
        .all()
    )
    for (d_s,) in note_dates:
        _slot(d_s)["has_note"] = True

    return {"month": ym, "days": days}
