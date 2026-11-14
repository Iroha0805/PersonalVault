
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import String, ForeignKey, DateTime, Index, func
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.folder import Folder
    from app.models.article import Article
    from app.models.file import File


class Repository(db.Model):
    __tablename__ = "repositories"

    # 普通索引：加快根据用户 ID 查询仓库
    __table_args__ = (
        Index("idx_repositories_user_id", "user_id"),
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

    # 仓库名称
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # 仓库描述
    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # 仓库状态，默认值 1
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False,
        server_default="1"
    )

    # 创建时间，由数据库自动生成
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 更新时间，插入时由数据库生成，更新时由 SQLAlchemy 更新
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )

    # 多个仓库可以属于同一个用户
    user: Mapped["User"] = relationship(
        back_populates="repositories"
    )

    # 一个仓库可以包含多个文件夹
    folders: Mapped[list["Folder"]] = relationship(
        back_populates="repository"
    )

    # 一个仓库可以包含多篇文章
    articles: Mapped[list["Article"]] = relationship(
        back_populates="repository"
    )

    # 一个仓库可以包含多个文件
    files: Mapped[list["File"]] = relationship(
        back_populates="repository"
    )
