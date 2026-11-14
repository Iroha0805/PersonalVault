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
    from app.models.tag import Tag


class ResourceTag(db.Model):
    __tablename__ = "resource_tags"

    __table_args__ = (
        UniqueConstraint(
            "resource_type",
            "resource_id",
            "tag_id",
            name="uq_resource_tags_resource_tag"
        ),
        Index(
            "idx_resource_tags_tag_id",
            "tag_id"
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

    tag_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("tags.id"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    tag: Mapped["Tag"] = relationship(
        back_populates="resource_tags"
    )