
from sqlalchemy import select

from app.extensions import db
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.article import Article


# 用于区分“不修改 folder_id”和“将 folder_id 设置为 None”
_UNSET = object()


def _validate_title(title):
    """验证并规范化文章标题"""

    if not isinstance(title, str):
        raise ValueError("文章标题必须是字符串")

    title = title.strip()

    if not title:
        raise ValueError("文章标题不能为空")

    if len(title) > 200:
        raise ValueError("文章标题不能超过 200 个字符")

    return title


def _validate_content(content):
    """验证文章正文"""

    if not isinstance(content, str):
        raise ValueError("文章正文必须是字符串")

    return content


def _get_owned_repository(user_id, repository_id, lock=False):
    """查询当前用户拥有的仓库"""

    statement = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id
    )

    if lock:
        statement = statement.with_for_update()

    return db.session.scalar(statement)


def _validate_folder(repository_id, folder_id, lock=False):
    """验证文件夹是否属于指定仓库"""

    if folder_id is None:
        return None

    statement = select(Folder).where(
        Folder.id == folder_id,
        Folder.repository_id == repository_id
    )

    if lock:
        statement = statement.with_for_update()

    return db.session.scalar(statement)


def create_article(
    user_id,
    repository_id,
    title,
    content,
    folder_id=None
):
    """在指定仓库中创建文章"""

    # ① 验证文章标题和正文
    title = _validate_title(title)
    content = _validate_content(content)

    # ② 锁定仓库，避免与仓库内其他结构操作发生并发冲突
    repository = _get_owned_repository(
        user_id,
        repository_id,
        lock=True
    )

    if repository is None:
        db.session.rollback()
        return None

    try:
        # ③ 如果指定了文件夹，验证它属于当前仓库
        folder = _validate_folder(
            repository_id,
            folder_id,
            lock=True
        )

        if folder_id is not None and folder is None:
            raise ValueError("指定的文件夹不存在或不属于当前仓库")

        # ④ 创建文章记录
        article = Article(
            repository_id=repository_id,
            folder_id=folder_id,
            title=title,
            content=content
        )

        db.session.add(article)

        # ⑤ 提交数据库事务
        db.session.commit()

        return article

    except Exception:
        db.session.rollback()
        raise


def get_owned_article(user_id, article_id):
    """查询当前用户拥有的正常文章"""

    # ① 通过仓库关联验证文章归属
    # ② 只允许查询正常文章，排除回收站中的文章
    article = db.session.scalar(
        select(Article)
        .join(
            Repository,
            Article.repository_id == Repository.id
        )
        .where(
            Article.id == article_id,
            Repository.user_id == user_id,
            Article.status == 1
        )
    )

    return article


def update_article(
    user_id,
    article_id,
    title=None,
    content=None,
    folder_id=_UNSET
):
    """修改文章标题、正文或所属文件夹"""

    # ① 判断本次请求是否至少提供了一个修改字段
    if title is None and content is None and folder_id is _UNSET:
        raise ValueError("没有提供需要修改的内容")

    # ② 验证实际提供的字段
    if title is not None:
        title = _validate_title(title)

    if content is not None:
        content = _validate_content(content)

    # ③ 先查询文章所属仓库 ID
    article_info = db.session.execute(
        select(
            Article.id,
            Article.repository_id
        )
        .where(
            Article.id == article_id,
            Article.status == 1
        )
    ).first()

    if article_info is None:
        return None

    repository_id = article_info.repository_id

    try:
        # ④ 先锁仓库，再锁文章，保持仓库资源操作的锁定顺序
        repository = _get_owned_repository(
            user_id,
            repository_id,
            lock=True
        )

        if repository is None:
            db.session.rollback()
            return None

        article = db.session.scalar(
            select(Article)
            .where(
                Article.id == article_id,
                Article.repository_id == repository_id,
                Article.status == 1
            )
            .with_for_update()
        )

        if article is None:
            db.session.rollback()
            return None

        # ⑤ 如果提供了标题，则修改标题
        if title is not None:
            article.title = title

        # ⑥ 如果提供了正文，则修改正文
        if content is not None:
            article.content = content

        # ⑦ 如果提供了 folder_id，则验证并修改所属文件夹
        if folder_id is not _UNSET:

            folder = _validate_folder(
                repository_id,
                folder_id,
                lock=True
            )

            if folder_id is not None and folder is None:
                raise ValueError("指定的文件夹不存在或不属于当前仓库")

            article.folder_id = folder_id

        # ⑧ 提交修改
        db.session.commit()

        return article

    except Exception:
        db.session.rollback()
        raise


def delete_article(user_id, article_id):
    """将文章移入回收站"""

    # 复用统一回收站服务，不在文章服务中重复实现软删除逻辑
    from app.services.recycle_bin_service import (
        move_article_to_recycle_bin
    )

    return move_article_to_recycle_bin(
        user_id,
        article_id
    )
