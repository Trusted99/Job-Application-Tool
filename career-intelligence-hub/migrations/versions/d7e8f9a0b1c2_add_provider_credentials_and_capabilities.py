"""add provider credentials and source capabilities

Revision ID: d7e8f9a0b1c2
Revises: c3f4a1b2d9e7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d7e8f9a0b1c2"
down_revision: Union[str, Sequence[str], None] = "c3f4a1b2d9e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name, column in (
        ("supported_countries", sa.Column("supported_countries", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))),
        ("supported_locations", sa.Column("supported_locations", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))),
        ("authentication", sa.Column("authentication", sa.JSON(), nullable=False, server_default=sa.text("'{}'"))),
        ("pagination_supported", sa.Column("pagination_supported", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("available_job_fields", sa.Column("available_job_fields", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))),
        ("rate_limits", sa.Column("rate_limits", sa.JSON(), nullable=False, server_default=sa.text("'{}'"))),
        ("api_available", sa.Column("api_available", sa.Boolean(), nullable=False, server_default=sa.true())),
        ("country_restrictions", sa.Column("country_restrictions", sa.JSON(), nullable=False, server_default=sa.text("'{}'"))),
    ):
        if name not in {item["name"] for item in sa.inspect(op.get_bind()).get_columns("job_sources")}:
            op.add_column("job_sources", column)
    if "skip_reason" not in {item["name"] for item in sa.inspect(op.get_bind()).get_columns("job_collection_runs")}:
        op.add_column("job_collection_runs", sa.Column("skip_reason", sa.Text(), nullable=True))

    op.create_table(
        "provider_credentials",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider_key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("credential_type", sa.String(length=50), nullable=False),
        sa.Column("environment_variable", sa.String(length=255), nullable=False),
        sa.Column("authentication", sa.JSON(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_credentials")),
        sa.UniqueConstraint("provider_key", "name", name="uq_provider_credentials_provider_name"),
    )
    op.create_index(op.f("ix_provider_credentials_id"), "provider_credentials", ["id"], unique=False)
    op.create_index(op.f("ix_provider_credentials_provider_key"), "provider_credentials", ["provider_key"], unique=False)
    op.create_index(op.f("ix_provider_credentials_is_enabled"), "provider_credentials", ["is_enabled"], unique=False)


def downgrade() -> None:
    op.drop_table("provider_credentials")
    op.drop_column("job_collection_runs", "skip_reason")
    for name in ("country_restrictions", "api_available", "rate_limits", "available_job_fields",
                 "pagination_supported", "authentication", "supported_locations", "supported_countries"):
        op.drop_column("job_sources", name)
