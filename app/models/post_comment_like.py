
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    DateTime,
    Index,
    UniqueConstraint,
    func
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db

if TYPE_CHECKING:
    from app.models.post_comment import PostComment
    from app.models.user import User


class PostCommentLike(db.Model):
    __tablename__ = "post_comment_likes"

    # 同一用户对同一条评论只能点赞一次
    __table_args__ = (
        UniqueConstraint(
            "comment_id",
            "user_id",
            name="uq_post_comment_likes_comment_user"
        ),
        Index("idx_post_comment_likes_user_id", "user_id"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 被点赞的评论 ID
    comment_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("post_comments.id"),
        nullable=False
    )

    # 点赞用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 点赞时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 被点赞的评论
    comment: Mapped["PostComment"] = relationship(
        back_populates="likes"
    )

    # 点赞用户
    user: Mapped["User"] = relationship(
        back_populates="comment_likes"
    )
