
from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    g,
    current_app
)

from app.utils.auth import token_required

from app.services.resource_service import (
    get_repository_resources
)


resource_bp = Blueprint("resource", __name__)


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


def _serialize_resource(resource):
    """将资源数据转换为 JSON 可序列化的数据"""

    result = resource.copy()

    for field in ("created_at", "updated_at"):
        value = result.get(field)

        if value is not None:
            result[field] = value.isoformat()

    return result


@resource_bp.route("/resources")
def resources():
    """资源中心页面"""

    return render_template("resources.html")


@resource_bp.route(
    "/api/repositories/<int:repository_id>/resources",
    methods=["GET"]
)
@token_required
def get_repository_resources_api(repository_id):
    """获取指定仓库的资源列表"""

    user_id = g.current_user.id

    try:
        # ① 获取并验证文件夹 ID
        folder_id = request.args.get("folder_id")

        if folder_id is not None and folder_id != "":
            folder_id = _validate_positive_integer(
                folder_id,
                "文件夹 ID"
            )
        else:
            folder_id = None

        # ② 获取搜索关键词和资源类型
        search_term = request.args.get("search_term")

        resource_type = request.args.get(
            "resource_type",
            "all"
        )

        # ③ 调用资源服务查询仓库资源
        items = get_repository_resources(
            user_id=user_id,
            repository_id=repository_id,
            folder_id=folder_id,
            search_term=search_term,
            resource_type=resource_type
        )

        # ④ 仓库不存在或不属于当前用户
        if items is None:
            return _error("仓库不存在或无权访问", 404)

        # ⑤ 转换时间字段，统一返回 JSON 数据
        data = [
            _serialize_resource(item)
            for item in items
        ]

        return _success(
            data=data,
            message="获取仓库资源成功"
        )

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("获取仓库资源失败")
        return _error("获取仓库资源失败", 500)
