"""add job discovery entities

Revision ID: c3f4a1b2d9e7
Revises: a27d3f41c82a
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3f4a1b2d9e7"
down_revision: Union[str, Sequence[str], None] = "a27d3f41c82a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_sources")),
    )
    op.create_index(op.f("ix_job_sources_id"), "job_sources", ["id"], unique=False)
    op.create_index(op.f("ix_job_sources_source_type"), "job_sources", ["source_type"], unique=False)

    op.create_table(
        "canonical_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("company_website", sa.String(length=500), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("employment_type", sa.String(length=100), nullable=True),
        sa.Column("seniority", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("application_url", sa.String(length=500), nullable=True),
        sa.Column("date_posted", sa.DateTime(timezone=True), nullable=True),
        sa.Column("date_expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_canonical_jobs")),
    )
    for column in ("id", "title", "company_name", "location", "country", "is_active"):
        op.create_index(op.f(f"ix_canonical_jobs_{column}"), "canonical_jobs", [column], unique=False)

    op.create_table(
        "source_listings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_source_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("external_url", sa.String(length=1000), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("date_discovered", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("date_last_seen", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("canonical_job_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], name=op.f("fk_source_listings_canonical_job_id_canonical_jobs"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_source_id"], ["job_sources.id"], name=op.f("fk_source_listings_job_source_id_job_sources"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_listings")),
        sa.UniqueConstraint("job_source_id", "external_id", name="uq_source_listings_source_external_id"),
    )
    for column in ("id", "job_source_id", "date_discovered", "date_last_seen", "canonical_job_id"):
        op.create_index(op.f(f"ix_source_listings_{column}"), "source_listings", [column], unique=False)

    op.create_table(
        "job_collection_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_source_id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("listings_found", sa.Integer(), nullable=False),
        sa.Column("listings_created", sa.Integer(), nullable=False),
        sa.Column("listings_updated", sa.Integer(), nullable=False),
        sa.Column("errors_count", sa.Integer(), nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["job_source_id"], ["job_sources.id"], name=op.f("fk_job_collection_runs_job_source_id_job_sources"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_collection_runs")),
    )
    for column in ("id", "job_source_id", "started_at", "status"):
        op.create_index(op.f(f"ix_job_collection_runs_{column}"), "job_collection_runs", [column], unique=False)


def downgrade() -> None:
    op.drop_table("job_collection_runs")
    op.drop_table("source_listings")
    op.drop_table("canonical_jobs")
    op.drop_table("job_sources")
