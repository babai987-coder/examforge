"""Add My Arena tables (subjects, topics, routines, tasks, time logs, goals, milestones, affirmations, vision, notes, achievements).

Revision ID: e9b4f18a2c03
Revises: d7e1a92c4f01
Create Date: 2026-12-07 10:45:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "e9b4f18a2c03"
down_revision = "d7e1a92c4f01"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "arena_subjects" not in existing:
        op.create_table(
            "arena_subjects",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("color", sa.String(length=24), nullable=False, server_default="#4f46e5"),
            sa.Column("icon", sa.String(length=40), nullable=False, server_default="bi-journal-bookmark"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_subjects_user_id", "arena_subjects", ["user_id"])
        op.create_index("ix_arena_subjects_user_arch", "arena_subjects", ["user_id", "archived"])

    if "arena_topics" not in existing:
        op.create_table(
            "arena_topics",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("arena_subjects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("parent_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="not_started"),
            sa.Column("confidence", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("est_minutes", sa.Integer(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_topics_user_id", "arena_topics", ["user_id"])
        op.create_index("ix_arena_topics_subject_id", "arena_topics", ["subject_id"])
        op.create_index("ix_arena_topics_parent_id", "arena_topics", ["parent_id"])
        op.create_index("ix_arena_topics_user_subj", "arena_topics", ["user_id", "subject_id"])

    if "arena_routines" not in existing:
        op.create_table(
            "arena_routines",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True),
            sa.Column("topic_id", sa.Integer(), sa.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True),
            sa.Column("recurrence", sa.String(length=24), nullable=False, server_default="daily"),
            sa.Column("days_mask", sa.String(length=32), nullable=False, server_default="0,1,2,3,4,5,6"),
            sa.Column("est_minutes", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("priority", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_routines_user_id", "arena_routines", ["user_id"])

    if "arena_tasks" not in existing:
        op.create_table(
            "arena_tasks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("routine_id", sa.Integer(), sa.ForeignKey("arena_routines.id", ondelete="SET NULL"), nullable=True),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True),
            sa.Column("topic_id", sa.Integer(), sa.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(length=240), nullable=False),
            sa.Column("date", sa.String(length=10), nullable=False),
            sa.Column("due_at", sa.String(length=32), nullable=True),
            sa.Column("est_minutes", sa.Integer(), nullable=True),
            sa.Column("actual_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("priority", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="todo"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("done_at", sa.DateTime(), nullable=True),
            sa.Column("carry_over_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("routine_id", "date", name="uq_arena_tasks_routine_date"),
        )
        op.create_index("ix_arena_tasks_user_id", "arena_tasks", ["user_id"])
        op.create_index("ix_arena_tasks_user_date", "arena_tasks", ["user_id", "date", "status"])

    if "arena_time_logs" not in existing:
        op.create_table(
            "arena_time_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("arena_tasks.id", ondelete="SET NULL"), nullable=True),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("arena_subjects.id", ondelete="SET NULL"), nullable=True),
            sa.Column("topic_id", sa.Integer(), sa.ForeignKey("arena_topics.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source", sa.String(length=24), nullable=False, server_default="manual"),
            sa.Column("started_at", sa.DateTime(), nullable=False),
            sa.Column("ended_at", sa.DateTime(), nullable=True),
            sa.Column("duration_sec", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("note", sa.String(length=300), nullable=False, server_default=""),
            sa.Column("local_date", sa.String(length=10), nullable=False),
        )
        op.create_index("ix_arena_time_logs_user_id", "arena_time_logs", ["user_id"])
        op.create_index("ix_arena_time_logs_task_id", "arena_time_logs", ["task_id"])
        op.create_index("ix_arena_time_logs_subject_id", "arena_time_logs", ["subject_id"])
        op.create_index("ix_arena_time_logs_active", "arena_time_logs", ["active"])
        op.create_index("ix_arena_time_logs_local_date", "arena_time_logs", ["local_date"])
        op.create_index("ix_arena_timelogs_user_date", "arena_time_logs", ["user_id", "local_date"])

    if "arena_goals" not in existing:
        op.create_table(
            "arena_goals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("why", sa.String(length=400), nullable=False, server_default=""),
            sa.Column("category", sa.String(length=40), nullable=False, server_default="Exam"),
            sa.Column("target_date", sa.String(length=10), nullable=True),
            sa.Column("metric_type", sa.String(length=40), nullable=False, server_default="manual"),
            sa.Column("target_value", sa.Float(), nullable=False, server_default="100.0"),
            sa.Column("current_value", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("achieved_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_goals_user_id", "arena_goals", ["user_id"])
        op.create_index("ix_arena_goals_user_status", "arena_goals", ["user_id", "status"])

    if "arena_milestones" not in existing:
        op.create_table(
            "arena_milestones",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("goal_id", sa.Integer(), sa.ForeignKey("arena_goals.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("done", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("done_at", sa.DateTime(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        )
        op.create_index("ix_arena_milestones_user_id", "arena_milestones", ["user_id"])
        op.create_index("ix_arena_milestones_goal_id", "arena_milestones", ["goal_id"])

    if "arena_affirmations" not in existing:
        op.create_table(
            "arena_affirmations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("text", sa.String(length=400), nullable=False),
            sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("repeat_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_affirmations_user_id", "arena_affirmations", ["user_id"])

    if "arena_affirmation_logs" not in existing:
        op.create_table(
            "arena_affirmation_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("affirmation_id", sa.Integer(), sa.ForeignKey("arena_affirmations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("local_date", sa.String(length=10), nullable=False),
            sa.Column("count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("logged_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("user_id", "affirmation_id", "local_date", name="uq_arena_afflog_user_aff_date"),
        )
        op.create_index("ix_arena_affirmation_logs_user_id", "arena_affirmation_logs", ["user_id"])
        op.create_index("ix_arena_affirmation_logs_affirmation_id", "arena_affirmation_logs", ["affirmation_id"])
        op.create_index("ix_arena_affirmation_logs_local_date", "arena_affirmation_logs", ["local_date"])

    if "arena_vision_items" not in existing:
        op.create_table(
            "arena_vision_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("caption", sa.String(length=300), nullable=False, server_default=""),
            sa.Column("image_key", sa.String(length=120), nullable=True),
            sa.Column("image_url", sa.String(length=300), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_vision_items_user_id", "arena_vision_items", ["user_id"])

    if "arena_daily_notes" not in existing:
        op.create_table(
            "arena_daily_notes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("local_date", sa.String(length=10), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
            sa.Column("content_md", sa.Text(), nullable=False, server_default=""),
            sa.Column("mood", sa.Integer(), nullable=True),
            sa.Column("energy", sa.Integer(), nullable=True),
            sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("linked_error_ids_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("attachments_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_arena_daily_notes_user_id", "arena_daily_notes", ["user_id"])
        op.create_index("ix_arena_daily_notes_local_date", "arena_daily_notes", ["local_date"])
        op.create_index("ix_arena_daily_notes_user_date", "arena_daily_notes", ["user_id", "local_date"])

    if "arena_achievements" not in existing:
        op.create_table(
            "arena_achievements",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("code", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False),
            sa.Column("description", sa.String(length=240), nullable=False, server_default=""),
            sa.Column("earned_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("user_id", "code", name="uq_arena_ach_user_code"),
        )
        op.create_index("ix_arena_achievements_user_id", "arena_achievements", ["user_id"])


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())
    if bind.dialect.name == "sqlite":
        op.execute("PRAGMA foreign_keys=OFF")

    for tbl in (
        "arena_achievements",
        "arena_daily_notes",
        "arena_vision_items",
        "arena_affirmation_logs",
        "arena_affirmations",
        "arena_milestones",
        "arena_goals",
        "arena_time_logs",
        "arena_tasks",
        "arena_routines",
        "arena_topics",
        "arena_subjects",
    ):
        if tbl in existing:
            op.drop_table(tbl)

