"""Add JD intelligence fields to jobs table.

Revision ID: 20260526_job_intel
Revises: 20260525_matching_analytics_indexes
Create Date: 2026-05-26
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "20260526_job_intel"
down_revision = "20260525_matching_idx"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("optional_skills", JSONB, nullable=True, server_default="[]"))
    op.add_column("jobs", sa.Column("domains", JSONB, nullable=True, server_default="[]"))
    op.add_column("jobs", sa.Column("responsibilities", JSONB, nullable=True, server_default="[]"))
    op.add_column("jobs", sa.Column("education_requirements", JSONB, nullable=True, server_default="[]"))
    op.add_column("jobs", sa.Column("certification_requirements", JSONB, nullable=True, server_default="[]"))
    op.add_column("jobs", sa.Column("min_experience_years", sa.Float, nullable=True))
    op.add_column("jobs", sa.Column("domain_profile", sa.String(64), nullable=True, server_default="software"))
    op.add_column("jobs", sa.Column("jd_raw_text", sa.Text, nullable=True))
    op.add_column("jobs", sa.Column("jd_parsed", JSONB, nullable=True, server_default="{}"))


def downgrade() -> None:
    for col in [
        "jd_parsed", "jd_raw_text", "domain_profile", "min_experience_years",
        "certification_requirements", "education_requirements",
        "responsibilities", "domains", "optional_skills",
    ]:
        op.drop_column("jobs", col)
