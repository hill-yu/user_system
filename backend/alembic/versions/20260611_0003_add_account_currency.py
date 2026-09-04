from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260611_0003_add_account_currency"
down_revision = "20260611_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "managed_accounts",
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
    )


def downgrade() -> None:
    op.drop_column("managed_accounts", "currency")
