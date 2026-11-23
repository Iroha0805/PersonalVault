
import mimetypes

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    g,
    send_file,
    current_app
)

from sqlalchemy.exc import SQLAlchemyError

from app.utils.auth import token_required
from app.services.avatar_service import (
    upload_avatar,
    get_avatar_path
)


settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/settings")
def settings():
    """显示个人设置页面"""

    return render_template("settings.html")


@settings_bp.route("/api/settings/avatar", methods=["POST"])
@token_required
def upload_avatar_api():
    """上传或更新当前用户的头像"""

    # 1. 从 multipart/form-data 中获取头像文件
    file_storage = request.files.get("avatar")

    try:
        # 2. 调用头像业务服务
        success, message = upload_avatar(
            user=g.current_user,
            file_storage=file_storage
        )

    except SQLAlchemyError:
        # 3. 处理数据库异常
        current_app.logger.exception(
            "API 上传用户头像时发生数据库错误"
        )

        return jsonify({
            "code": 500,
            "message": "头像更新失败，请稍后重试",
            "data": None
        }), 500

    # 4. 处理业务校验失败
    if not success:
        return jsonify({
            "code": 400,
            "message": message,
            "data": None
        }), 400

    # 5. 返回上传结果
    return jsonify({
        "code": 200,
        "message": message,
        "data": None
    }), 200


@settings_bp.route("/settings/avatar", methods=["GET"])
def get_current_user_avatar():
    """读取当前网页登录用户的头像"""

    # 1. 获取当前用户的头像路径
    try:
        avatar_path = get_avatar_path(g.current_user)

    except SQLAlchemyError:
        current_app.logger.exception(
            "读取用户头像时发生数据库错误"
        )

        return jsonify({
            "code": 500,
            "message": "读取头像失败，请稍后重试",
            "data": None
        }), 500

    # 2. 用户尚未上传头像
    if avatar_path is None:
        return "", 404

    # 3. 根据图片扩展名确定响应 MIME 类型
    mimetype = (
        mimetypes.guess_type(avatar_path.name)[0]
        or "application/octet-stream"
    )

    # 4. 返回图片文件
    return send_file(
        avatar_path,
        mimetype=mimetype,
        conditional=True,
        max_age=3600
    )
