from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    DateTime,
    String,
    JSON,
    Index,
    func
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.user import User


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    __table_args__ = (
        Index(
            "idx_audit_logs_user_id",
            "user_id"
        ),
        Index(
            "idx_audit_logs_action",
            "action"
        ),
        Index(
            "idx_audit_logs_resource",
            "resource_type",
            "resource_id"
        ),
        Index(
            "idx_audit_logs_created_at",
            "created_at"
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=True
    )

    action: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    resource_type: Mapped[int | None] = mapped_column(
        TINYINT(unsigned=True),
        nullable=True
    )

    resource_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        nullable=True
    )

    result: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False
    )

    detail: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    user: Mapped["User | None"] = relationship(
        back_populates="audit_logs"
    )