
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


class PostFavorite(db.Model):
    __tablename__ = "post_favorites"

    # 同一个用户只能收藏同一篇文章一次
    __table_args__ = (
        UniqueConstraint(
            "post_id",
            "user_id",
            name="uq_post_favorites_post_user"
        ),
        Index("idx_post_favorites_user_id", "user_id"),
        Index("idx_post_favorites_created_at", "created_at"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 被收藏的文章 ID
    post_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("posts.id"),
        nullable=False
    )

    # 收藏用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 收藏时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 被收藏的文章
    post: Mapped["Post"] = relationship(
        back_populates="favorites"
    )

    # 收藏用户
    user: Mapped["User"] = relationship(
        back_populates="post_favorites"
    )
