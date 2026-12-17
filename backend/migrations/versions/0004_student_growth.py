"""Part A, student growth: skill levels and history, minimum levels on listings, learning goals,
career roadmaps, portfolio items and the public portfolio link.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Proficiency levels. Existing student skills start at Intermediate; existing listings require Beginner,
    # so every existing match score stays exactly the same.
    op.add_column("student_skills", sa.Column("level", sa.SmallInteger(), server_default="2", nullable=False))
    op.create_check_constraint("ck_student_skill_level", "student_skills", "level BETWEEN 1 AND 4")
    op.add_column("opportunity_skills", sa.Column("min_level", sa.SmallInteger(), server_default="1", nullable=False))
    op.create_check_constraint("ck_opportunity_skill_min_level", "opportunity_skills", "min_level BETWEEN 1 AND 4")

    op.create_table(
        "skill_level_changes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.SmallInteger(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_skill_level_changes_student_skill", "skill_level_changes", ["student_id", "skill_id"])
    # Starting point of every skill's history.
    op.execute(
        "INSERT INTO skill_level_changes (student_id, skill_id, level) SELECT student_id, skill_id, level FROM student_skills"
    )

    op.create_table(
        "learning_goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_level", sa.SmallInteger(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("student_id", "skill_id", name="uq_learning_goal_student_skill"),
        sa.CheckConstraint("target_level BETWEEN 1 AND 4", name="ck_learning_goal_level"),
    )

    op.create_table(
        "careers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False),
    )
    op.create_table(
        "career_skills",
        sa.Column("career_id", sa.Integer(), sa.ForeignKey("careers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("stage", sa.SmallInteger(), nullable=False),
        sa.Column("target_level", sa.SmallInteger(), nullable=False),
    )
    op.create_table(
        "project_ideas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("career_id", sa.Integer(), sa.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
    )

    op.add_column("student_profiles", sa.Column("career_id", sa.Integer(), sa.ForeignKey("careers.id", ondelete="SET NULL"), nullable=True))
    op.add_column("student_profiles", sa.Column("portfolio_public", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("student_profiles", sa.Column("portfolio_slug", sa.String(40), nullable=True, unique=True))

    for name, cols in {
        "portfolio_projects": [
            sa.Column("title", sa.String(150), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("link", sa.String(255), nullable=True),
            sa.Column("skills_used", sa.String(300), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
        ],
        "certificates": [
            sa.Column("name", sa.String(150), nullable=False),
            sa.Column("issuer", sa.String(150), nullable=False),
            sa.Column("issued_on", sa.Date(), nullable=True),
            sa.Column("link", sa.String(255), nullable=True),
        ],
        "experiences": [
            sa.Column("role", sa.String(120), nullable=False),
            sa.Column("organization", sa.String(150), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
        ],
    }.items():
        op.create_table(
            name,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.user_id", ondelete="CASCADE"), nullable=False),
            *cols,
        )
        op.create_index(f"ix_{name}_student_id", name, ["student_id"])


def downgrade() -> None:
    for name in ("experiences", "certificates", "portfolio_projects"):
        op.drop_index(f"ix_{name}_student_id", table_name=name)
        op.drop_table(name)
    op.drop_column("student_profiles", "portfolio_slug")
    op.drop_column("student_profiles", "portfolio_public")
    op.drop_column("student_profiles", "career_id")
    op.drop_table("project_ideas")
    op.drop_table("career_skills")
    op.drop_table("careers")
    op.drop_table("learning_goals")
    op.drop_index("ix_skill_level_changes_student_skill", table_name="skill_level_changes")
    op.drop_table("skill_level_changes")
    op.drop_constraint("ck_opportunity_skill_min_level", "opportunity_skills")
    op.drop_column("opportunity_skills", "min_level")
    op.drop_constraint("ck_student_skill_level", "student_skills")
    op.drop_column("student_skills", "level")
