"""add dimension reports and daily finalization

Revision ID: 20260803_0009
Revises: 20260731_0008
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260803_0009"
down_revision = "20260731_0008"
branch_labels = None
depends_on = None


def _dimension_columns(*, site: bool = False) -> list[sa.Column]:
    columns = [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("managed_accounts.id"), nullable=False),
    ]
    if site:
        columns.extend(
            [
                sa.Column("node_id", sa.Integer(), sa.ForeignKey("managed_nodes.id"), nullable=False),
                sa.Column("site_id", sa.Integer(), sa.ForeignKey("managed_sites.id"), nullable=False),
            ]
        )
    columns.extend(
        [
            sa.Column("report_date", sa.Date(), nullable=False),
            sa.Column("ad_country_code", sa.String(16), nullable=False, server_default=""),
            sa.Column("ad_country_name", sa.String(255), nullable=False, server_default=""),
            sa.Column("ad_slot_id", sa.String(255), nullable=False, server_default=""),
            sa.Column("ad_slot_name", sa.String(255), nullable=False, server_default=""),
            sa.Column("source_kind", sa.String(32), nullable=False, server_default="authoritative_daily"),
            sa.Column("requests", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("responses_served", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("revenue", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("ecpm", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("coverage_rate", sa.Numeric(18, 9), nullable=False, server_default="0"),
            sa.Column("click_through_rate", sa.Numeric(18, 9), nullable=False, server_default="0"),
            sa.Column("impression_rate", sa.Numeric(18, 9), nullable=False, server_default="0"),
            sa.Column("coverage_hours", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("expected_hours", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_complete", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        ]
    )
    return columns


def upgrade() -> None:
    with op.batch_alter_table("account_daily_reports") as batch:
        batch.add_column(sa.Column("is_finalized", sa.Boolean(), nullable=False, server_default=sa.true()))
    with op.batch_alter_table("site_daily_reports") as batch:
        batch.add_column(sa.Column("is_finalized", sa.Boolean(), nullable=False, server_default=sa.true()))

    # Preserve previously accepted authoritative history, while requiring the
    # explicit upstream finalization signal for every newly inserted row.
    with op.batch_alter_table("account_daily_reports") as batch:
        batch.alter_column("is_finalized", existing_type=sa.Boolean(), server_default=sa.false())
    with op.batch_alter_table("site_daily_reports") as batch:
        batch.alter_column("is_finalized", existing_type=sa.Boolean(), server_default=sa.false())

    op.create_table(
        "account_daily_dimension_reports",
        *_dimension_columns(),
        sa.UniqueConstraint(
            "account_id", "report_date", "ad_country_code", "ad_slot_id", "source_kind",
            name="uq_account_daily_dimensions_key",
        ),
    )
    op.create_index("ix_account_daily_dimension_reports_account_id", "account_daily_dimension_reports", ["account_id"])
    op.create_index("ix_account_daily_dimension_reports_report_date", "account_daily_dimension_reports", ["report_date"])
    op.create_table(
        "site_daily_dimension_reports",
        *_dimension_columns(site=True),
        sa.UniqueConstraint(
            "site_id", "report_date", "ad_country_code", "ad_slot_id", "source_kind",
            name="uq_site_daily_dimensions_key",
        ),
    )
    for column in ("account_id", "node_id", "site_id", "report_date"):
        op.create_index(f"ix_site_daily_dimension_reports_{column}", "site_daily_dimension_reports", [column])


def downgrade() -> None:
    op.drop_table("site_daily_dimension_reports")
    op.drop_table("account_daily_dimension_reports")
    with op.batch_alter_table("site_daily_reports") as batch:
        batch.drop_column("is_finalized")
    with op.batch_alter_table("account_daily_reports") as batch:
        batch.drop_column("is_finalized")
