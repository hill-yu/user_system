"""add account display currency

Revision ID: 20260626_0007
Revises: 20260626_0006
Create Date: 2026-06-26 00:30:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text


revision = "20260626_0007"
down_revision = "20260626_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("managed_accounts")}
    if "display_currency" not in columns:
        op.add_column("managed_accounts", sa.Column("display_currency", sa.String(length=10), nullable=False, server_default="USD"))
        bind.execute(text("update managed_accounts set display_currency = coalesce(currency, 'USD') where display_currency = 'USD'"))


def downgrade() -> None:
    op.drop_column("managed_accounts", "display_currency")
