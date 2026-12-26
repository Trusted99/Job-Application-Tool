"""add search profile preferences and required skill terms

Revision ID: a27d3f41c82a
Revises: 589e1e0710c8
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a27d3f41c82a"
down_revision: Union[str, Sequence[str], None] = "589e1e0710c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    present = {column["name"] for column in inspector.get_columns("role_search_profiles")}
    columns = (
        sa.Column("preferred_seniority", sa.String(50), nullable=True),
        sa.Column("preferred_countries", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("preferred_locations", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("employment_types", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    for column in columns:
        if column.name not in present:
            op.add_column("role_search_profiles", column)
    checks = {item["name"] for item in inspector.get_check_constraints("role_search_terms")}
    old_name = "ck_role_search_terms_valid_search_term_type"
    if old_name in checks:
        with op.batch_alter_table("role_search_terms") as batch_op:
            batch_op.drop_constraint(op.f(old_name), type_="check")
            batch_op.create_check_constraint(
                "valid_search_term_type",
                "term_type IN ('keyword', 'alternative_title', 'required_skill', 'exclusion')",
            )


def downgrade() -> None:
    checks = {item["name"] for item in sa.inspect(op.get_bind()).get_check_constraints("role_search_terms")}
    new_name = "ck_role_search_terms_valid_search_term_type"
    if new_name in checks:
        # Preserve terms during downgrade; required skills remain valid as keywords.
        op.execute(
            "UPDATE role_search_terms SET term_type = 'keyword' "
            "WHERE term_type = 'required_skill'"
        )
        with op.batch_alter_table("role_search_terms") as batch_op:
            batch_op.drop_constraint(op.f(new_name), type_="check")
            batch_op.create_check_constraint(
                "valid_search_term_type",
                "term_type IN ('keyword', 'alternative_title', 'exclusion')",
            )
    present = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("role_search_profiles")}
    for name in ("employment_types", "preferred_locations", "preferred_countries", "preferred_seniority"):
        if name in present:
            op.drop_column("role_search_profiles", name)
