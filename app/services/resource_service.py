
from sqlalchemy import select, func, or_, and_, not_

from app.extensions import db
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.file import File
from app.models.article import Article


# 支持的资源类型
RESOURCE_TYPES = {
    "all",
    "article",
    "image",
    "video",
    "file"
}


def _apply_name_search(statement, column, search_term):
    """为查询添加名称模糊匹配条件"""

    # 转义 SQL LIKE 中具有特殊含义的字符，
    # 避免用户输入的 % 和 _ 被当作通配符。
    escaped_term = (
        search_term
        .replace("/", "//")
        .replace("%", "/%")
        .replace("_", "/_")
    )

    return statement.where(
        column.ilike(f"%{escaped_term}%", escape="/")
    )


def get_repository_resources(
    user_id,
    repository_id,
    folder_id=None,
    search_term=None,
    resource_type="all"
):
    """
    获取仓库资源。

    普通浏览：
        只获取当前目录的直接子资源。

    搜索或类型筛选：
        搜索当前仓库的所有层级，不受当前目录限制。

    File 和 Article 只返回 status=1 的正常资源。
    """

    # ① 验证资源类型
    if resource_type not in RESOURCE_TYPES:
        raise ValueError("不支持的资源类型")

    # ② 规范化搜索关键词
    if search_term is not None:

        if not isinstance(search_term, str):
            raise ValueError("搜索关键词必须是字符串")

        search_term = search_term.strip()

    else:
        search_term = ""

    # ③ 验证仓库归属
    repository = db.session.scalar(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.user_id == user_id
        )
    )

    if repository is None:
        return None

    # ④ 验证当前文件夹是否属于当前仓库
    if folder_id is not None:

        folder = db.session.scalar(
            select(Folder).where(
                Folder.id == folder_id,
                Folder.repository_id == repository_id
            )
        )

        if folder is None:
            return None

    # ⑤ 判断是否进入搜索模式
    search_mode = (
        bool(search_term)
        or resource_type != "all"
    )

    resources = []

    # ==================================================
    # 搜索模式：搜索当前仓库的所有层级
    # ==================================================
    if search_mode:

        # ⑥ 搜索文件夹
        if resource_type == "all":

            folder_query = select(Folder).where(
                Folder.repository_id == repository_id
            )

            if search_term:
                folder_query = _apply_name_search(
                    folder_query,
                    Folder.name,
                    search_term
                )

            folders = db.session.scalars(folder_query).all()

            for folder in folders:
                resources.append({
                    "id": folder.id,
                    "type": "folder",
                    "name": folder.name,
                    "folder_id": folder.parent_id,
                    "created_at": folder.created_at,
                    "updated_at": folder.updated_at
                })

        # ⑦ 搜索文章
        if resource_type in {"all", "article"}:

            article_query = select(Article).where(
                Article.repository_id == repository_id,

                # 只查询正常文章，排除已进入回收站的文章
                Article.status == 1
            )

            if search_term:
                article_query = _apply_name_search(
                    article_query,
                    Article.title,
                    search_term
                )

            articles = db.session.scalars(article_query).all()

            for article in articles:
                resources.append({
                    "id": article.id,
                    "type": "article",
                    "name": article.title,
                    "folder_id": article.folder_id,
                    "created_at": article.created_at,
                    "updated_at": article.updated_at
                })

        # ⑧ 搜索文件、图片和视频
        if resource_type in {"all", "image", "video", "file"}:

            file_query = select(File).where(
                File.repository_id == repository_id,

                # 只查询正常文件，排除已进入回收站的文件
                File.status == 1
            )

            if search_term:
                file_query = _apply_name_search(
                    file_query,
                    File.original_name,
                    search_term
                )

            # 根据 MIME 类型区分图片、视频和其他文件
            mime_type = func.lower(File.mime_type)

            is_image = mime_type.like("image/%")
            is_video = mime_type.like("video/%")

            if resource_type == "image":
                file_query = file_query.where(is_image)

            elif resource_type == "video":
                file_query = file_query.where(is_video)

            elif resource_type == "file":
                # 其他文件：既不是图片，也不是视频
                # MIME 类型未知的文件也归入其他文件
                file_query = file_query.where(
                    or_(
                        File.mime_type.is_(None),
                        and_(
                            not_(is_image),
                            not_(is_video)
                        )
                    )
                )

            files = db.session.scalars(file_query).all()

            for file in files:
                resources.append({
                    "id": file.id,
                    "type": "file",
                    "name": file.original_name,
                    "folder_id": file.folder_id,
                    "file_size": file.file_size,
                    "mime_type": file.mime_type,
                    "created_at": file.created_at,
                    "updated_at": file.updated_at
                })

    # ==================================================
    # 普通浏览模式：只查询当前目录的直接子资源
    # ==================================================
    else:

        # ⑨ 查询当前目录下的直接子文件夹
        folders = db.session.scalars(
            select(Folder).where(
                Folder.repository_id == repository_id,
                Folder.parent_id == folder_id
            )
        ).all()

        # ⑩ 查询当前目录下的正常文件
        files = db.session.scalars(
            select(File).where(
                File.repository_id == repository_id,
                File.folder_id == folder_id,
                File.status == 1
            )
        ).all()

        # ⑪ 查询当前目录下的正常文章
        articles = db.session.scalars(
            select(Article).where(
                Article.repository_id == repository_id,
                Article.folder_id == folder_id,
                Article.status == 1
            )
        ).all()

        # ⑫ 将不同模型转换为统一资源结构
        for folder in folders:
            resources.append({
                "id": folder.id,
                "type": "folder",
                "name": folder.name,
                "folder_id": folder.parent_id,
                "created_at": folder.created_at,
                "updated_at": folder.updated_at
            })

        for file in files:
            resources.append({
                "id": file.id,
                "type": "file",
                "name": file.original_name,
                "folder_id": file.folder_id,
                "file_size": file.file_size,
                "mime_type": file.mime_type,
                "created_at": file.created_at,
                "updated_at": file.updated_at
            })

        for article in articles:
            resources.append({
                "id": article.id,
                "type": "article",
                "name": article.title,
                "folder_id": article.folder_id,
                "created_at": article.created_at,
                "updated_at": article.updated_at
            })

    # ⑬ 排序：文件夹优先，其余资源按创建时间和 ID 倒序
    resources.sort(
        key=lambda item: (
            item["type"] == "folder",
            item["created_at"],
            item["id"]
        ),
        reverse=True
    )

    return resources
