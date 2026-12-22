"""Remove the Under review status; goal plans and check-ins; private calendar feed

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # "Under review" is no longer a status: those applications go back to Pending.
    op.execute("UPDATE applications SET status = 'pending' WHERE status = 'under_review'")

    # Goal plans, check-ins and reminders. Existing goals get their plan the first time they are opened.
    for col in ("checkin_reminded_at", "due_soon_reminded_at", "overdue_reminded_at"):
        op.add_column("learning_goals", sa.Column(col, sa.DateTime(timezone=True)))
    op.create_table(
        "goal_steps",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("goal_id", sa.Integer(), sa.ForeignKey("learning_goals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_goal_steps_goal_id", "goal_steps", ["goal_id"])
    op.create_table(
        "goal_checkins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("goal_id", sa.Integer(), sa.ForeignKey("learning_goals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mood", sa.String(10), nullable=False),
        sa.Column("note", sa.String(500)),
        sa.Column("reply", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_goal_checkins_goal_id", "goal_checkins", ["goal_id"])

    # Private calendar feed for Google Calendar and other calendar apps.
    op.add_column("users", sa.Column("calendar_token", sa.String(64), unique=True))


def downgrade() -> None:
    # Under review applications cannot be told apart again; Pending is valid in both versions.
    op.drop_column("users", "calendar_token")
    op.drop_table("goal_checkins")
    op.drop_table("goal_steps")
    for col in ("overdue_reminded_at", "due_soon_reminded_at", "checkin_reminded_at"):
        op.drop_column("learning_goals", col)
