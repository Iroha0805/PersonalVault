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


class Favorite(db.Model):
    __tablename__ = "favorites"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "resource_type",
            "resource_id",
            name="uq_favorites_user_resource"
        ),
        Index(
            "idx_favorites_resource",
            "resource_type",
            "resource_id"
        ),
        Index(
            "idx_favorites_created_at",
            "created_at"
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    resource_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False
    )

    resource_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    user: Mapped["User"] = relationship(
        back_populates="favorites"
    )