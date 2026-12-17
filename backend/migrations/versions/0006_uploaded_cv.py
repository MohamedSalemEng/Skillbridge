"""Upload an existing CV (FR-10, UC-08): one PDF per student, stored in the database.

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "uploaded_cvs",
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("uploaded_cvs")
