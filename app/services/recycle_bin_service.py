
import logging
import re
from pathlib import Path

from flask import current_app
from sqlalchemy import delete, func, select, text

from app.extensions import db

from app.models.recycle_bin import RecycleBin
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.file import File
from app.models.article import Article

from app.models.post import Post
from app.models.post_attachment import PostAttachment
from app.models.post_like import PostLike
from app.models.post_comment import PostComment
from app.models.post_comment_like import PostCommentLike
from app.models.post_favorite import PostFavorite
from app.models.post_view import PostView


logger = logging.getLogger(__name__)


# 回收站资源类型编码
RESOURCE_TYPE_FILE = 1
RESOURCE_TYPE_ARTICLE = 2
RESOURCE_TYPE_POST = 3

# 回收站资源默认保留天数
RECYCLE_BIN_RETENTION_DAYS = 30


def _get_storage_path(storage_key):
    """
    根据 storage_key 获取实际文件路径。

    执行顺序：
    1. 校验 storage_key 格式。
    2. 根据统一存储规则拼接路径。
    3. 解析绝对路径。
    4. 确保最终路径位于文件存储根目录内。
    """

    if not isinstance(storage_key, str):
        raise ValueError("无效的文件存储标识")

    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise ValueError("无效的文件存储标识")

    storage_root = Path(
        current_app.config["FILE_STORAGE_ROOT"]
    ).expanduser().resolve()

    file_path = (
        storage_root / storage_key[:2] / storage_key
    ).resolve()

    if storage_root not in file_path.parents:
        raise ValueError("文件路径不合法")

    return file_path


def _remove_physical_files(storage_keys):
    """
    删除数据库事务提交后的物理文件。

    数据库记录先删除并提交，之后才删除磁盘文件。
    """

    for storage_key in storage_keys:
        try:
            file_path = _get_storage_path(storage_key)

            if file_path.is_file():
                file_path.unlink()

        except Exception:
            logger.exception(
                "删除物理文件失败，storage_key=%s",
                storage_key
            )


def _get_owned_repository(user_id, repository_id, lock=False):
    """获取当前用户拥有的仓库。"""

    statement = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id
    )

    if lock:
        statement = statement.with_for_update()

    return db.session.scalar(statement)


def _get_owned_recycle_bin_resource(
    user_id,
    recycle_bin_id,
    lock=False
):
    """
    获取当前用户有权操作的回收站记录及对应资源。

    执行顺序：
    1. 查询回收站记录。
    2. 查询资源并验证实际归属。
    3. 修改操作需要加锁时，先锁仓库。
    4. 锁定回收站记录。
    5. 锁定对应资源。
    6. 检查资源是否确实处于回收站状态。
    """

    # 1. 先读取回收站记录。
    record = db.session.scalar(
        select(RecycleBin).where(
            RecycleBin.id == recycle_bin_id,
            RecycleBin.user_id == user_id
        )
    )

    if record is None:
        raise ValueError("回收站记录不存在")

    # 2. 根据资源类型查询实际资源，并验证归属。
    if record.resource_type == RESOURCE_TYPE_FILE:
        resource = db.session.scalar(
            select(File)
            .join(
                Repository,
                File.repository_id == Repository.id
            )
            .where(
                File.id == record.resource_id,
                Repository.user_id == user_id
            )
        )

    elif record.resource_type == RESOURCE_TYPE_ARTICLE:
        resource = db.session.scalar(
            select(Article)
            .join(
                Repository,
                Article.repository_id == Repository.id
            )
            .where(
                Article.id == record.resource_id,
                Repository.user_id == user_id
            )
        )

    elif record.resource_type == RESOURCE_TYPE_POST:
        resource = db.session.scalar(
            select(Post).where(
                Post.id == record.resource_id,
                Post.user_id == user_id
            )
        )

    else:
        raise ValueError("不支持的回收站资源类型")

    if resource is None:
        raise ValueError("回收站对应的资源不存在")

    # 3. 修改操作需要加锁时，按照统一顺序执行。
    if lock:

        # 仓库资源先锁 Repository。
        if record.resource_type in (
            RESOURCE_TYPE_FILE,
            RESOURCE_TYPE_ARTICLE
        ):
            repository = _get_owned_repository(
                user_id,
                resource.repository_id,
                lock=True
            )

            if repository is None:
                raise ValueError("原仓库不存在或无权访问")

        # 4. 锁定回收站记录。
        record = db.session.scalar(
            select(RecycleBin)
            .where(
                RecycleBin.id == recycle_bin_id,
                RecycleBin.user_id == user_id
            )
            .with_for_update()
        )

        if record is None:
            raise ValueError("回收站记录不存在")

        # 检查锁等待期间，记录是否发生变化。
        expected_type = (
            RESOURCE_TYPE_FILE
            if isinstance(resource, File)
            else RESOURCE_TYPE_ARTICLE
            if isinstance(resource, Article)
            else RESOURCE_TYPE_POST
        )

        if (
            record.resource_type != expected_type
            or record.resource_id != resource.id
        ):
            raise ValueError("回收站记录已经发生变化")

        # 5. 锁定实际资源。
        if record.resource_type == RESOURCE_TYPE_FILE:
            resource = db.session.scalar(
                select(File)
                .where(
                    File.id == record.resource_id,
                    File.repository_id == repository.id
                )
                .with_for_update()
            )

        elif record.resource_type == RESOURCE_TYPE_ARTICLE:
            resource = db.session.scalar(
                select(Article)
                .where(
                    Article.id == record.resource_id,
                    Article.repository_id == repository.id
                )
                .with_for_update()
            )

        else:
            resource = db.session.scalar(
                select(Post)
                .where(
                    Post.id == record.resource_id,
                    Post.user_id == user_id
                )
                .with_for_update()
            )

    if resource is None:
        raise ValueError("回收站对应的资源不存在")

    # 6. 验证资源状态。
    if resource.status != 2:
        raise ValueError("资源当前不处于回收站状态")

    return record, resource


