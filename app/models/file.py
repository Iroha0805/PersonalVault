
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import String, ForeignKey, DateTime, Index, func
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.repository import Repository
    from app.models.folder import Folder


class File(db.Model):
    __tablename__ = "files"

    # 普通索引：加快按仓库、文件夹和创建时间查询文件
    __table_args__ = (
        Index("idx_files_repository_id", "repository_id"),
        Index("idx_files_folder_id", "folder_id"),
        Index("idx_files_created_at", "created_at"),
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

    # 所属文件夹 ID；NULL 表示文件位于仓库根目录
    folder_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("folders.id"),
        nullable=True
    )

    # 用户上传时的原始文件名
    original_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # 文件在服务器存储系统中的唯一标识
    storage_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )

    # 文件 MIME 类型，例如 image/png
    mime_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    # 文件大小，单位为字节
    file_size: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
        server_default="0"
    )

    # 文件校验值，可用于完整性校验
    checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True
    )

    # 文件状态，默认值为 1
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

    # 文件所属的仓库
    repository: Mapped["Repository"] = relationship(
        back_populates="files"
    )

    # 文件所属的文件夹；文件可以不属于任何文件夹
    folder: Mapped["Folder | None"] = relationship(
        back_populates="files"
    )
