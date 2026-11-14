
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import String, ForeignKey, DateTime, Index, func
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.repository import Repository
    from app.models.article import Article
    from app.models.file import File


class Folder(db.Model):
    __tablename__ = "folders"

    # 普通索引：加快按仓库和父文件夹查询
    __table_args__ = (
        Index("idx_folders_repository_id", "repository_id"),
        Index("idx_folders_parent_id", "parent_id"),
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

    # 父文件夹 ID；NULL 表示仓库根目录下的文件夹
    parent_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("folders.id"),
        nullable=True
    )

    # 文件夹名称
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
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

    # 当前文件夹的父文件夹；remote_side 指明自关联的父级一侧
    parent: Mapped["Folder | None"] = relationship(
        back_populates="children",
        remote_side="Folder.id"
    )

    # 当前文件夹下的直接子文件夹
    children: Mapped[list["Folder"]] = relationship(
        back_populates="parent"
    )

    # 当前文件夹所属的仓库
    repository: Mapped["Repository"] = relationship(
        back_populates="folders"
    )

    # 当前文件夹下的文章
    articles: Mapped[list["Article"]] = relationship(
        back_populates="folder"
    )

    # 当前文件夹下的文件
    files: Mapped[list["File"]] = relationship(
        back_populates="folder"
    )