def move_file_to_recycle_bin(user_id, file_id):
    """将仓库文件放入回收站。"""

    try:
        # 1. 查询文件，确定所属仓库。
        file = db.session.scalar(
            select(File).where(File.id == file_id)
        )

        if file is None:
            raise ValueError("文件不存在")

        # 2. 先锁仓库。
        repository = _get_owned_repository(
            user_id,
            file.repository_id,
            lock=True
        )

        if repository is None:
            raise ValueError("文件不存在或无权操作")

        # 3. 再锁文件。
        file = db.session.scalar(
            select(File)
            .where(
                File.id == file_id,
                File.repository_id == repository.id
            )
            .with_for_update()
        )

        if file is None:
            raise ValueError("文件不存在")

        if file.status != 1:
            raise ValueError("文件已经处于回收站中")

        # 4. 修改文件状态。
        file.status = 2

        # 5. 创建回收站记录。
        # deleted_at 使用模型定义的数据库默认时间。
        record = RecycleBin(
            user_id=user_id,
            resource_type=RESOURCE_TYPE_FILE,
            resource_id=file.id,
            original_folder_id=file.folder_id
        )

        db.session.add(record)

        # 6. 提交事务。
        db.session.commit()

        return record

    except Exception:
        db.session.rollback()
        raise


def move_article_to_recycle_bin(user_id, article_id):
    """将仓库文章放入回收站。"""

    try:
        # 1. 查询文章，确定所属仓库。
        article = db.session.scalar(
            select(Article).where(Article.id == article_id)
        )

        if article is None:
            raise ValueError("文章不存在")

        # 2. 先锁仓库。
        repository = _get_owned_repository(
            user_id,
            article.repository_id,
            lock=True
        )

        if repository is None:
            raise ValueError("文章不存在或无权操作")

        # 3. 再锁文章。
        article = db.session.scalar(
            select(Article)
            .where(
                Article.id == article_id,
                Article.repository_id == repository.id
            )
            .with_for_update()
        )

        if article is None:
            raise ValueError("文章不存在")

        if article.status != 1:
            raise ValueError("文章已经处于回收站中")

        # 4. 修改文章状态。
        article.status = 2

        # 5. 创建回收站记录。
        record = RecycleBin(
            user_id=user_id,
            resource_type=RESOURCE_TYPE_ARTICLE,
            resource_id=article.id,
            original_folder_id=article.folder_id
        )

        db.session.add(record)

        # 6. 提交事务。
        db.session.commit()

        return record

    except Exception:
        db.session.rollback()
        raise


def move_post_to_recycle_bin(user_id, post_id):
    """将资源中心文章放入回收站。"""

    try:
        # 1. 锁定当前用户拥有的文章。
        post = db.session.scalar(
            select(Post)
            .where(
                Post.id == post_id,
                Post.user_id == user_id
            )
            .with_for_update()
        )

        if post is None:
            raise ValueError("文章不存在或无权操作")

        if post.status != 1:
            raise ValueError("文章已经处于回收站中")

        # 2. 修改文章回收站状态。
        # 保留原 publish_status 和 visibility。
        post.status = 2
        post.deleted_at = func.current_timestamp()

        # 3. 创建回收站记录。
        record = RecycleBin(
            user_id=user_id,
            resource_type=RESOURCE_TYPE_POST,
            resource_id=post.id,
            original_folder_id=None
        )

        db.session.add(record)

        # 4. 提交事务。
        db.session.commit()

        return record

    except Exception:
        db.session.rollback()
        raise


