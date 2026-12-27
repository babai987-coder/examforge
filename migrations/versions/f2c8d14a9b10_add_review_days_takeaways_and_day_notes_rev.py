"""Add attempts.local_date, questions.starred_at/takeaway, takeaways table, and arena_daily_notes.rev/is_day_note.

Revision ID: f2c8d14a9b10
Revises: e9b4f18a2c03
Create Date: 2026-12-27 11:30:00.000000
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import sqlalchemy as sa
from alembic import op

revision = "f2c8d14a9b10"
down_revision = "e9b4f18a2c03"
branch_labels = None
depends_on = None


def _get_zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (ZoneInfoNotFoundError, Exception):
        return ZoneInfo("UTC")


def _parse_dt(val) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    # 1. attempts.local_date + index
    att_cols = {c["name"] for c in insp.get_columns("attempts")}
    att_idx = {i["name"] for i in insp.get_indexes("attempts")}
    if "local_date" not in att_cols:
        op.add_column("attempts", sa.Column("local_date", sa.Date(), nullable=True))
    if "ix_attempts_local_date" not in att_idx:
        op.create_index("ix_attempts_local_date", "attempts", ["local_date"])
    if "ix_attempts_user_local_date" not in att_idx:
        op.create_index("ix_attempts_user_local_date", "attempts", ["user_id", "local_date"])

    # 2. questions.starred_at + index, questions.takeaway
    q_cols = {c["name"] for c in insp.get_columns("questions")}
    q_idx = {i["name"] for i in insp.get_indexes("questions")}
    if "starred_at" not in q_cols:
        op.add_column("questions", sa.Column("starred_at", sa.DateTime(), nullable=True))
    if "ix_questions_starred_at" not in q_idx:
        op.create_index("ix_questions_starred_at", "questions", ["starred_at"])
    if "takeaway" not in q_cols:
        op.add_column("questions", sa.Column("takeaway", sa.Text(), nullable=True))

    # 3. arena_daily_notes.rev + is_day_note (reused for Day Notes)
    if "arena_daily_notes" in existing_tables:
        dn_cols = {c["name"] for c in insp.get_columns("arena_daily_notes")}
        if "rev" not in dn_cols:
            op.add_column(
                "arena_daily_notes",
                sa.Column("rev", sa.Integer(), nullable=False, server_default="0"),
            )
        if "is_day_note" not in dn_cols:
            op.add_column(
                "arena_daily_notes",
                sa.Column("is_day_note", sa.Boolean(), nullable=False, server_default=sa.false()),
            )

    # 4. takeaways table
    if "takeaways" not in existing_tables:
        op.create_table(
            "takeaways",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column(
                "question_id",
                sa.Integer(),
                sa.ForeignKey("questions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("text", sa.Text(), nullable=False, server_default=""),
            sa.Column("source", sa.String(length=16), nullable=False, server_default="auto"),
            sa.Column("excluded", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("got_it_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_reviewed_at", sa.DateTime(), nullable=True),
            sa.Column("due_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("user_id", "question_id", name="uq_takeaway_user_question"),
        )
        op.create_index("ix_takeaways_user_id", "takeaways", ["user_id"])
        op.create_index("ix_takeaways_question_id", "takeaways", ["question_id"])
        op.create_index("ix_takeaways_due_at", "takeaways", ["due_at"])
        op.create_index("ix_takeaways_user_due", "takeaways", ["user_id", "due_at"])

    # 5. Backfill attempts.local_date for submitted attempts where NULL
    user_tz_map = {
        row[0]: _get_zone(row[1])
        for row in bind.execute(sa.text("SELECT id, timezone FROM users")).fetchall()
    }
    att_rows = bind.execute(
        sa.text("SELECT id, user_id, submitted_at FROM attempts WHERE status = 'submitted' AND local_date IS NULL AND submitted_at IS NOT NULL")
    ).fetchall()
    for aid, uid, sub_raw in att_rows:
        dt = _parse_dt(sub_raw)
        if dt is None:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        tz = user_tz_map.get(uid, ZoneInfo("UTC"))
        local_d = dt.astimezone(tz).date().isoformat()
        bind.execute(
            sa.text("UPDATE attempts SET local_date = :ld WHERE id = :aid"),
            {"ld": local_d, "aid": aid},
        )

    # 6. Backfill questions.starred_at for existing stars where NULL
    star_rows = bind.execute(
        sa.text(
            "SELECT q.id, e.created_at FROM questions q JOIN exams e ON q.exam_id = e.id "
            "WHERE q.starred = 1 AND q.starred_at IS NULL"
        )
    ).fetchall()
    for qid, exam_created in star_rows:
        latest_att_dt = bind.execute(
            sa.text(
                "SELECT COALESCE(a.submitted_at, a.started_at) AS ts "
                "FROM responses r JOIN attempts a ON r.attempt_id = a.id "
                "WHERE r.question_id = :qid AND COALESCE(a.submitted_at, a.started_at) IS NOT NULL "
                "ORDER BY a.submitted_at DESC, a.started_at DESC, a.id DESC LIMIT 1"
            ),
            {"qid": qid},
        ).fetchone()
        chosen_ts = latest_att_dt[0] if latest_att_dt and latest_att_dt[0] else exam_created
        if chosen_ts is not None:
            bind.execute(
                sa.text("UPDATE questions SET starred_at = :ts WHERE id = :qid"),
                {"ts": chosen_ts, "qid": qid},
            )


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    if "takeaways" in existing_tables:
        op.drop_table("takeaways")

    if "arena_daily_notes" in existing_tables:
        dn_cols = {c["name"] for c in insp.get_columns("arena_daily_notes")}
        if "is_day_note" in dn_cols:
            op.drop_column("arena_daily_notes", "is_day_note")
        if "rev" in dn_cols:
            op.drop_column("arena_daily_notes", "rev")

    q_cols = {c["name"] for c in insp.get_columns("questions")}
    q_idx = {i["name"] for i in insp.get_indexes("questions")}
    if "ix_questions_starred_at" in q_idx:
        op.drop_index("ix_questions_starred_at", table_name="questions")
    if "takeaway" in q_cols:
        op.drop_column("questions", "takeaway")
    if "starred_at" in q_cols:
        op.drop_column("questions", "starred_at")

    att_cols = {c["name"] for c in insp.get_columns("attempts")}
    att_idx = {i["name"] for i in insp.get_indexes("attempts")}
    if "ix_attempts_user_local_date" in att_idx:
        op.drop_index("ix_attempts_user_local_date", table_name="attempts")
    if "ix_attempts_local_date" in att_idx:
        op.drop_index("ix_attempts_local_date", table_name="attempts")
    if "local_date" in att_cols:
        op.drop_column("attempts", "local_date")

