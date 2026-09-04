"""initial user system schema

Revision ID: 20260610_0001
Revises:
Create Date: 2026-06-10 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260610_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("parent_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["parent_user_id"], ["users.id"], name=op.f("fk_users_parent_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
    )
    op.create_table(
        "managed_accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("external_account_key", sa.String(length=255), nullable=False),
        sa.Column("account_name", sa.String(length=255), nullable=False),
        sa.Column("network_code", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_managed_accounts")),
        sa.UniqueConstraint("external_account_key", name=op.f("uq_managed_accounts_external_account_key")),
    )
    op.create_table(
        "managed_nodes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("node_name", sa.String(length=255), nullable=False),
        sa.Column("report_base_url", sa.String(length=1024), nullable=False),
        sa.Column("node_account_key", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_managed_nodes_account_id_managed_accounts")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_managed_nodes")),
    )
    op.create_index(op.f("ix_managed_nodes_account_id"), "managed_nodes", ["account_id"], unique=False)
    op.create_table(
        "managed_sites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("site_name", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_managed_sites_account_id_managed_accounts")),
        sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"], name=op.f("fk_managed_sites_node_id_managed_nodes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_managed_sites")),
        sa.UniqueConstraint("node_id", "site_name", name="uq_managed_sites_node_site_name"),
    )
    op.create_index(op.f("ix_managed_sites_account_id"), "managed_sites", ["account_id"], unique=False)
    op.create_index(op.f("ix_managed_sites_node_id"), "managed_sites", ["node_id"], unique=False)
    op.create_table(
        "managed_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("link_key", sa.String(length=255), nullable=False),
        sa.Column("link_name", sa.String(length=255), nullable=False),
        sa.Column("destination_url", sa.String(length=2048), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_managed_links_account_id_managed_accounts")),
        sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"], name=op.f("fk_managed_links_node_id_managed_nodes")),
        sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"], name=op.f("fk_managed_links_site_id_managed_sites")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_managed_links")),
        sa.UniqueConstraint("node_id", "link_key", name="uq_managed_links_node_link_key"),
    )
    op.create_index(op.f("ix_managed_links_account_id"), "managed_links", ["account_id"], unique=False)
    op.create_index(op.f("ix_managed_links_node_id"), "managed_links", ["node_id"], unique=False)
    op.create_index(op.f("ix_managed_links_site_id"), "managed_links", ["site_id"], unique=False)
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)
    op.create_table(
        "user_account_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_user_account_permissions_account_id_managed_accounts")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_account_permissions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_account_permissions")),
        sa.UniqueConstraint("user_id", "account_id", name="uq_user_account_permissions_user_account"),
    )
    op.create_index(op.f("ix_user_account_permissions_account_id"), "user_account_permissions", ["account_id"], unique=False)
    op.create_index(op.f("ix_user_account_permissions_user_id"), "user_account_permissions", ["user_id"], unique=False)
    op.create_table(
        "user_node_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"], name=op.f("fk_user_node_permissions_node_id_managed_nodes")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_node_permissions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_node_permissions")),
        sa.UniqueConstraint("user_id", "node_id", name="uq_user_node_permissions_user_node"),
    )
    op.create_index(op.f("ix_user_node_permissions_node_id"), "user_node_permissions", ["node_id"], unique=False)
    op.create_index(op.f("ix_user_node_permissions_user_id"), "user_node_permissions", ["user_id"], unique=False)
    op.create_table(
        "user_site_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"], name=op.f("fk_user_site_permissions_site_id_managed_sites")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_site_permissions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_site_permissions")),
        sa.UniqueConstraint("user_id", "site_id", name="uq_user_site_permissions_user_site"),
    )
    op.create_index(op.f("ix_user_site_permissions_site_id"), "user_site_permissions", ["site_id"], unique=False)
    op.create_index(op.f("ix_user_site_permissions_user_id"), "user_site_permissions", ["user_id"], unique=False)
    op.create_table(
        "user_link_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("link_id", sa.Integer(), nullable=False),
        sa.Column("can_view", sa.Boolean(), nullable=False),
        sa.Column("settlement_ratio", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("revenue_share_ratio", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_user_link_permissions_created_by_users")),
        sa.ForeignKeyConstraint(["link_id"], ["managed_links.id"], name=op.f("fk_user_link_permissions_link_id_managed_links")),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name=op.f("fk_user_link_permissions_updated_by_users")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_link_permissions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_link_permissions")),
        sa.UniqueConstraint("user_id", "link_id", name="uq_user_link_permissions_user_link"),
    )
    op.create_index(op.f("ix_user_link_permissions_link_id"), "user_link_permissions", ["link_id"], unique=False)
    op.create_index(op.f("ix_user_link_permissions_user_id"), "user_link_permissions", ["user_id"], unique=False)
    op.create_table(
        "account_daily_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("responses_served", sa.Integer(), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("revenue", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("ecpm", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("source_run_id", sa.Integer(), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_account_daily_reports_account_id_managed_accounts")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account_daily_reports")),
        sa.UniqueConstraint("account_id", "report_date", name="uq_account_daily_reports_account_date"),
    )
    op.create_index(op.f("ix_account_daily_reports_account_id"), "account_daily_reports", ["account_id"], unique=False)
    op.create_index(op.f("ix_account_daily_reports_report_date"), "account_daily_reports", ["report_date"], unique=False)
    op.create_table(
        "site_daily_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("responses_served", sa.Integer(), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("revenue", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("ecpm", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("source_run_id", sa.Integer(), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_site_daily_reports_account_id_managed_accounts")),
        sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"], name=op.f("fk_site_daily_reports_node_id_managed_nodes")),
        sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"], name=op.f("fk_site_daily_reports_site_id_managed_sites")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_site_daily_reports")),
        sa.UniqueConstraint("site_id", "report_date", name="uq_site_daily_reports_site_date"),
    )
    op.create_index(op.f("ix_site_daily_reports_account_id"), "site_daily_reports", ["account_id"], unique=False)
    op.create_index(op.f("ix_site_daily_reports_node_id"), "site_daily_reports", ["node_id"], unique=False)
    op.create_index(op.f("ix_site_daily_reports_report_date"), "site_daily_reports", ["report_date"], unique=False)
    op.create_index(op.f("ix_site_daily_reports_site_id"), "site_daily_reports", ["site_id"], unique=False)
    op.create_table(
        "link_daily_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("link_id", sa.Integer(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("responses_served", sa.Integer(), nullable=False),
        sa.Column("impressions", sa.Integer(), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("revenue", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("ecpm", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("source_run_id", sa.Integer(), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["managed_accounts.id"], name=op.f("fk_link_daily_reports_account_id_managed_accounts")),
        sa.ForeignKeyConstraint(["link_id"], ["managed_links.id"], name=op.f("fk_link_daily_reports_link_id_managed_links")),
        sa.ForeignKeyConstraint(["node_id"], ["managed_nodes.id"], name=op.f("fk_link_daily_reports_node_id_managed_nodes")),
        sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"], name=op.f("fk_link_daily_reports_site_id_managed_sites")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_link_daily_reports")),
        sa.UniqueConstraint("link_id", "report_date", name="uq_link_daily_reports_link_date"),
    )
    op.create_index(op.f("ix_link_daily_reports_account_id"), "link_daily_reports", ["account_id"], unique=False)
    op.create_index(op.f("ix_link_daily_reports_link_id"), "link_daily_reports", ["link_id"], unique=False)
    op.create_index(op.f("ix_link_daily_reports_node_id"), "link_daily_reports", ["node_id"], unique=False)
    op.create_index(op.f("ix_link_daily_reports_report_date"), "link_daily_reports", ["report_date"], unique=False)
    op.create_index(op.f("ix_link_daily_reports_site_id"), "link_daily_reports", ["site_id"], unique=False)
    op.create_table(
        "sync_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("triggered_by_user_id", sa.Integer(), nullable=False),
        sa.Column("sync_type", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.String(length=2000), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], name=op.f("fk_sync_jobs_triggered_by_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_jobs")),
    )
    op.create_index(op.f("ix_sync_jobs_triggered_by_user_id"), "sync_jobs", ["triggered_by_user_id"], unique=False)
    op.create_table(
        "sync_job_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sync_job_id", sa.Integer(), nullable=False),
        sa.Column("resource_type", sa.String(length=32), nullable=False),
        sa.Column("resource_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["sync_job_id"], ["sync_jobs.id"], name=op.f("fk_sync_job_items_sync_job_id_sync_jobs")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_job_items")),
    )
    op.create_index(op.f("ix_sync_job_items_sync_job_id"), "sync_job_items", ["sync_job_id"], unique=False)
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=255), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name=op.f("fk_audit_logs_actor_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(op.f("ix_audit_logs_actor_user_id"), "audit_logs", ["actor_user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_actor_user_id"), table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index(op.f("ix_sync_job_items_sync_job_id"), table_name="sync_job_items")
    op.drop_table("sync_job_items")
    op.drop_index(op.f("ix_sync_jobs_triggered_by_user_id"), table_name="sync_jobs")
    op.drop_table("sync_jobs")
    op.drop_index(op.f("ix_link_daily_reports_site_id"), table_name="link_daily_reports")
    op.drop_index(op.f("ix_link_daily_reports_report_date"), table_name="link_daily_reports")
    op.drop_index(op.f("ix_link_daily_reports_node_id"), table_name="link_daily_reports")
    op.drop_index(op.f("ix_link_daily_reports_link_id"), table_name="link_daily_reports")
    op.drop_index(op.f("ix_link_daily_reports_account_id"), table_name="link_daily_reports")
    op.drop_table("link_daily_reports")
    op.drop_index(op.f("ix_site_daily_reports_site_id"), table_name="site_daily_reports")
    op.drop_index(op.f("ix_site_daily_reports_report_date"), table_name="site_daily_reports")
    op.drop_index(op.f("ix_site_daily_reports_node_id"), table_name="site_daily_reports")
    op.drop_index(op.f("ix_site_daily_reports_account_id"), table_name="site_daily_reports")
    op.drop_table("site_daily_reports")
    op.drop_index(op.f("ix_account_daily_reports_report_date"), table_name="account_daily_reports")
    op.drop_index(op.f("ix_account_daily_reports_account_id"), table_name="account_daily_reports")
    op.drop_table("account_daily_reports")
    op.drop_index(op.f("ix_user_link_permissions_user_id"), table_name="user_link_permissions")
    op.drop_index(op.f("ix_user_link_permissions_link_id"), table_name="user_link_permissions")
    op.drop_table("user_link_permissions")
    op.drop_index(op.f("ix_user_site_permissions_user_id"), table_name="user_site_permissions")
    op.drop_index(op.f("ix_user_site_permissions_site_id"), table_name="user_site_permissions")
    op.drop_table("user_site_permissions")
    op.drop_index(op.f("ix_user_node_permissions_user_id"), table_name="user_node_permissions")
    op.drop_index(op.f("ix_user_node_permissions_node_id"), table_name="user_node_permissions")
    op.drop_table("user_node_permissions")
    op.drop_index(op.f("ix_user_account_permissions_user_id"), table_name="user_account_permissions")
    op.drop_index(op.f("ix_user_account_permissions_account_id"), table_name="user_account_permissions")
    op.drop_table("user_account_permissions")
    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_index(op.f("ix_managed_links_site_id"), table_name="managed_links")
    op.drop_index(op.f("ix_managed_links_node_id"), table_name="managed_links")
    op.drop_index(op.f("ix_managed_links_account_id"), table_name="managed_links")
    op.drop_table("managed_links")
    op.drop_index(op.f("ix_managed_sites_node_id"), table_name="managed_sites")
    op.drop_index(op.f("ix_managed_sites_account_id"), table_name="managed_sites")
    op.drop_table("managed_sites")
    op.drop_index(op.f("ix_managed_nodes_account_id"), table_name="managed_nodes")
    op.drop_table("managed_nodes")
    op.drop_table("managed_accounts")
    op.drop_table("users")
