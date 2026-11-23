
from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy.exc import SQLAlchemyError

from app.utils.auth import token_required

from app.services.folder_service import (
    create_folder,
    get_folder,
    get_folders,
    update_folder,
    delete_folder
)




folder_bp = Blueprint("folder", __name__)


# =========================
# 统一响应
# =========================

def _success(message, data=None, status_code=200):
    """统一成功响应格式"""

    return jsonify({
        "code": status_code,
        "message": message,
        "data": data
    }), status_code


def _error(message, status_code):
    """统一错误响应格式"""

    return jsonify({
        "code": status_code,
        "message": message,
        "data": None
    }), status_code


# =========================
# 数据序列化与参数验证
# =========================

def _serialize_folder(folder):
    """将 Folder ORM 对象转换为 JSON 可序列化字典"""

    return {
        "id": folder.id,
        "repository_id": folder.repository_id,
        "parent_id": folder.parent_id,
        "name": folder.name,
        "created_at": folder.created_at.isoformat(),
        "updated_at": folder.updated_at.isoformat()
    }


def _serialize_resource(resource):
    """将统一资源数据转换为 JSON 可序列化格式"""

    result = resource.copy()

    # datetime 不能直接作为普通 JSON 数据返回，需要转换成字符串
    result["created_at"] = result["created_at"].isoformat()
    result["updated_at"] = result["updated_at"].isoformat()

    return result


def _validate_positive_integer(value):
    """验证是否为正整数，布尔值不允许通过"""

    return type(value) is int and value > 0


# =========================
# 创建文件夹
# POST /api/repositories/<repository_id>/folders
# =========================

@folder_bp.route(
    "/api/repositories/<int:repository_id>/folders",
    methods=["POST"]
)
@token_required
def create_folder_route(repository_id):
    """创建文件夹"""

    if not _validate_positive_integer(repository_id):
        return _error("仓库 ID 必须是正整数", 400)

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error("请求数据必须是 JSON 对象", 400)

    if "name" not in data:
        return _error("缺少文件夹名称", 400)

    name = data["name"]
    parent_id = data.get("parent_id")

    if parent_id is not None:
        if not _validate_positive_integer(parent_id):
            return _error("父文件夹 ID 必须是正整数", 400)

    try:
        user_id = g.current_user.id

        folder = create_folder(
            user_id=user_id,
            repository_id=repository_id,
            name=name,
            parent_id=parent_id
        )

        return _success(
            "文件夹创建成功",
            _serialize_folder(folder),
            201
        )

    except ValueError as error:
        return _error(str(error), 400)

    except SQLAlchemyError:
        current_app.logger.exception("创建文件夹时发生数据库错误")
        return _error("服务器内部错误", 500)


# =========================
# 查询直接子文件夹
# GET /api/repositories/<repository_id>/folders
# =========================

@folder_bp.route(
    "/api/repositories/<int:repository_id>/folders",
    methods=["GET"]
)
@token_required
def get_folders_route(repository_id):
    """查询仓库根目录或指定父目录下的直接子文件夹"""

    if not _validate_positive_integer(repository_id):
        return _error("仓库 ID 必须是正整数", 400)

    parent_id = request.args.get("parent_id")

    if parent_id is not None:
        try:
            parent_id = int(parent_id)
        except ValueError:
            return _error("父文件夹 ID 必须是正整数", 400)

        if parent_id <= 0:
            return _error("父文件夹 ID 必须是正整数", 400)

    try:
        user_id = g.current_user.id

        folders = get_folders(
            user_id=user_id,
            repository_id=repository_id,
            parent_id=parent_id
        )

        if folders is None:
            return _error("仓库或父文件夹不存在", 404)

        result = [
            _serialize_folder(folder)
            for folder in folders
        ]

        return _success("文件夹查询成功", result)

    except SQLAlchemyError:
        current_app.logger.exception("查询文件夹时发生数据库错误")
        return _error("服务器内部错误", 500)


# =========================
# 修改文件夹
# PATCH /api/folders/<folder_id>
# =========================

@folder_bp.route(
    "/api/folders/<int:folder_id>",
    methods=["PATCH"]
)
@token_required
def update_folder_route(folder_id):
    """修改文件夹名称"""

    if not _validate_positive_integer(folder_id):
        return _error("文件夹 ID 必须是正整数", 400)

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return _error("请求数据必须是 JSON 对象", 400)

    if "name" not in data:
        return _error("缺少文件夹名称", 400)

    name = data["name"]

    try:
        user_id = g.current_user.id

        folder = update_folder(
            user_id=user_id,
            folder_id=folder_id,
            name=name
        )

        if folder is None:
            return _error("文件夹不存在或无权访问", 404)

        return _success(
            "文件夹修改成功",
            _serialize_folder(folder)
        )

    except ValueError as error:
        return _error(str(error), 400)

    except SQLAlchemyError:
        current_app.logger.exception("修改文件夹时发生数据库错误")
        return _error("服务器内部错误", 500)


# =========================
# 删除文件夹
# DELETE /api/folders/<folder_id>
# =========================

@folder_bp.route(
    "/api/folders/<int:folder_id>",
    methods=["DELETE"]
)
@token_required
def delete_folder_route(folder_id):
    """删除完全为空的文件夹"""

    if not _validate_positive_integer(folder_id):
        return _error("文件夹 ID 必须是正整数", 400)

    try:
        user_id = g.current_user.id

        folder = get_folder(
            user_id=user_id,
            folder_id=folder_id
        )

        if folder is None:
            return _error("文件夹不存在或无权访问", 404)

        deleted = delete_folder(
            user_id=user_id,
            folder_id=folder_id
        )

        if not deleted:
            return _error("文件夹不为空，无法删除", 409)

        return _success("文件夹删除成功")

    except SQLAlchemyError:
        current_app.logger.exception("删除文件夹时发生数据库错误")
        return _error("服务器内部错误", 500)



