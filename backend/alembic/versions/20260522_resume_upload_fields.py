"""Add resume upload and parsing fields.

Revision ID: 20260522_resume_upload
Revises:
Create Date: 2026-05-22
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260522_resume_upload"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "resumes",
        sa.Column("original_filename", sa.String(512), nullable=False, server_default=""),
    )
    op.add_column("resumes", sa.Column("file_type", sa.String(16), nullable=False, server_default="pdf"))
    op.add_column("resumes", sa.Column("phone", sa.String(32), nullable=True))
    op.add_column("resumes", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("resumes", sa.Column("status", sa.String(32), nullable=False, server_default="uploaded"))
    op.add_column(
        "resumes",
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.alter_column("resumes", "original_filename", server_default=None)
    op.alter_column("resumes", "file_type", server_default=None)
    op.alter_column("resumes", "status", server_default=None)


def downgrade() -> None:
    op.drop_column("resumes", "uploaded_at")
    op.drop_column("resumes", "status")
    op.drop_column("resumes", "phone")
    op.drop_column("resumes", "page_count")
    op.drop_column("resumes", "file_type")
    op.drop_column("resumes", "original_filename")
