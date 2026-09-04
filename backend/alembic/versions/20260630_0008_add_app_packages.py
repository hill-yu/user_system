"""add app package tables

Revision ID: 20260630_0008
Revises: 20260626_0007
Create Date: 2026-06-30 12:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260630_0008"
down_revision = "20260626_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_packages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("package_name", sa.String(length=255), nullable=False),
        sa.Column("package_code", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("package_code"),
        sa.UniqueConstraint("package_name"),
    )
    op.create_table(
        "app_package_site_bindings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("app_package_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("effective_start_date", sa.Date(), nullable=False),
        sa.Column("effective_end_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["app_package_id"], ["app_packages.id"]),
        sa.ForeignKeyConstraint(["site_id"], ["managed_sites.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "app_package_id",
            "site_id",
            "effective_start_date",
            name="uq_app_package_site_bindings_package_site_start",
        ),
    )
    op.create_index(op.f("ix_app_package_site_bindings_app_package_id"), "app_package_site_bindings", ["app_package_id"])
    op.create_index(op.f("ix_app_package_site_bindings_site_id"), "app_package_site_bindings", ["site_id"])
    op.create_table(
        "user_app_package_permissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("app_package_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["app_package_id"], ["app_packages.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "app_package_id", name="uq_user_app_package_permissions_user_app_package"),
    )
    op.create_index(op.f("ix_user_app_package_permissions_app_package_id"), "user_app_package_permissions", ["app_package_id"])
    op.create_index(op.f("ix_user_app_package_permissions_user_id"), "user_app_package_permissions", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_user_app_package_permissions_user_id"), table_name="user_app_package_permissions")
    op.drop_index(op.f("ix_user_app_package_permissions_app_package_id"), table_name="user_app_package_permissions")
    op.drop_table("user_app_package_permissions")
    op.drop_index(op.f("ix_app_package_site_bindings_site_id"), table_name="app_package_site_bindings")
    op.drop_index(op.f("ix_app_package_site_bindings_app_package_id"), table_name="app_package_site_bindings")
    op.drop_table("app_package_site_bindings")
    op.drop_table("app_packages")