def get_recycle_bin_items(user_id, resource_type="all"):
    """获取当前用户的回收站资源"""

    resource_type_mapping = {
        "repository": (RESOURCE_TYPE_FILE, RESOURCE_TYPE_ARTICLE),
        "post": (RESOURCE_TYPE_POST,)
    }

    if resource_type not in ("all", *resource_type_mapping):
        raise ValueError("不支持的回收站资源类型")

    # ① 查询当前用户的回收站记录
    statement = select(RecycleBin).where(
        RecycleBin.user_id == user_id
    )

    if resource_type != "all":
        statement = statement.where(
            RecycleBin.resource_type.in_(
                resource_type_mapping[resource_type]
            )
        )

    statement = statement.order_by(
        RecycleBin.deleted_at.desc(),
        RecycleBin.id.desc()
    )

    records = db.session.scalars(statement).all()

    items = []

    # ② 逐条解析回收站记录，获取对应资源
    for record in records:

        try:
            _, resource = _get_owned_recycle_bin_resource(
                user_id,
                record.id
            )

        except ValueError as e:
            # ③ 记录失效数据的详细信息，避免静默跳过
            current_app.logger.warning(
                "回收站资源记录异常，已跳过："
                "recycle_bin_id=%s, "
                "resource_type=%s, "
                "resource_id=%s, "
                "reason=%s",
                record.id,
                record.resource_type,
                record.resource_id,
                str(e)
            )
            continue

        # ④ 根据资源类型获取对应的名称和类型
        if record.resource_type == RESOURCE_TYPE_FILE:
            item_name = resource.original_name
            item_type = "file"

        elif record.resource_type == RESOURCE_TYPE_ARTICLE:
            item_name = resource.title
            item_type = "article"

        else:
            item_name = resource.title
            item_type = "post"

        # ⑤ 组织前端需要的数据
        items.append({
            "recycle_bin_id": record.id,
            "resource_type": item_type,
            "resource_id": record.resource_id,
            "name": item_name,
            "original_folder_id": record.original_folder_id,
            "deleted_at": record.deleted_at
        })

    return items


def _validate_restore_location(resource, record, user_id):
    """
    检查仓库资源原来的仓库和文件夹是否仍然有效。

    执行顺序：
    1. 验证所属仓库仍归当前用户。
    2. 验证回收站记录和资源原始位置一致。
    3. 验证原文件夹仍属于原仓库。
    """

    repository = _get_owned_repository(
        user_id,
        resource.repository_id
    )

    if repository is None:
        raise ValueError("原仓库不存在或无权访问")

    if resource.folder_id != record.original_folder_id:
        raise ValueError("资源原始位置信息不一致，无法恢复")

    if record.original_folder_id is None:
        return

    folder = db.session.scalar(
        select(Folder).where(
            Folder.id == record.original_folder_id,
            Folder.repository_id == repository.id
        )
    )

    if folder is None:
        raise ValueError("原文件夹不存在，无法恢复")


def restore_recycle_bin_item(user_id, recycle_bin_id):
    """恢复回收站中的资源。"""

    try:
        # 1. 查询并锁定回收站记录和对应资源。
        record, resource = _get_owned_recycle_bin_resource(
            user_id,
            recycle_bin_id,
            lock=True
        )

        # 2. 根据资源类型执行恢复。
        if record.resource_type in (
            RESOURCE_TYPE_FILE,
            RESOURCE_TYPE_ARTICLE
        ):
            # 验证原仓库和原文件夹。
            _validate_restore_location(
                resource,
                record,
                user_id
            )

            # 恢复正常状态，原 repository_id 和 folder_id 不变。
            resource.status = 1

        elif record.resource_type == RESOURCE_TYPE_POST:
            # 恢复文章状态和删除时间。
            # publish_status 和 visibility 保持原样。
            resource.status = 1
            resource.deleted_at = None

        # 3. 删除回收站记录。
        db.session.delete(record)

        # 4. 提交恢复操作。
        db.session.commit()

        return resource

    except Exception:
        db.session.rollback()
        raise


