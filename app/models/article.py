
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Index,
    func
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.repository import Repository
    from app.models.folder import Folder


class Article(db.Model):
    __tablename__ = "articles"

    # 普通索引：加快按仓库、文件夹和创建时间查询文章
    __table_args__ = (
        Index("idx_articles_repository_id", "repository_id"),
        Index("idx_articles_folder_id", "folder_id"),
        Index("idx_articles_created_at", "created_at"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 所属仓库 ID
    repository_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("repositories.id"),
        nullable=False
    )

    # 所属文件夹 ID；NULL 表示文章位于仓库根目录
    folder_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("folders.id"),
        nullable=True
    )

    # 文章标题
    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    # 文章正文，使用 LONGTEXT 存储较长内容
    content: Mapped[str] = mapped_column(
        LONGTEXT,
        nullable=False
    )

    # 文章状态，默认值为 1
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

    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )

    # 文章所属的仓库
    repository: Mapped["Repository"] = relationship(
        back_populates="articles"
    )

    # 文章所属的文件夹；文章可以不属于任何文件夹
    folder: Mapped["Folder | None"] = relationship(
        back_populates="articles"
    )
