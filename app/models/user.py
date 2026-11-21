
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


if TYPE_CHECKING:
    from app.models.user_profile import UserProfile
    from app.models.refresh_token import RefreshToken
    from app.models.login_log import LoginLog
    from app.models.repository import Repository
    from app.models.tag import Tag
    from app.models.resource_permission import ResourcePermission
    from app.models.share_link import ShareLink
    from app.models.favorite import Favorite
    from app.models.recycle_bin import RecycleBin
    from app.models.audit_log import AuditLog
    from app.models.storage_usage import StorageUsage
    from app.models.user_session import UserSession


class User(db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    username: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    status: Mapped[int] = mapped_column(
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

    # 一对一：用户资料
    profile: Mapped["UserProfile"] = relationship(
        back_populates="user"
    )

    # 一对多：刷新令牌
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user"
    )

    # 一对多：用户登录会话
    user_sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user"
    )

    # 一对多：登录日志
    login_logs: Mapped[list["LoginLog"]] = relationship(
        back_populates="user"
    )

    # 一对多：仓库
    repositories: Mapped[list["Repository"]] = relationship(
        back_populates="user"
    )

    # 一对多：标签
    tags: Mapped[list["Tag"]] = relationship(
        back_populates="user"
    )

    # 一对多：资源权限
    resource_permissions: Mapped[list["ResourcePermission"]] = relationship(
        back_populates="user"
    )

    # 一对多：分享链接
    share_links: Mapped[list["ShareLink"]] = relationship(
        back_populates="user"
    )

    # 一对多：收藏
    favorites: Mapped[list["Favorite"]] = relationship(
        back_populates="user"
    )

    # 一对多：回收站记录
    recycle_bin_records: Mapped[list["RecycleBin"]] = relationship(
        back_populates="user"
    )

    # 一对多：审计日志
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="user"
    )

    # 一对一：存储空间统计
    storage_usage: Mapped["StorageUsage | None"] = relationship(
        back_populates="user"
    )

    # 一对多：用户登录会话
    user_sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user"
    )
