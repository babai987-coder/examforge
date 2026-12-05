"""Add user_sessions, login_events, user timestamps, and admin_audit target fields.

Revision ID: c4d8f20e9b11
Revises: a3c9e41b8d20
Create Date: 2026-12-05 23:25:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c4d8f20e9b11"
down_revision = "a3c9e41b8d20"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "users" in existing:
        user_cols = {c["name"] for c in insp.get_columns("users")}
        with op.batch_alter_table("users") as batch_op:
            if "last_login_at" not in user_cols:
                batch_op.add_column(sa.Column("last_login_at", sa.DateTime(), nullable=True))
            if "last_seen_at" not in user_cols:
                batch_op.add_column(sa.Column("last_seen_at", sa.DateTime(), nullable=True))
        user_idx = {ix["name"] for ix in insp.get_indexes("users")}
        if "ix_users_last_login_at" not in user_idx:
            op.create_index("ix_users_last_login_at", "users", ["last_login_at"])
        if "ix_users_last_seen_at" not in user_idx:
            op.create_index("ix_users_last_seen_at", "users", ["last_seen_at"])

    if "admin_audit" in existing:
        audit_cols = {c["name"] for c in insp.get_columns("admin_audit")}
        with op.batch_alter_table("admin_audit") as batch_op:
            if "target_user_id" not in audit_cols:
                batch_op.add_column(sa.Column("target_user_id", sa.Integer(), nullable=True))
            if "target_username" not in audit_cols:
                batch_op.add_column(sa.Column("target_username", sa.String(length=80), nullable=True))
        audit_idx = {ix["name"] for ix in insp.get_indexes("admin_audit")}
        if "ix_admin_audit_target_user_id" not in audit_idx:
            op.create_index("ix_admin_audit_target_user_id", "admin_audit", ["target_user_id"])

    if "user_sessions" not in existing:
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("sid_hash", sa.String(length=64), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(), nullable=False),
            sa.Column("ended_at", sa.DateTime(), nullable=True),
            sa.Column("ended_reason", sa.String(length=40), nullable=True),
            sa.Column("device_label", sa.String(length=60), nullable=False, server_default="Unknown device"),
            sa.UniqueConstraint("sid_hash", name="uq_user_sessions_sid_hash"),
        )
        op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
        op.create_index("ix_user_sessions_sid_hash", "user_sessions", ["sid_hash"], unique=True)
        op.create_index("ix_user_sessions_created_at", "user_sessions", ["created_at"])
        op.create_index("ix_user_sessions_last_seen_at", "user_sessions", ["last_seen_at"])
        op.create_index("ix_user_sessions_ended_at", "user_sessions", ["ended_at"])

    if "login_events" not in existing:
        op.create_table(
            "login_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("username_tried", sa.String(length=80), nullable=False),
            sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("at", sa.DateTime(), nullable=False),
            sa.Column("ip_hash", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("device_label", sa.String(length=60), nullable=False, server_default="Unknown device"),
        )
        op.create_index("ix_login_events_user_id", "login_events", ["user_id"])
        op.create_index("ix_login_events_username_tried", "login_events", ["username_tried"])
        op.create_index("ix_login_events_at", "login_events", ["at"])


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "login_events" in existing:
        op.drop_table("login_events")
    if "user_sessions" in existing:
        op.drop_table("user_sessions")
    if "admin_audit" in existing:
        audit_cols = {c["name"] for c in insp.get_columns("admin_audit")}
        with op.batch_alter_table("admin_audit") as batch_op:
            if "target_username" in audit_cols:
                batch_op.drop_column("target_username")
            if "target_user_id" in audit_cols:
                batch_op.drop_column("target_user_id")
    if "users" in existing:
        user_cols = {c["name"] for c in insp.get_columns("users")}
        with op.batch_alter_table("users") as batch_op:
            if "last_seen_at" in user_cols:
                batch_op.drop_column("last_seen_at")
            if "last_login_at" in user_cols:
                batch_op.drop_column("last_login_at")

