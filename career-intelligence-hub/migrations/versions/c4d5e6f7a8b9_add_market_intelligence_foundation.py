"""add market intelligence foundation

Revision ID: c4d5e6f7a8b9
Revises: b2c3d4e5f6a7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("canonical_jobs") as batch_op:
        batch_op.add_column(sa.Column("salary_min", sa.Numeric(14, 2), nullable=True))
        batch_op.add_column(sa.Column("salary_max", sa.Numeric(14, 2), nullable=True))
        batch_op.add_column(sa.Column("salary_currency", sa.String(10), nullable=True))
        batch_op.add_column(sa.Column("salary_period", sa.String(30), nullable=True))
        batch_op.add_column(sa.Column("salary_original", sa.Text(), nullable=True))

    op.create_table(
        "skills",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("normalized_name", sa.String(150), nullable=False),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skills")),
        sa.UniqueConstraint("normalized_name", name="uq_skills_normalized_name"),
    )
    op.create_index(op.f("ix_skills_id"), "skills", ["id"], unique=False)
    op.create_index(op.f("ix_skills_normalized_name"), "skills", ["normalized_name"], unique=False)
    op.create_index(op.f("ix_skills_category"), "skills", ["category"], unique=False)
    op.create_table(
        "technologies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("normalized_name", sa.String(150), nullable=False),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technologies")),
        sa.UniqueConstraint("normalized_name", name="uq_technologies_normalized_name"),
    )
    op.create_index(op.f("ix_technologies_id"), "technologies", ["id"], unique=False)
    op.create_index(op.f("ix_technologies_normalized_name"), "technologies", ["normalized_name"], unique=False)
    op.create_index(op.f("ix_technologies_category"), "technologies", ["category"], unique=False)
    op.create_table(
        "canonical_job_skills",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("canonical_job_id", sa.Integer(), nullable=False), sa.Column("skill_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("canonical_job_id", "skill_id", name="uq_canonical_job_skills_job_skill"),
    )
    op.create_index("ix_canonical_job_skills_id", "canonical_job_skills", ["id"])
    op.create_index("ix_canonical_job_skills_canonical_job_id", "canonical_job_skills", ["canonical_job_id"])
    op.create_index("ix_canonical_job_skills_skill_id", "canonical_job_skills", ["skill_id"])
    op.create_table(
        "canonical_job_technologies",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("canonical_job_id", sa.Integer(), nullable=False), sa.Column("technology_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("canonical_job_id", "technology_id", name="uq_canonical_job_technologies_job_technology"),
    )
    op.create_index("ix_canonical_job_technologies_id", "canonical_job_technologies", ["id"])
    op.create_index("ix_canonical_job_technologies_canonical_job_id", "canonical_job_technologies", ["canonical_job_id"])
    op.create_index("ix_canonical_job_technologies_technology_id", "canonical_job_technologies", ["technology_id"])
    op.create_table(
        "job_attribute_evidence",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("canonical_job_id", sa.Integer(), nullable=False), sa.Column("skill_id", sa.Integer(), nullable=True), sa.Column("technology_id", sa.Integer(), nullable=True), sa.Column("source_listing_id", sa.Integer(), nullable=True), sa.Column("attribute_kind", sa.String(30), nullable=False), sa.Column("evidence_text", sa.Text(), nullable=False), sa.Column("original_payload", sa.JSON(), nullable=False), sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"), sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="SET NULL"), sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], ondelete="SET NULL"), sa.PrimaryKeyConstraint("id"),
    )
    for column in ("id", "canonical_job_id", "skill_id", "technology_id", "source_listing_id", "observed_at"):
        op.create_index(f"ix_job_attribute_evidence_{column}", "job_attribute_evidence", [column])
    op.create_index("ix_job_attribute_evidence_kind", "job_attribute_evidence", ["attribute_kind"])


def downgrade() -> None:
    op.drop_table("job_attribute_evidence")
    op.drop_table("canonical_job_technologies")
    op.drop_table("canonical_job_skills")
    op.drop_table("technologies")
    op.drop_table("skills")
    with op.batch_alter_table("canonical_jobs") as batch_op:
        for name in ("salary_original", "salary_period", "salary_currency", "salary_max", "salary_min"):
            batch_op.drop_column(name)
