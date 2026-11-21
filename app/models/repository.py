
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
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
    from app.models.folder import Folder
    from app.models.article import Article
    from app.models.file import File


class Repository(db.Model):
    __tablename__ = "repositories"

    # 普通索引和联合唯一约束
    __table_args__ = (
        # 根据用户 ID 查询仓库
        Index("idx_repositories_user_id", "user_id"),

        # 同一个用户不能创建同名仓库
        # 不同用户可以拥有同名仓库
        UniqueConstraint(
            "user_id",
            "name",
            name="uq_repositories_user_name"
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

    # 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )

    # 用户与仓库：多对一
    user: Mapped["User"] = relationship(
        back_populates="repositories"
    )

    # 仓库与文件夹：一对多
    folders: Mapped[list["Folder"]] = relationship(
        back_populates="repository"
    )

    # 仓库与文章：一对多
    articles: Mapped[list["Article"]] = relationship(
        back_populates="repository"
    )

    # 仓库与文件：一对多
    files: Mapped[list["File"]] = relationship(
        back_populates="repository"
    )
