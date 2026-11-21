
from flask import Blueprint, render_template, request, jsonify, g

from app.utils.auth import token_required

from app.services.repository_service import (
    create_repository,
    get_user_repositories,
    get_repository,
    update_repository,
    delete_repository
)


repository_bp = Blueprint("repository", __name__)


def success_response(data=None, message="操作成功", status=200):
    """统一成功响应"""

    return jsonify({
        "code": 200,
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
# GET /repositories
# 使用自定义 Cookie + 数据库 Session 认证
# =========================

@repository_bp.route("/repositories", methods=["GET"])
def repositories():
    return render_template("repositories.html")


# =========================
# 获取当前用户的全部仓库
# GET /api/repositories
# =========================

@repository_bp.route("/api/repositories", methods=["GET"])
@token_required
def list_repositories():

    # ① token_required 已经完成身份认证
    # 直接从请求上下文获取当前用户
    user_id = g.current_user.id

    # ② 查询当前用户自己的仓库
    repositories = get_user_repositories(user_id)

    # ③ 转换为 JSON 数据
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

    # ① 获取当前登录用户
    user_id = g.current_user.id

    # ② 获取前端 JSON 数据
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(400, "请求数据格式错误")

    # ③ 获取仓库名称和描述
    name = data.get("name")
    description = data.get("description")

    try:
        # ④ 调用业务服务创建仓库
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

    # ① 获取当前登录用户
    user_id = g.current_user.id

    # ② 只查询当前用户拥有的仓库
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

    # ① 获取当前登录用户
    user_id = g.current_user.id

    # ② 获取前端 JSON 数据
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(400, "请求数据格式错误")

    # ③ 只允许修改名称和描述
    allowed_fields = {"name", "description"}

    if not data or not set(data.keys()).issubset(allowed_fields):
        return error_response(400, "请求参数不正确")

    try:
        # ④ 调用业务服务修改仓库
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

    # ① 获取当前登录用户
    user_id = g.current_user.id

    # ② 调用业务服务删除仓库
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
