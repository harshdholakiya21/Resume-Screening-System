"""Recruiter-grade resume intelligence — hybrid JSONB + normalized tables.

Revision ID: 20260523_intelligence
Revises: 20260522_resume_upload
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260523_intelligence"
down_revision: Union[str, None] = "20260522_resume_upload"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- Expand resumes root table ---
    op.add_column("resumes", sa.Column("location", sa.String(255), nullable=True))
    op.add_column("resumes", sa.Column("linkedin_url", sa.String(512), nullable=True))
    op.add_column("resumes", sa.Column("github_url", sa.String(512), nullable=True))
    op.add_column("resumes", sa.Column("portfolio_url", sa.String(512), nullable=True))
    op.add_column("resumes", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("resumes", sa.Column("resume_text", sa.Text(), nullable=True))
    op.add_column("resumes", sa.Column("confidence_score", sa.Float(), nullable=True))
    op.add_column(
        "resumes",
        sa.Column("domains", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "resumes",
        sa.Column("extracted_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    # Backfill resume_text from raw_text for existing rows
    op.execute("UPDATE resumes SET resume_text = raw_text WHERE resume_text IS NULL AND raw_text IS NOT NULL")

    op.create_index("ix_resumes_candidate_name", "resumes", ["candidate_name"], unique=False)
    op.create_index("ix_resumes_email", "resumes", ["email"], unique=False)

    # --- Normalized child tables ---
    op.create_table(
        "resume_education",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("degree", sa.String(255), nullable=True),
        sa.Column("specialization", sa.String(255), nullable=True),
        sa.Column("institution", sa.String(512), nullable=True),
        sa.Column("cgpa", sa.String(32), nullable=True),
        sa.Column("start_year", sa.String(16), nullable=True),
        sa.Column("end_year", sa.String(16), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_education_resume_id", "resume_education", ["resume_id"])

    op.create_table(
        "resume_experience",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("company_name", sa.String(512), nullable=True),
        sa.Column("role", sa.String(255), nullable=True),
        sa.Column("duration", sa.String(128), nullable=True),
        sa.Column("start_date", sa.String(64), nullable=True),
        sa.Column("end_date", sa.String(64), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("technologies", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_experience_resume_id", "resume_experience", ["resume_id"])
    op.create_index("ix_resume_experience_company_name", "resume_experience", ["company_name"])
    op.create_index(
        "ix_resume_experience_technologies_gin",
        "resume_experience",
        ["technologies"],
        unique=False,
        postgresql_using="gin",
    )

    op.create_table(
        "resume_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("project_name", sa.String(512), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("technologies", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("github_link", sa.String(512), nullable=True),
        sa.Column("live_link", sa.String(512), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_projects_resume_id", "resume_projects", ["resume_id"])
    op.create_index(
        "ix_resume_projects_technologies_gin",
        "resume_projects",
        ["technologies"],
        unique=False,
        postgresql_using="gin",
    )

    op.create_table(
        "resume_certifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("certificate_name", sa.String(512), nullable=True),
        sa.Column("issuer", sa.String(255), nullable=True),
        sa.Column("issue_date", sa.String(64), nullable=True),
        sa.Column("skills", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_certifications_resume_id", "resume_certifications", ["resume_id"])

    op.create_table(
        "resume_achievements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(512), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("achievement_type", sa.String(64), nullable=True),
        sa.Column("rank", sa.String(64), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_achievements_resume_id", "resume_achievements", ["resume_id"])

    op.create_table(
        "resume_skills",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("skill_name", sa.String(128), nullable=False),
        sa.Column("skill_category", sa.String(64), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_skills_resume_id", "resume_skills", ["resume_id"])
    op.create_index("ix_resume_skills_skill_name", "resume_skills", ["skill_name"])
    op.create_index("ix_resume_skills_category", "resume_skills", ["skill_category"])

    op.create_table(
        "resume_domains",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=False),
        sa.Column("domain_name", sa.String(128), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resume_domains_resume_id", "resume_domains", ["resume_id"])
    op.create_index("ix_resume_domains_domain_name", "resume_domains", ["domain_name"])


def downgrade() -> None:
    op.drop_table("resume_domains")
    op.drop_table("resume_skills")
    op.drop_table("resume_achievements")
    op.drop_table("resume_certifications")
    op.drop_table("resume_projects")
    op.drop_table("resume_experience")
    op.drop_table("resume_education")

    op.drop_index("ix_resumes_email", table_name="resumes")
    op.drop_index("ix_resumes_candidate_name", table_name="resumes")
    op.drop_column("resumes", "extracted_details")
    op.drop_column("resumes", "domains")
    op.drop_column("resumes", "confidence_score")
    op.drop_column("resumes", "resume_text")
    op.drop_column("resumes", "summary")
    op.drop_column("resumes", "portfolio_url")
    op.drop_column("resumes", "github_url")
    op.drop_column("resumes", "linkedin_url")
    op.drop_column("resumes", "location")