def _permanently_delete_resource(record, resource):
    """
    根据资源类型彻底删除资源。

    返回需要在数据库提交成功后删除的磁盘文件标识。
    """

    storage_keys = []

    if record.resource_type == RESOURCE_TYPE_FILE:
        # 1. 记录文件的物理存储标识。
        storage_keys.append(resource.storage_key)

        # 2. 删除文件数据库记录。
        db.session.execute(
            delete(File).where(
                File.id == resource.id
            )
        )

    elif record.resource_type == RESOURCE_TYPE_ARTICLE:
        # 文章没有关联磁盘文件。
        db.session.execute(
            delete(Article).where(
                Article.id == resource.id
            )
        )

    elif record.resource_type == RESOURCE_TYPE_POST:
        # 1. 查询附件，收集物理存储标识。
        attachments = db.session.scalars(
            select(PostAttachment).where(
                PostAttachment.post_id == resource.id
            )
        ).all()

        storage_keys.extend(
            attachment.storage_key
            for attachment in attachments
        )

        # 2. 查询该文章所有评论 ID。
        comment_ids = select(PostComment.id).where(
            PostComment.post_id == resource.id
        )

        # 3. 先删除评论点赞记录。
        db.session.execute(
            delete(PostCommentLike).where(
                PostCommentLike.comment_id.in_(comment_ids)
            )
        )

        # 4. 先删除回复，再删除一级评论。
        db.session.execute(
            delete(PostComment).where(
                PostComment.post_id == resource.id,
                PostComment.parent_comment_id.is_not(None)
            )
        )

        db.session.execute(
            delete(PostComment).where(
                PostComment.post_id == resource.id
            )
        )

        # 5. 删除文章点赞记录。
        db.session.execute(
            delete(PostLike).where(
                PostLike.post_id == resource.id
            )
        )

        # 6. 删除文章收藏记录。
        db.session.execute(
            delete(PostFavorite).where(
                PostFavorite.post_id == resource.id
            )
        )

        # 7. 删除文章浏览记录。
        db.session.execute(
            delete(PostView).where(
                PostView.post_id == resource.id
            )
        )

        # 8. 删除文章附件数据库记录。
        db.session.execute(
            delete(PostAttachment).where(
                PostAttachment.post_id == resource.id
            )
        )

        # 9. 最后删除文章本身。
        db.session.execute(
            delete(Post).where(
                Post.id == resource.id
            )
        )

    else:
        raise ValueError("不支持的回收站资源类型")

    # 10. 删除回收站记录。
    db.session.delete(record)

    return storage_keys


def permanently_delete_recycle_bin_item(user_id, recycle_bin_id):
    """彻底删除指定回收站资源。"""

    storage_keys = []

    try:
        # 1. 查询并锁定回收站记录和资源。
        record, resource = _get_owned_recycle_bin_resource(
            user_id,
            recycle_bin_id,
            lock=True
        )

        # 2. 删除资源数据库记录和关联数据。
        storage_keys = _permanently_delete_resource(
            record,
            resource
        )

        # 3. 先提交数据库事务。
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    # 4. 数据库提交成功后，再删除物理文件。
    _remove_physical_files(storage_keys)

    return True


def cleanup_expired_resources(batch_size=100):
    """
    清理超过 30 天的回收站资源。

    使用数据库时间计算过期边界。
    本函数只负责清理逻辑，不负责创建定时任务。
    """

    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size < 1
    ):
        raise ValueError("batch_size 必须是大于 0 的整数")

    try:
        # 1. 使用 MySQL 数据库时间计算 30 天前的时间。
        expired_records = db.session.scalars(
            select(RecycleBin)
            .where(
                RecycleBin.deleted_at <= text(
                    "DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 30 DAY)"
                )
            )
            .order_by(
                RecycleBin.deleted_at.asc(),
                RecycleBin.id.asc()
            )
            .limit(batch_size)
        ).all()

        # 2. 先保存 ID，避免后续提交使 ORM 对象过期。
        expired_items = [
            (record.user_id, record.id)
            for record in expired_records
        ]

        deleted_count = 0

        # 3. 逐条彻底删除，每条资源独立提交事务。
        for user_id, recycle_bin_id in expired_items:
            try:
                permanently_delete_recycle_bin_item(
                    user_id,
                    recycle_bin_id
                )

                deleted_count += 1

            except Exception:
                db.session.rollback()

                logger.exception(
                    "自动清理回收站资源失败，record_id=%s",
                    recycle_bin_id
                )

        return deleted_count

    except Exception:
        db.session.rollback()
        raise
