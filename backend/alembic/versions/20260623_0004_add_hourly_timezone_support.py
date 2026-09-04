"""add hourly report tables and account timezone

Revision ID: 20260623_0004
Revises: 20260615_0004
Create Date: 2026-06-23 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260623_0004"
down_revision = "20260615_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    existing_tables = set(inspector.get_table_names())

    if "account_hourly_reports" not in existing_tables:
        op.create_table(
            "account_hourly_reports",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("account_id", sa.Integer(), nullable=False),
            sa.Column("report_time_utc", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source_timezone", sa.String(length=64), nullable=False, server_default="UTC"),
            sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
            sa.Column("ad_country_code", sa.String(length=16), nullable=False, server_default=""),
            sa.Column("ad_country_name", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("ad_slot_id", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("ad_slot_name", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("responses_served", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("revenue", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("ecpm", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("source_run_id", sa.Integer(), nullable=True),
            sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "account_id",
                "report_time_utc",
                "ad_country_code",
                "ad_slot_id",
                name="uq_account_hourly_reports_account_time_country_slot",
            ),
        )
        op.create_index(
            "ix_account_hourly_reports_account_id",
            "account_hourly_reports",
            ["account_id"],
            unique=False,
        )
        op.create_index(
            "ix_account_hourly_reports_report_time_utc",
            "account_hourly_reports",
            ["report_time_utc"],
            unique=False,
        )

    if "site_hourly_reports" not in existing_tables:
        op.create_table(
            "site_hourly_reports",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("account_id", sa.Integer(), nullable=False),
            sa.Column("node_id", sa.Integer(), nullable=False),
            sa.Column("site_id", sa.Integer(), nullable=False),
            sa.Column("report_time_utc", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source_timezone", sa.String(length=64), nullable=False, server_default="UTC"),
            sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
            sa.Column("ad_country_code", sa.String(length=16), nullable=False, server_default=""),
            sa.Column("ad_country_name", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("ad_slot_id", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("ad_slot_name", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("responses_served", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("revenue", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("ecpm", sa.Numeric(18, 6), nullable=False, server_default="0"),
            sa.Column("source_run_id", sa.Integer(), nullable=True),
            sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"]),
            sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"]),
            sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "site_id",
                "report_time_utc",
                "ad_country_code",
                "ad_slot_id",
                name="uq_site_hourly_reports_site_time_country_slot",
            ),
        )
        op.create_index("ix_site_hourly_reports_account_id", "site_hourly_reports", ["account_id"], unique=False)
        op.create_index("ix_site_hourly_reports_node_id", "site_hourly_reports", ["node_id"], unique=False)
        op.create_index("ix_site_hourly_reports_site_id", "site_hourly_reports", ["site_id"], unique=False)
        op.create_index(
            "ix_site_hourly_reports_report_time_utc",
            "site_hourly_reports",
            ["report_time_utc"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "site_hourly_reports" in existing_tables:
        op.drop_index("ix_site_hourly_reports_report_time_utc", table_name="site_hourly_reports")
        op.drop_index("ix_site_hourly_reports_site_id", table_name="site_hourly_reports")
        op.drop_index("ix_site_hourly_reports_node_id", table_name="site_hourly_reports")
        op.drop_index("ix_site_hourly_reports_account_id", table_name="site_hourly_reports")
        op.drop_table("site_hourly_reports")

    if "account_hourly_reports" in existing_tables:
        op.drop_index("ix_account_hourly_reports_report_time_utc", table_name="account_hourly_reports")
        op.drop_index("ix_account_hourly_reports_account_id", table_name="account_hourly_reports")
        op.drop_table("account_hourly_reports")
