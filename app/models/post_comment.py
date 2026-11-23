
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    DateTime,
    Index,
    func
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.post import Post
    from app.models.user import User
    from app.models.post_comment_like import PostCommentLike


class PostComment(db.Model):
    __tablename__ = "post_comments"

    # 普通索引：加快按文章、用户和父评论查询
    __table_args__ = (
        Index("idx_post_comments_post_id", "post_id"),
        Index("idx_post_comments_user_id", "user_id"),
        Index("idx_post_comments_parent_id", "parent_comment_id"),
        Index("idx_post_comments_created_at", "created_at"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 所属文章 ID
    post_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("posts.id"),
        nullable=False
    )

    # 评论用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 父评论 ID：NULL 表示直接评论文章
    parent_comment_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("post_comments.id"),
        nullable=True
    )

    # 评论正文
    content: Mapped[str] = mapped_column(
        LONGTEXT,
        nullable=False
    )

    # 评论状态：1 正常，2 已删除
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

    # 所属文章
    post: Mapped["Post"] = relationship(
        back_populates="comments"
    )

    # 评论作者
    user: Mapped["User"] = relationship(
        back_populates="post_comments"
    )

    # 父评论
    parent: Mapped["PostComment | None"] = relationship(
        back_populates="replies",
        remote_side="PostComment.id"
    )

    # 子回复
    replies: Mapped[list["PostComment"]] = relationship(
        back_populates="parent"
    )

        # 一对多：评论收到的点赞记录
    likes: Mapped[list["PostCommentLike"]] = relationship(
        back_populates="comment"
    )
