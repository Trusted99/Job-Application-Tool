"""add employer intelligence foundation

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "employers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("website_domain", sa.String(length=255), nullable=True),
        sa.Column("domain_verified", sa.Boolean(), nullable=False),
        sa.Column("industry", sa.String(length=150), nullable=True),
        sa.Column("headquarters_location", sa.String(length=255), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("company_size", sa.String(length=100), nullable=True),
        sa.Column("linkedin_url", sa.String(length=500), nullable=True),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_employers")),
    )
    op.create_index(op.f("ix_employers_id"), "employers", ["id"], unique=False)
    op.create_index(op.f("ix_employers_normalized_name"), "employers", ["normalized_name"], unique=False)
    op.create_index(op.f("ix_employers_website_domain"), "employers", ["website_domain"], unique=False)

    op.create_table(
        "employer_identity_reviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplied_name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False),
        sa.Column("supplied_domain", sa.String(length=255), nullable=True),
        sa.Column("candidate_employer_ids", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_employer_identity_reviews")),
    )
    op.create_index(op.f("ix_employer_identity_reviews_id"), "employer_identity_reviews", ["id"], unique=False)
    op.create_index(op.f("ix_employer_identity_reviews_normalized_name"), "employer_identity_reviews", ["normalized_name"], unique=False)
    op.create_index(op.f("ix_employer_identity_reviews_status"), "employer_identity_reviews", ["status"], unique=False)

    op.create_table(
        "employer_observations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employer_id", sa.Integer(), nullable=False),
        sa.Column("source_listing_id", sa.Integer(), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("industry", sa.String(length=150), nullable=True),
        sa.Column("company_size", sa.String(length=100), nullable=True),
        sa.Column("headquarters_location", sa.String(length=255), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("observation_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["employer_id"], ["employers.id"], name=op.f("fk_employer_observations_employer_id_employers"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], name=op.f("fk_employer_observations_source_listing_id_source_listings"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_employer_observations")),
    )
    for column in ("id", "employer_id", "source_listing_id", "observed_at"):
        op.create_index(op.f(f"ix_employer_observations_{column}"), "employer_observations", [column], unique=False)

    with op.batch_alter_table("canonical_jobs") as batch_op:
        batch_op.add_column(sa.Column("employer_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_canonical_jobs_employer_id_employers"), "employers", ["employer_id"], ["id"], ondelete="SET NULL"
        )
    op.create_index(op.f("ix_canonical_jobs_employer_id"), "canonical_jobs", ["employer_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_canonical_jobs_employer_id"), table_name="canonical_jobs")
    with op.batch_alter_table("canonical_jobs") as batch_op:
        batch_op.drop_constraint(op.f("fk_canonical_jobs_employer_id_employers"), type_="foreignkey")
        batch_op.drop_column("employer_id")
    op.drop_table("employer_observations")
    op.drop_table("employer_identity_reviews")
    op.drop_table("employers")
