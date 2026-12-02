"""Add Question source_number, answer_source and Exam key_meta_json.

Revision ID: 7b4e91c2a304
Revises: 1852ef034c16
Create Date: 2026-12-03 01:32:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "7b4e91c2a304"
down_revision = "1852ef034c16"
branch_labels = None
depends_on = None


def _col_names(table: str) -> set[str]:
    bind = op.get_bind()
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade():
    op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        q_cols = _col_names("questions")
        with op.batch_alter_table("questions") as batch_op:
            if "source_number" not in q_cols:
                batch_op.add_column(sa.Column("source_number", sa.Integer(), nullable=True))
            if "answer_source" not in q_cols:
                batch_op.add_column(
                    sa.Column("answer_source", sa.String(length=40), nullable=False, server_default="manual")
                )
        e_cols = _col_names("exams")
        with op.batch_alter_table("exams") as batch_op:
            if "key_meta_json" not in e_cols:
                batch_op.add_column(
                    sa.Column("key_meta_json", sa.Text(), nullable=False, server_default="{}")
                )
    finally:
        op.execute(sa.text("PRAGMA foreign_keys=ON"))


def downgrade():
    op.execute(sa.text("PRAGMA foreign_keys=OFF"))
    try:
        e_cols = _col_names("exams")
        if "key_meta_json" in e_cols:
            with op.batch_alter_table("exams") as batch_op:
                batch_op.drop_column("key_meta_json")
        q_cols = _col_names("questions")
        with op.batch_alter_table("questions") as batch_op:
            if "answer_source" in q_cols:
                batch_op.drop_column("answer_source")
            if "source_number" in q_cols:
                batch_op.drop_column("source_number")
    finally:
        op.execute(sa.text("PRAGMA foreign_keys=ON"))

