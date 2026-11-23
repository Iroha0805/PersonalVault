
from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    g,
    current_app
)

from app.utils.auth import token_required

from app.services.article_service import (
    create_article,
    get_owned_article,
    update_article,
    delete_article,
    _UNSET
)


article_bp = Blueprint("article", __name__)


def _success(data=None, message="操作成功"):
    """统一成功响应格式"""

    return jsonify({
        "success": True,
        "message": message,
        "data": data
    })


def _error(message, status_code=400):
    """统一失败响应格式"""

    return jsonify({
        "success": False,
        "message": message,
        "data": None
    }), status_code


def _serialize_article(article, include_content=True):
    """将文章模型转换为 JSON 可序列化的数据"""

    data = {
        "id": article.id,
        "repository_id": article.repository_id,
        "folder_id": article.folder_id,
        "title": article.title,
        "status": article.status,
        "created_at": article.created_at.isoformat(),
        "updated_at": article.updated_at.isoformat()
    }

    if include_content:
        data["content"] = article.content

    return data


def _validate_positive_integer(value, field_name):
    """验证正整数参数"""

    if isinstance(value, bool):
        raise ValueError(f"{field_name}必须是正整数")

    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name}必须是正整数")

    if value <= 0:
        raise ValueError(f"{field_name}必须是正整数")

    return value


def _get_json_body():
    """获取并验证 JSON 请求体"""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise ValueError("请求数据必须是 JSON 对象")

    return data


@article_bp.route("/articles")
def articles():
    """文章页面"""

    return render_template("articles.html")


@article_bp.route(
    "/api/repositories/<int:repository_id>/articles",
    methods=["POST"]
)
@token_required
def create_article_api(repository_id):
    """创建仓库文章"""

    user_id = g.current_user.id

    try:
        data = _get_json_body()

        title = data.get("title")
        content = data.get("content")
        folder_id = data.get("folder_id")

        if title is None:
            raise ValueError("文章标题不能为空")

        if content is None:
            raise ValueError("文章正文不能为空")

        if folder_id is not None:
            folder_id = _validate_positive_integer(
                folder_id,
                "文件夹 ID"
            )

        article = create_article(
            user_id=user_id,
            repository_id=repository_id,
            title=title,
            content=content,
            folder_id=folder_id
        )

        if article is None:
            return _error("仓库不存在或无权访问", 404)

        return _success(
            data=_serialize_article(article),
            message="文章创建成功"
        ), 201

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("创建文章失败")
        return _error("创建文章失败", 500)


@article_bp.route(
    "/api/articles/<int:article_id>",
    methods=["GET"]
)
@token_required
def get_article_api(article_id):
    """获取文章详情"""

    user_id = g.current_user.id

    try:
        article = get_owned_article(
            user_id,
            article_id
        )

        if article is None:
            return _error("文章不存在或无权访问", 404)

        return _success(
            data=_serialize_article(article),
            message="获取文章成功"
        )

    except Exception:
        current_app.logger.exception("获取文章失败")
        return _error("获取文章失败", 500)


@article_bp.route(
    "/api/articles/<int:article_id>",
    methods=["PUT"]
)
@token_required
def update_article_api(article_id):
    """修改文章"""

    user_id = g.current_user.id

    try:
        data = _get_json_body()

        allowed_fields = {
            "title",
            "content",
            "folder_id"
        }

        if not data:
            raise ValueError("没有提供需要修改的内容")

        if not set(data).issubset(allowed_fields):
            raise ValueError("请求中包含不支持的字段")

        if "title" in data and data["title"] is None:
            raise ValueError("文章标题不能为空")

        if "content" in data and data["content"] is None:
            raise ValueError("文章正文不能为空")

        if "folder_id" in data and data["folder_id"] is not None:
            data["folder_id"] = _validate_positive_integer(
                data["folder_id"],
                "文件夹 ID"
            )

        article = update_article(
            user_id=user_id,
            article_id=article_id,
            title=data.get("title"),
            content=data.get("content"),
            folder_id=data.get("folder_id", _UNSET)
        )

        if article is None:
            return _error("文章不存在或无权访问", 404)

        return _success(
            data=_serialize_article(article),
            message="文章修改成功"
        )

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("修改文章失败")
        return _error("修改文章失败", 500)



@article_bp.route(
    "/api/articles/<int:article_id>",
    methods=["DELETE"]
)
@token_required
def delete_article_api(article_id):
    """将文章移入回收站"""

    user_id = g.current_user.id

    try:
        # ① 调用服务层，将文章移入回收站
        recycle_bin_item = delete_article(
            user_id,
            article_id
        )

        # ② 服务层返回 None，说明文章不存在或无法操作
        if recycle_bin_item is None:
            return _error("文章不存在或无权操作", 404)

        # ③ 确认移入成功后再返回成功响应
        return _success(
            message="文章已移入回收站"
        )

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("移入回收站失败")
        return _error("移入回收站失败", 500)
