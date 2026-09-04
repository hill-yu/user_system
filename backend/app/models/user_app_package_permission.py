from __future__ import annotations

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserAppPackagePermission(Base):
    __tablename__ = "user_app_package_permissions"
    __table_args__ = (
        UniqueConstraint("user_id", "app_package_id", name="uq_user_app_package_permissions_user_app_package"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    app_package_id: Mapped[int] = mapped_column(ForeignKey("app_packages.id"), nullable=False, index=True)
