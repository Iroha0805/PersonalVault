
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


class PostView(db.Model):
    __tablename__ = "post_views"

    # 同一用户对同一篇文章只能产生一条浏览记录
    __table_args__ = (
        UniqueConstraint(
            "post_id",
            "user_id",
            name="uq_post_views_post_user"
        ),
        Index("idx_post_views_user_id", "user_id"),
    )

    # 主键 ID
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    # 被浏览的文章 ID
    post_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("posts.id"),
        nullable=False
    )

    # 浏览用户 ID
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False
    )

    # 首次浏览时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 被浏览的文章
    post: Mapped["Post"] = relationship(
        back_populates="views"
    )

    # 浏览用户
    user: Mapped["User"] = relationship(
        back_populates="post_views"
    )
