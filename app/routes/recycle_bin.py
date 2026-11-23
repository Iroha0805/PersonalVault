
from flask import Blueprint, render_template, request, jsonify, g, current_app

from app.utils.auth import token_required

from app.services.recycle_bin_service import (
    get_recycle_bin_items,
    restore_recycle_bin_item,
    permanently_delete_recycle_bin_item
)


recycle_bin_bp = Blueprint("recycle_bin", __name__)


def _success(data=None, message="操作成功"):
    return jsonify({
        "success": True,
        "message": message,
        "data": data
    })


def _error(message, status_code=400):
    return jsonify({
        "success": False,
        "message": message,
        "data": None
    }), status_code


@recycle_bin_bp.route("/recycle-bin")
def recycle_bin():
    """回收站页面。"""

    return render_template("recycle_bin.html")


@recycle_bin_bp.route("/api/recycle-bin", methods=["GET"])
@token_required
def get_recycle_bin():
    """获取当前用户的回收站资源。"""

    # token_required 已经完成身份认证，
    # 当前用户对象保存在 Flask 的 g 请求上下文中。
    user_id = g.current_user.id

    resource_type = request.args.get(
        "resource_type",
        "all"
    )

    try:
        items = get_recycle_bin_items(
            user_id,
            resource_type=resource_type
        )

        return _success(
            data=items,
            message="获取回收站成功"
        )

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("获取回收站失败")
        return _error("获取回收站失败", 500)


@recycle_bin_bp.route(
    "/api/recycle-bin/<int:recycle_bin_id>/restore",
    methods=["POST"]
)
@token_required
def restore_recycle_bin(recycle_bin_id):
    """恢复回收站资源。"""

    user_id = g.current_user.id

    try:
        restore_recycle_bin_item(
            user_id,
            recycle_bin_id
        )

        return _success(message="资源恢复成功")

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("恢复回收站资源失败")
        return _error("恢复资源失败", 500)


@recycle_bin_bp.route(
    "/api/recycle-bin/<int:recycle_bin_id>",
    methods=["DELETE"]
)
@token_required
def permanently_delete_recycle_bin(recycle_bin_id):
    """彻底删除回收站资源。"""

    user_id = g.current_user.id

    try:
        permanently_delete_recycle_bin_item(
            user_id,
            recycle_bin_id
        )

        return _success(message="资源已彻底删除")

    except ValueError as e:
        return _error(str(e))

    except Exception:
        current_app.logger.exception("彻底删除回收站资源失败")
        return _error("彻底删除资源失败", 500)
