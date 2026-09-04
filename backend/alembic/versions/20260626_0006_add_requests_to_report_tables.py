"""add requests to report tables

Revision ID: 20260626_0006
Revises: 20260625_0005
Create Date: 2026-06-26 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20260626_0006"
down_revision = "20260625_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    targets = [
        "account_daily_reports",
        "site_daily_reports",
        "account_hourly_reports",
        "site_hourly_reports",
    ]
    for table_name in targets:
        columns = {column["name"] for column in inspector.get_columns(table_name)}
        if "requests" not in columns:
            op.add_column(table_name, sa.Column("requests", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("site_hourly_reports", "requests")
    op.drop_column("account_hourly_reports", "requests")
    op.drop_column("site_daily_reports", "requests")
    op.drop_column("account_daily_reports", "requests")
