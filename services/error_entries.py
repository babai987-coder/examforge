"""Shared wrong-attempt filtering and cleanup helpers for ErrorEntry."""

from __future__ import annotations

from sqlalchemy import and_, func, or_

from models import Attempt, ErrorEntry, Response, db


def response_has_attempt(resp: Response | None) -> bool:
    """Return True only when a Response carries an actual submitted answer (not skipped/unsolved)."""
    if resp is None:
        return False
    if (resp.chosen_option or "").strip():
        return True
    if (resp.answer_text or "").strip():
        return True
    raw_att = (getattr(resp, "answer_attachments_json", None) or "").strip()
    return bool(raw_att and raw_att != "[]")


def apply_wrong_attempt_error_filter(query):
    """Restrict ErrorEntry queries to actual wrong attempts (exclude skipped/unsolved responses)."""
    attempted_expr = or_(
        func.length(func.trim(func.coalesce(Response.chosen_option, ""))) > 0,
        func.length(func.trim(func.coalesce(Response.answer_text, ""))) > 0,
        and_(
            Response.answer_attachments_json.isnot(None),
            Response.answer_attachments_json != "",
            Response.answer_attachments_json != "[]",
        ),
    )
    return query.outerjoin(
        Response,
        and_(
            Response.attempt_id == ErrorEntry.attempt_id,
            Response.question_id == ErrorEntry.question_id,
        ),
    ).filter(
        or_(
            Response.id.is_(None),
            and_(Response.is_correct.is_(False), attempted_expr),
        )
    )


def purge_unsolved_error_entries() -> int:
    """Remove stored ErrorEntry rows whose linked source attempt response was skipped/unsolved or correct."""
    removed = 0
    entries = ErrorEntry.query.all()
    if not entries:
        return 0

    pairs: set[tuple[int, int]] = set()
    for err in entries:
        if err.attempt_id:
            pairs.add((err.attempt_id, err.question_id))
        if err.last_attempt_id:
            pairs.add((err.last_attempt_id, err.question_id))

    att_ids = list({p[0] for p in pairs})
    q_ids = list({p[1] for p in pairs})
    resp_map: dict[tuple[int, int], Response] = {}
    if att_ids and q_ids:
        for resp in Response.query.filter(
            Response.attempt_id.in_(att_ids),
            Response.question_id.in_(q_ids),
        ).all():
            resp_map[(resp.attempt_id, resp.question_id)] = resp

    retry_map: dict[int, bool] = {}
    if att_ids:
        for aid, is_retry in db.session.query(Attempt.id, Attempt.is_retry).filter(Attempt.id.in_(att_ids)).all():
            retry_map[aid] = bool(is_retry)

    starred_qids: set[int] = set()
    if q_ids:
        from models import Question

        starred_qids = {
            qid for (qid,) in db.session.query(Question.id).filter(Question.id.in_(q_ids), Question.starred.is_(True)).all()
        }

    for err in entries:
        if err.question_id in starred_qids:
            continue
        orig_resp = resp_map.get((err.attempt_id, err.question_id))
        if orig_resp is None:
            continue
        if orig_resp.is_correct is False and response_has_attempt(orig_resp):
            continue

        # Check if last_attempt_id is a non-retry wrong attempt we can preserve
        if err.last_attempt_id and err.last_attempt_id != err.attempt_id and not retry_map.get(err.last_attempt_id, False):
            last_resp = resp_map.get((err.last_attempt_id, err.question_id))
            if last_resp is not None and last_resp.is_correct is False and response_has_attempt(last_resp):
                err.attempt_id = err.last_attempt_id
                continue

        db.session.delete(err)
        removed += 1

    return removed
