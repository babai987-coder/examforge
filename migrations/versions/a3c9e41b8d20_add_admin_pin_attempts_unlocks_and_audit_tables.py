"""Add admin_pin_attempts, admin_unlocks, and admin_audit tables.

Revision ID: a3c9e41b8d20
Revises: 7b4e91c2a304
Create Date: 2026-12-03 02:55:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a3c9e41b8d20"
down_revision = "7b4e91c2a304"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "admin_pin_attempts" not in existing:
        op.create_table(
            "admin_pin_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("ip_hash", sa.String(length=64), nullable=False),
            sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_admin_pin_attempts_user_id", "admin_pin_attempts", ["user_id"])
        op.create_index("ix_admin_pin_attempts_ip_hash", "admin_pin_attempts", ["ip_hash"])
        op.create_index("ix_admin_pin_attempts_at", "admin_pin_attempts", ["at"])

    if "admin_unlocks" not in existing:
        op.create_table(
            "admin_unlocks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("last_used_at", sa.DateTime(), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("user_id", name="uq_admin_unlocks_user_id"),
            sa.UniqueConstraint("token_hash", name="uq_admin_unlocks_token_hash"),
        )
        op.create_index("ix_admin_unlocks_user_id", "admin_unlocks", ["user_id"], unique=True)
        op.create_index("ix_admin_unlocks_token_hash", "admin_unlocks", ["token_hash"], unique=True)

    if "admin_audit" not in existing:
        op.create_table(
            "admin_audit",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("action", sa.String(length=64), nullable=False),
            sa.Column("ip_hash", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_admin_audit_user_id", "admin_audit", ["user_id"])
        op.create_index("ix_admin_audit_action", "admin_audit", ["action"])
        op.create_index("ix_admin_audit_at", "admin_audit", ["at"])


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())
    if "admin_audit" in existing:
        op.drop_table("admin_audit")
    if "admin_unlocks" in existing:
        op.drop_table("admin_unlocks")
    if "admin_pin_attempts" in existing:
        op.drop_table("admin_pin_attempts")

