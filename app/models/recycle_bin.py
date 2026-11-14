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


class RecycleBin(db.Model):
    __tablename__ = "recycle_bin"

    __table_args__ = (
        UniqueConstraint(
            "resource_type",
            "resource_id",
            name="uq_recycle_bin_resource"
        ),
        Index(
            "idx_recycle_bin_user_id",
            "user_id"
        ),
        Index(
            "idx_recycle_bin_deleted_at",
            "deleted_at"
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

    original_folder_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        nullable=True
    )

    deleted_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    user: Mapped["User"] = relationship(
        back_populates="recycle_bin_records"
    )