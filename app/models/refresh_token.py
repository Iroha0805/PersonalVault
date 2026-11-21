from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Index,
    func
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


if TYPE_CHECKING:
    from app.models.user import User
    from app.models.user_session import UserSession


class RefreshToken(db.Model):
    __tablename__ = "refresh_tokens"

    # 普通索引：加快按用户、Session 和过期时间查询
    __table_args__ = (
        Index("idx_refresh_tokens_user_id", "user_id"),
        Index("idx_refresh_tokens_session_id", "session_id"),
        Index("idx_refresh_tokens_expires_at", "expires_at"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 所属用户 ID，关联 users 表
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 所属登录会话 ID，关联 user_sessions 表
    session_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("user_sessions.id"),
        nullable=False
    )

    # Token 哈希值，必须唯一
    token_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )

    # Token 过期时间
    expires_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    # Token 撤销时间，NULL 表示尚未撤销
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # 创建时间，由数据库自动生成
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 多个 RefreshToken 对应一个 User
    user: Mapped["User"] = relationship(
        back_populates="refresh_tokens"
    )

    # 多个 RefreshToken 对应一个 UserSession
    user_session: Mapped["UserSession"] = relationship(
        back_populates="refresh_tokens"
    )