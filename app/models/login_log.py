
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Index,
    func
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.user import User


class LoginLog(db.Model):
    __tablename__ = "login_logs"

    # 普通索引：加快按用户、时间和 IP 查询登录记录
    __table_args__ = (
        Index("idx_login_logs_user_id", "user_id"),
        Index("idx_login_logs_created_at", "created_at"),
        Index("idx_login_logs_ip_address", "ip_address"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 用户 ID：允许为空，以便记录无法关联到用户的登录尝试
    user_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=True
    )

    # 用户登录时填写的账号标识
    login_identifier: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    # 登录请求来源 IP 地址
    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True
    )

    # 用户浏览器或客户端信息
    user_agent: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # 登录状态，例如成功或失败
    login_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False
    )

    # 登录失败原因
    failure_reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    # 登录记录创建时间，由数据库自动生成
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 多条登录记录对应一个用户；user_id 为空时没有关联用户
    user: Mapped["User | None"] = relationship(
        back_populates="login_logs"
    )
