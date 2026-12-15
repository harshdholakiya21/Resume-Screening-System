"""MIND ontology master_skills + resume_skills ontology columns.

Revision ID: 20260524_ontology
Revises: 20260523_intelligence
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision: str = "20260524_ontology"
down_revision: Union[str, None] = "20260523_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(insp, name: str) -> bool:
    return name in insp.get_table_names()


def _column_exists(insp, table: str, column: str) -> bool:
    return column in {c["name"] for c in insp.get_columns(table)}


def _index_exists(insp, table: str, index_name: str) -> bool:
    return index_name in {idx["name"] for idx in insp.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if not _table_exists(insp, "master_skills"):
        op.create_table(
            "master_skills",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("canonical_name", sa.String(256), nullable=False),
            sa.Column("aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("skill_types", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("technical_domains", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("implied_skills", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("conceptual_aspects", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("source", sa.String(64), nullable=False, server_default="mind_ontology"),
            sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("canonical_name"),
        )

    insp = inspect(bind)
    if _table_exists(insp, "master_skills") and not _index_exists(
        insp, "master_skills", "ix_master_skills_canonical_name"
    ):
        op.create_index(
            "ix_master_skills_canonical_name",
            "master_skills",
            ["canonical_name"],
            unique=True,
        )

    if _table_exists(insp, "resume_skills"):
        if not _column_exists(insp, "resume_skills", "canonical_name"):
            op.add_column(
                "resume_skills",
                sa.Column("canonical_name", sa.String(256), nullable=True),
            )
        if not _column_exists(insp, "resume_skills", "inferred"):
            op.add_column(
                "resume_skills",
                sa.Column("inferred", sa.Boolean(), nullable=False, server_default=sa.false()),
            )
        if not _column_exists(insp, "resume_skills", "ontology_confidence"):
            op.add_column(
                "resume_skills",
                sa.Column("ontology_confidence", sa.Float(), nullable=True),
            )
        if not _column_exists(insp, "resume_skills", "match_source"):
            op.add_column(
                "resume_skills",
                sa.Column("match_source", sa.String(32), nullable=True),
            )

        insp = inspect(bind)
        if not _index_exists(insp, "resume_skills", "ix_resume_skills_canonical_name"):
            op.create_index(
                "ix_resume_skills_canonical_name",
                "resume_skills",
                ["canonical_name"],
                unique=False,
            )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if _table_exists(insp, "resume_skills"):
        if _index_exists(insp, "resume_skills", "ix_resume_skills_canonical_name"):
            op.drop_index("ix_resume_skills_canonical_name", table_name="resume_skills")
        for col in ("match_source", "inferred", "ontology_confidence", "canonical_name"):
            if _column_exists(insp, "resume_skills", col):
                op.drop_column("resume_skills", col)

    if _table_exists(insp, "master_skills"):
        if _index_exists(insp, "master_skills", "ix_master_skills_canonical_name"):
            op.drop_index("ix_master_skills_canonical_name", table_name="master_skills")
        op.drop_table("master_skills")
