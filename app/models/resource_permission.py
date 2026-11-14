from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    DateTime,
    Index,
    UniqueConstraint,
    func
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.user import User


class ResourcePermission(db.Model):
    __tablename__ = "resource_permissions"

    __table_args__ = (
        UniqueConstraint(
            "resource_type",
            "resource_id",
            "user_id",
            name="uq_resource_permissions_resource_user"
        ),
        Index(
            "idx_resource_permissions_user_id",
            "user_id"
        ),
        Index(
            "idx_resource_permissions_resource",
            "resource_type",
            "resource_id"
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    resource_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False
    )

    resource_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    permission_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False,
        server_default="1"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )

    user: Mapped["User"] = relationship(
        back_populates="resource_permissions"
    )