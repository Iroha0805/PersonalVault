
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
    from app.models.post import Post
    from app.models.user import User


class PostLike(db.Model):
    __tablename__ = "post_likes"

    # 联合唯一约束：同一个用户对同一篇文章只能点赞一次
    # 普通索引：加快按用户查询点赞记录
    __table_args__ = (
        UniqueConstraint(
            "post_id",
            "user_id",
            name="uq_post_likes_post_user"
        ),
        Index("idx_post_likes_user_id", "user_id"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 被点赞的文章 ID
    post_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("posts.id"),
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

    # 被点赞的文章
    post: Mapped["Post"] = relationship(
        back_populates="likes"
    )

    # 点赞用户
    user: Mapped["User"] = relationship(
        back_populates="post_likes"
    )
