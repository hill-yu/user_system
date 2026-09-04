"""add isolated external data import tables

Revision ID: 20260731_0008
Revises: 20260630_0008
Create Date: 2026-07-31 00:00:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20260731_0008"
down_revision = "20260630_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_key", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("content_hash", sa.String(128)), sa.Column("summary_json", sa.Text()),
        sa.Column("reverted_batch_id", sa.Integer(), sa.ForeignKey("import_batches.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()), sa.Column("confirmed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_import_batches_source_key", "import_batches", ["source_key"])
    op.create_index("ix_import_batches_status", "import_batches", ["status"])
    op.create_table(
        "import_staging_rows",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batches.id"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False), sa.Column("external_site_key", sa.String(255), nullable=False),
        sa.Column("mapped_site_id", sa.Integer(), sa.ForeignKey("managed_sites.id")), sa.Column("mapping_status", sa.String(32), nullable=False),
        sa.Column("error_message", sa.Text()), sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False), sa.Column("responses_served", sa.Integer(), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False), sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("revenue", sa.Numeric(18, 6), nullable=False), sa.Column("source_currency", sa.String(10), nullable=False),
        sa.Column("source_timezone", sa.String(64), nullable=False), sa.Column("raw_payload_json", sa.Text(), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_import_staging_rows_import_batch_id", "import_staging_rows", ["import_batch_id"])
    op.create_table(
        "external_resource_mappings", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("source_type", sa.String(32), nullable=False), sa.Column("source_key", sa.String(64), nullable=False),
        sa.Column("external_site_key", sa.String(255), nullable=False), sa.Column("site_id", sa.Integer(), sa.ForeignKey("managed_sites.id"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source_type", "source_key", "external_site_key", name="uq_external_resource_mappings_source_site"),
    )
    op.create_index("ix_external_resource_mappings_source_key", "external_resource_mappings", ["source_key"])
    op.create_table(
        "imported_site_reports", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batches.id"), nullable=False),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("managed_accounts.id"), nullable=False),
        sa.Column("node_id", sa.Integer(), sa.ForeignKey("managed_nodes.id"), nullable=False),
        sa.Column("site_id", sa.Integer(), sa.ForeignKey("managed_sites.id"), nullable=False), sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False), sa.Column("source_key", sa.String(64), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False), sa.Column("responses_served", sa.Integer(), nullable=False), sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False), sa.Column("revenue", sa.Numeric(18, 6), nullable=False),
        sa.Column("source_currency", sa.String(10), nullable=False), sa.Column("source_timezone", sa.String(64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("site_id", "report_date", "source_type", "source_key", "import_batch_id", name="uq_imported_site_reports_source_batch"),
    )
    for column in ("import_batch_id", "account_id", "node_id", "site_id", "report_date", "source_key", "is_active"):
        op.create_index(f"ix_imported_site_reports_{column}", "imported_site_reports", [column])
    op.create_index(
        "uq_imported_site_reports_active_site_day",
        "imported_site_reports",
        ["site_id", "report_date"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
        sqlite_where=sa.text("is_active = 1"),
    )


def downgrade() -> None:
    op.drop_table("imported_site_reports")
    op.drop_table("external_resource_mappings")
    op.drop_table("import_staging_rows")
    op.drop_table("import_batches")
