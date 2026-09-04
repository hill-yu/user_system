"""add ratio fields to user_site_permissions

Revision ID: 20260611_0002
Revises: 20260610_0001
Create Date: 2026-06-11 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260611_0002"
down_revision = "20260610_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("user_site_permissions")}

    if "can_view" not in existing_columns:
        op.add_column(
            "user_site_permissions",
            sa.Column("can_view", sa.Boolean(), nullable=False, server_default=sa.true()),
        )
    if "settlement_ratio" not in existing_columns:
        op.add_column(
            "user_site_permissions",
            sa.Column("settlement_ratio", sa.Numeric(precision=10, scale=4), nullable=False, server_default="1.0000"),
        )
    if "revenue_share_ratio" not in existing_columns:
        op.add_column(
            "user_site_permissions",
            sa.Column("revenue_share_ratio", sa.Numeric(precision=10, scale=4), nullable=False, server_default="1.0000"),
        )


def downgrade() -> None:
    op.drop_column("user_site_permissions", "revenue_share_ratio")
    op.drop_column("user_site_permissions", "settlement_ratio")
    op.drop_column("user_site_permissions", "can_view")
