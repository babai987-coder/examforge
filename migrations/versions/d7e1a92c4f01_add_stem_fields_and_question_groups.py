"""Add STEM Question fields, written Response fields, and question_groups table.

Revision ID: d7e1a92c4f01
Revises: c4d8f20e9b11
Create Date: 2026-12-06 01:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "d7e1a92c4f01"
down_revision = "c4d8f20e9b11"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "question_groups" not in existing:
        op.create_table(
            "question_groups",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("exam_id", sa.Integer(), sa.ForeignKey("exams.id"), nullable=False),
            sa.Column("group_key", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=True),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("content_format", sa.String(length=10), nullable=False, server_default="md"),
            sa.Column("figures_json", sa.Text(), nullable=False, server_default="[]"),
            sa.UniqueConstraint("exam_id", "group_key", name="uq_question_groups_exam_key"),
        )
        op.create_index("ix_question_groups_exam_id", "question_groups", ["exam_id"])

    if "questions" in existing:
        q_cols = {c["name"] for c in insp.get_columns("questions")}
        with op.batch_alter_table("questions") as batch_op:
            if "content_format" not in q_cols:
                batch_op.add_column(sa.Column("content_format", sa.String(length=10), nullable=False, server_default="plain"))
            if "topic_path" not in q_cols:
                batch_op.add_column(sa.Column("topic_path", sa.String(length=300), nullable=True))
            if "tags_json" not in q_cols:
                batch_op.add_column(sa.Column("tags_json", sa.Text(), nullable=False, server_default="[]"))
            if "year" not in q_cols:
                batch_op.add_column(sa.Column("year", sa.Integer(), nullable=True))
            if "source" not in q_cols:
                batch_op.add_column(sa.Column("source", sa.String(length=200), nullable=True))
            if "model_answer" not in q_cols:
                batch_op.add_column(sa.Column("model_answer", sa.Text(), nullable=True))
            if "rubric_json" not in q_cols:
                batch_op.add_column(sa.Column("rubric_json", sa.Text(), nullable=False, server_default="[]"))
            if "word_min" not in q_cols:
                batch_op.add_column(sa.Column("word_min", sa.Integer(), nullable=True))
            if "word_max" not in q_cols:
                batch_op.add_column(sa.Column("word_max", sa.Integer(), nullable=True))
            if "figures_json" not in q_cols:
                batch_op.add_column(sa.Column("figures_json", sa.Text(), nullable=False, server_default="[]"))
            if "group_id" not in q_cols:
                batch_op.add_column(sa.Column("group_id", sa.String(length=64), nullable=True))
        q_idx = {ix["name"] for ix in insp.get_indexes("questions")}
        for col, ix_name in (
            ("topic_path", "ix_questions_topic_path"),
            ("year", "ix_questions_year"),
            ("group_id", "ix_questions_group_id"),
        ):
            if ix_name not in q_idx:
                op.create_index(ix_name, "questions", [col])

    if "responses" in existing:
        r_cols = {c["name"] for c in insp.get_columns("responses")}
        with op.batch_alter_table("responses") as batch_op:
            if "answer_text" not in r_cols:
                batch_op.add_column(sa.Column("answer_text", sa.Text(), nullable=True))
            if "self_scores_json" not in r_cols:
                batch_op.add_column(sa.Column("self_scores_json", sa.Text(), nullable=False, server_default="[]"))
            if "review_status" not in r_cols:
                batch_op.add_column(sa.Column("review_status", sa.String(length=20), nullable=False, server_default="na"))
            if "marks_awarded" not in r_cols:
                batch_op.add_column(sa.Column("marks_awarded", sa.Float(), nullable=True))
            if "answer_attachments_json" not in r_cols:
                batch_op.add_column(sa.Column("answer_attachments_json", sa.Text(), nullable=False, server_default="[]"))


def downgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())
    is_sqlite = bind.dialect.name == "sqlite"
    if is_sqlite:
        op.execute("PRAGMA foreign_keys=OFF")

    if "responses" in existing:
        r_cols = {c["name"] for c in insp.get_columns("responses")}
        with op.batch_alter_table("responses") as batch_op:
            for col in ("answer_attachments_json", "marks_awarded", "review_status", "self_scores_json", "answer_text"):
                if col in r_cols:
                    batch_op.drop_column(col)

    if "questions" in existing:
        q_idx = {ix["name"] for ix in insp.get_indexes("questions")}
        for ix_name in ("ix_questions_group_id", "ix_questions_year", "ix_questions_topic_path"):
            if ix_name in q_idx:
                op.drop_index(ix_name, table_name="questions")
        q_cols = {c["name"] for c in insp.get_columns("questions")}
        with op.batch_alter_table("questions") as batch_op:
            for col in (
                "group_id",
                "figures_json",
                "word_max",
                "word_min",
                "rubric_json",
                "model_answer",
                "source",
                "year",
                "tags_json",
                "topic_path",
                "content_format",
            ):
                if col in q_cols:
                    batch_op.drop_column(col)

    if "question_groups" in existing:
        op.drop_table("question_groups")

    if is_sqlite:
        op.execute("PRAGMA foreign_keys=ON")
