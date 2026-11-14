from datetime import datetime

from sqlalchemy import String, DateTime, func
from sqlalchemy.dialects.mysql import BIGINT, TINYINT, INTEGER, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db

from sqlalchemy import Index, UniqueConstraint


class ResourceVersion(db.Model):
    __tablename__ = "resource_versions"

    __table_args__ = (
    Index(
        "idx_resource_versions_resource",
        "resource_type",
        "resource_id"
    ),
    UniqueConstraint(
        "resource_type",
        "resource_id",
        "version_number",
        name="uq_resource_versions_number"
    ),
    Index(
        "idx_resource_versions_created_at",
        "created_at"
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

    version_number: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        nullable=False
    )

    content: Mapped[str | None] = mapped_column(
        LONGTEXT,
        nullable=True
    )

    storage_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True
    )

    change_description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )