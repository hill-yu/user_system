"""add account timezone field

Revision ID: 20260615_0004
Revises: 20260611_0003_add_account_currency
Create Date: 2026-06-15 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260615_0004"
down_revision = "20260611_0003_add_account_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("managed_accounts")}
    if "timezone" not in existing_columns:
        op.add_column(
            "managed_accounts",
            sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("managed_accounts")}
    if "timezone" in existing_columns:
        op.drop_column("managed_accounts", "timezone")
