"""Workplace reviews: when an application was accepted, and the reviews themselves.

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))
    # Applications that are already Accepted get a start date so their review window can be counted.
    op.execute("UPDATE applications SET accepted_at = updated_at WHERE status = 'accepted'")
    op.create_table(
        "reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("employer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("would_recommend", sa.Boolean(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
    )
    op.create_index("ix_reviews_employer_id", "reviews", ["employer_id"])


def downgrade() -> None:
    op.drop_index("ix_reviews_employer_id", table_name="reviews")
    op.drop_table("reviews")
    op.drop_column("applications", "accepted_at")
