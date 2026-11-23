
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
    from app.models.user import User
    from app.models.post_attachment import PostAttachment
    from app.models.post_like import PostLike
    from app.models.post_comment import PostComment
    from app.models.post_favorite import PostFavorite
    from app.models.post_view import PostView


class Post(db.Model):
    __tablename__ = "posts"

    # 普通索引：加快按作者、发布状态、可见性和发布时间查询
    __table_args__ = (
        Index("idx_posts_user_id", "user_id"),
        Index("idx_posts_publish_status", "publish_status"),
        Index("idx_posts_visibility", "visibility"),
        Index("idx_posts_status", "status"),
        Index("idx_posts_published_at", "published_at"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 作者用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 文章标题
    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    # 文章简介，可以为空
    summary: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # 文章正文
    content: Mapped[str] = mapped_column(
        LONGTEXT,
        nullable=False
    )

    # 发布状态：1 草稿，2 已发布
    publish_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False,
        server_default="1"
    )

    # 可见性：1 私密，2 公开
    visibility: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False,
        server_default="1"
    )

    # 浏览次数
    view_count: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
        server_default="0"
    )

    # 文章状态：1 正常，2 回收站
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True),
        nullable=False,
        server_default="1"
    )

    # 进入回收站的时间；正常文章为 NULL
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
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

    # 正式发布时间；草稿尚未发布时为 NULL
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # 文章作者
    # 文章作者，与 User.posts 建立双向关系
    user: Mapped["User"] = relationship(
        back_populates="posts"
    )

        # 一对多：文章附件
    attachments: Mapped[list["PostAttachment"]] = relationship(
        back_populates="post"
    )

        # 一对多：文章点赞记录
    likes: Mapped[list["PostLike"]] = relationship(
        back_populates="post"
    )

        # 一对多：文章评论
    comments: Mapped[list["PostComment"]] = relationship(
        back_populates="post"
    )

        # 一对多：文章收藏记录
    favorites: Mapped[list["PostFavorite"]] = relationship(
        back_populates="post"
    )

        # 一对多：文章浏览记录
    views: Mapped[list["PostView"]] = relationship(
        back_populates="post"
    )
