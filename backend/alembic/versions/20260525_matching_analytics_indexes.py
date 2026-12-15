"""Indexes for semantic matching and recruiter analytics queries.

Revision ID: 20260525_matching_idx
Revises: 20260524_ontology
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20260525_matching_idx"
down_revision: Union[str, None] = "20260524_ontology"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_screening_results_match_score",
        "screening_results",
        ["match_score"],
        unique=False,
    )
    op.create_index(
        "ix_screening_results_job_score",
        "screening_results",
        ["job_id", "match_score"],
        unique=False,
    )
    op.create_index(
        "ix_resume_skills_inferred",
        "resume_skills",
        ["inferred"],
        unique=False,
    )
    op.create_index(
        "ix_resumes_confidence_score",
        "resumes",
        ["confidence_score"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_resumes_confidence_score", table_name="resumes")
    op.drop_index("ix_resume_skills_inferred", table_name="resume_skills")
    op.drop_index("ix_screening_results_job_score", table_name="screening_results")
    op.drop_index("ix_screening_results_match_score", table_name="screening_results")
