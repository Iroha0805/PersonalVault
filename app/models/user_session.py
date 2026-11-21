from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Index,
    Computed,
    func
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


if TYPE_CHECKING:
    from app.models.user import User
    from app.models.refresh_token import RefreshToken


class UserSession(db.Model):
    __tablename__ = "user_sessions"

    __table_args__ = (
        Index(
            "uq_user_sessions_active_device",
            "user_id",
            "active_device_type",
            unique=True
        ),
        Index(
            "idx_user_sessions_expires_at",
            "expires_at"
        ),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 所属用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # Session Token 的 SHA-256 哈希值
    session_token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True
    )

    # 设备类型：pc / mobile
    device_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # 生成列：只有未撤销的 Session 才占用设备类型唯一名额
    active_device_type: Mapped[str | None] = mapped_column(
        String(20),
        Computed(
            """
            CASE
                WHEN revoked_at IS NULL THEN device_type
                ELSE NULL
            END
            """,
            persisted=True
        )
    )

    # Session 过期时间
    expires_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    # Session 撤销时间
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Session 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 多个 UserSession 对应一个 User
    user: Mapped["User"] = relationship(
        back_populates="user_sessions"
    )

    # 一个 UserSession 对应多个 RefreshToken
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user_session"
    )