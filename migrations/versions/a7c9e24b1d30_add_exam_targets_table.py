"""Add owner-only exam_targets table for Dashboard Countdown & rule-based study planner.

Revision ID: a7c9e24b1d30
Revises: f2c8d14a9b10
Create Date: 2026-12-27 14:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a7c9e24b1d30"
down_revision = "f2c8d14a9b10"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("exam_targets"):
        op.create_table(
            "exam_targets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("exam_date", sa.Date(), nullable=False),
            sa.Column("target_metric", sa.String(length=16), nullable=False, server_default="percent"),
            sa.Column("target_value", sa.Float(), nullable=False, server_default="80.0"),
            sa.Column("daily_questions_goal", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("daily_hours_goal", sa.Float(), nullable=False, server_default="2.0"),
            sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    existing_idx = {ix["name"] for ix in insp.get_indexes("exam_targets")} if insp.has_table("exam_targets") else set()
    if "ix_exam_targets_user_id" not in existing_idx:
        op.create_index("ix_exam_targets_user_id", "exam_targets", ["user_id"])
    if "ix_exam_targets_user_active_pinned" not in existing_idx:
        op.create_index(
            "ix_exam_targets_user_active_pinned",
            "exam_targets",
            ["user_id", "active", "pinned", "exam_date"],
        )


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("exam_targets"):
        op.drop_table("exam_targets")

