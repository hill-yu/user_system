from __future__ import annotations

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserAccountPermission(Base):
    __tablename__ = "user_account_permissions"
    __table_args__ = (UniqueConstraint("user_id", "account_id", name="uq_user_account_permissions_user_account"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("managed_accounts.id"), nullable=False, index=True)
