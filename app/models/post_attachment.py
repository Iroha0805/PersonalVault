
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
    from app.models.post import Post


class PostAttachment(db.Model):
    __tablename__ = "post_attachments"

    # 普通索引：加快按文章查询附件
    __table_args__ = (
        Index("idx_post_attachments_post_id", "post_id"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 所属资源中心文章 ID
    post_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("posts.id"),
        nullable=False
    )

    # 上传时的原始文件名
    original_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # 服务器实际存储标识
    storage_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )

    # 文件 MIME 类型
    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # 文件大小，单位字节
    file_size: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False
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

    # 所属文章
    post: Mapped["Post"] = relationship(
        back_populates="attachments"
    )
