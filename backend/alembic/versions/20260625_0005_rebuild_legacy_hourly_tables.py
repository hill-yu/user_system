"""rebuild legacy hourly tables to report_time_utc schema

Revision ID: 20260625_0005
Revises: 20260623_0004
Create Date: 2026-06-25 00:00:00
"""

from __future__ import annotations

from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


revision = "20260625_0005"
down_revision = "20260623_0004"
branch_labels = None
depends_on = None


def _account_hourly_columns(inspector) -> set[str]:
    return {column["name"] for column in inspector.get_columns("account_hourly_reports")}


def _site_hourly_columns(inspector) -> set[str]:
    return {column["name"] for column in inspector.get_columns("site_hourly_reports")}


def _legacy_hourly_to_utc(report_date_value, hour_value) -> datetime:
    hour = int(hour_value or 0)
    return datetime.fromisoformat(f"{report_date_value}T{hour:02d}:00:00+00:00").astimezone(timezone.utc)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    account_columns = _account_hourly_columns(inspector)
    if "report_time_utc" not in account_columns:
        legacy_rows = bind.execute(
            sa.text(
                """
                select id, account_id, report_date, hour, responses_served, impressions, clicks, revenue, ecpm, source_run_id, synced_at
                from account_hourly_reports
                """
            )
        ).mappings().all()
        op.drop_table("account_hourly_reports")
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
        op.create_index("ix_account_hourly_reports_account_id", "account_hourly_reports", ["account_id"], unique=False)
        op.create_index("ix_account_hourly_reports_report_time_utc", "account_hourly_reports", ["report_time_utc"], unique=False)
        if legacy_rows:
            bind.execute(
                sa.text(
                    """
                    insert into account_hourly_reports (
                        id, account_id, report_time_utc, source_timezone, currency,
                        ad_country_code, ad_country_name, ad_slot_id, ad_slot_name,
                        responses_served, impressions, clicks, revenue, ecpm, source_run_id, synced_at
                    ) values (
                        :id, :account_id, :report_time_utc, :source_timezone, :currency,
                        :ad_country_code, :ad_country_name, :ad_slot_id, :ad_slot_name,
                        :responses_served, :impressions, :clicks, :revenue, :ecpm, :source_run_id, :synced_at
                    )
                    """
                ),
                [
                    {
                        "id": row["id"],
                        "account_id": row["account_id"],
                        "report_time_utc": _legacy_hourly_to_utc(row["report_date"], row["hour"]),
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "",
                        "ad_country_name": "",
                        "ad_slot_id": "",
                        "ad_slot_name": "",
                        "responses_served": row["responses_served"],
                        "impressions": row["impressions"],
                        "clicks": row["clicks"],
                        "revenue": row["revenue"],
                        "ecpm": row["ecpm"],
                        "source_run_id": row["source_run_id"],
                        "synced_at": row["synced_at"],
                    }
                    for row in legacy_rows
                ],
            )

    inspector = sa.inspect(bind)
    site_columns = _site_hourly_columns(inspector)
    if "report_time_utc" not in site_columns:
        legacy_rows = bind.execute(
            sa.text(
                """
                select id, account_id, node_id, site_id, report_date, hour, responses_served, impressions, clicks, revenue, ecpm, source_run_id, synced_at
                from site_hourly_reports
                """
            )
        ).mappings().all()
        op.drop_table("site_hourly_reports")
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
        op.create_index("ix_site_hourly_reports_report_time_utc", "site_hourly_reports", ["report_time_utc"], unique=False)
        if legacy_rows:
            bind.execute(
                sa.text(
                    """
                    insert into site_hourly_reports (
                        id, account_id, node_id, site_id, report_time_utc, source_timezone, currency,
                        ad_country_code, ad_country_name, ad_slot_id, ad_slot_name,
                        responses_served, impressions, clicks, revenue, ecpm, source_run_id, synced_at
                    ) values (
                        :id, :account_id, :node_id, :site_id, :report_time_utc, :source_timezone, :currency,
                        :ad_country_code, :ad_country_name, :ad_slot_id, :ad_slot_name,
                        :responses_served, :impressions, :clicks, :revenue, :ecpm, :source_run_id, :synced_at
                    )
                    """
                ),
                [
                    {
                        "id": row["id"],
                        "account_id": row["account_id"],
                        "node_id": row["node_id"],
                        "site_id": row["site_id"],
                        "report_time_utc": _legacy_hourly_to_utc(row["report_date"], row["hour"]),
                        "source_timezone": "UTC",
                        "currency": "USD",
                        "ad_country_code": "",
                        "ad_country_name": "",
                        "ad_slot_id": "",
                        "ad_slot_name": "",
                        "responses_served": row["responses_served"],
                        "impressions": row["impressions"],
                        "clicks": row["clicks"],
                        "revenue": row["revenue"],
                        "ecpm": row["ecpm"],
                        "source_run_id": row["source_run_id"],
                        "synced_at": row["synced_at"],
                    }
                    for row in legacy_rows
                ],
            )


def downgrade() -> None:
    raise RuntimeError("downgrade not supported for legacy hourly table rebuild")
