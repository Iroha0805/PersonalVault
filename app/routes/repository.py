
from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    g,
    abort
)

from app.utils.auth import token_required

from app.services.repository_service import (
    create_repository,
    get_user_repositories,
    get_repository,
    update_repository,
    delete_repository
)

from app.services.folder_service import (
    get_folder,
    get_folder_breadcrumb
)


repository_bp = Blueprint("repository", __name__)


def success_response(data=None, message="操作成功", status=200):
    """统一成功响应"""

    return jsonify({
        "code": status,
        "data": data,
        "message": message
    }), status


def error_response(code, message):
    """统一失败响应"""

    return jsonify({
        "code": code,
        "data": None,
        "message": message
    }), code


def repository_to_dict(repository):
    """将仓库模型转换为字典"""

    return {
        "id": repository.id,
        "user_id": repository.user_id,
        "name": repository.name,
        "description": repository.description,
        "status": repository.status,
        "created_at": repository.created_at.isoformat(),
        "updated_at": repository.updated_at.isoformat()
    }


# =========================
# 仓库网页
# =========================

@repository_bp.route("/repositories", methods=["GET"])
def repositories():
    """仓库列表页面"""

    return render_template("repositories.html")


@repository_bp.route(
    "/repositories/<int:repository_id>",
    methods=["GET"]
)
def repository_page(repository_id):
    """仓库根目录页面"""

    # ① 从网页认证上下文获取当前用户
    user_id = g.current_user.id

    # ② 查询当前用户拥有的仓库
    repository = get_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    # ③ 仓库不存在或不属于当前用户，返回 404
    if repository is None:
        abort(404)

    # ④ 使用统一的仓库浏览模板
    # current_folder=None 表示当前处于仓库根目录
    return render_template(
        "repository_detail.html",
        repository=repository,
        current_folder=None
    )


@repository_bp.route(
    "/repositories/<int:repository_id>/folders/<int:folder_id>",
    methods=["GET"]
)
def folder_page(repository_id, folder_id):
    """指定文件夹页面"""

    # ① 获取当前用户 ID
    user_id = g.current_user.id

    # ② 验证仓库归属
    repository = get_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    if repository is None:
        abort(404)

    # ③ 查询当前文件夹
    folder = get_folder(
        user_id=user_id,
        folder_id=folder_id
    )

    if folder is None or folder.repository_id != repository_id:
        abort(404)

    # ④ 获取完整目录路径
    breadcrumb = get_folder_breadcrumb(
        user_id=user_id,
        repository_id=repository_id,
        folder_id=folder_id
    )

    if breadcrumb is None:
        abort(404)

    # ⑤ 将路径传递给模板
    return render_template(
        "repository_detail.html",
        repository=repository,
        current_folder=folder,
        breadcrumb=breadcrumb
    )


# =========================
# 获取当前用户的全部仓库
# GET /api/repositories
# =========================

@repository_bp.route("/api/repositories", methods=["GET"])
@token_required
def list_repositories():

    user_id = g.current_user.id

    repositories = get_user_repositories(user_id)

    data = [
        repository_to_dict(repository)
        for repository in repositories
    ]

    return success_response(data, "获取仓库列表成功")


# =========================
# 创建仓库
# POST /api/repositories
# =========================

@repository_bp.route("/api/repositories", methods=["POST"])
@token_required
def add_repository():

    user_id = g.current_user.id

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(400, "请求数据格式错误")

    name = data.get("name")
    description = data.get("description")

    try:
        repository = create_repository(
            user_id=user_id,
            name=name,
            description=description
        )

        return success_response(
            repository_to_dict(repository),
            "仓库创建成功",
            201
        )

    except ValueError as error:
        return error_response(400, str(error))


# =========================
# 获取指定仓库
# GET /api/repositories/<repository_id>
# =========================

@repository_bp.route(
    "/api/repositories/<int:repository_id>",
    methods=["GET"]
)
@token_required
def repository_detail(repository_id):

    user_id = g.current_user.id

    repository = get_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    if repository is None:
        return error_response(404, "仓库不存在")

    return success_response(
        repository_to_dict(repository),
        "获取仓库详情成功"
    )


# =========================
# 修改仓库
# PATCH /api/repositories/<repository_id>
# =========================

@repository_bp.route(
    "/api/repositories/<int:repository_id>",
    methods=["PATCH"]
)
@token_required
def edit_repository(repository_id):

    user_id = g.current_user.id

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(400, "请求数据格式错误")

    allowed_fields = {"name", "description"}

    if not data or not set(data.keys()).issubset(allowed_fields):
        return error_response(400, "请求参数不正确")

    try:
        repository = update_repository(
            user_id=user_id,
            repository_id=repository_id,
            **data
        )

        if repository is None:
            return error_response(404, "仓库不存在")

        return success_response(
            repository_to_dict(repository),
            "仓库修改成功"
        )

    except ValueError as error:
        return error_response(400, str(error))


# =========================
# 删除仓库
# DELETE /api/repositories/<repository_id>
# =========================

@repository_bp.route(
    "/api/repositories/<int:repository_id>",
    methods=["DELETE"]
)
@token_required
def remove_repository(repository_id):

    user_id = g.current_user.id

    deleted = delete_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    if not deleted:
        return error_response(
            400,
            "仓库不存在或仓库不为空，无法删除"
        )

    return success_response(
        None,
        "仓库删除成功"
    )
