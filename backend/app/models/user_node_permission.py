from __future__ import annotations

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserNodePermission(Base):
    __tablename__ = "user_node_permissions"
    __table_args__ = (UniqueConstraint("user_id", "node_id", name="uq_user_node_permissions_user_node"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("managed_nodes.id"), nullable=False, index=True)
