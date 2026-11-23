
from flask import (
    Blueprint,
    request,
    jsonify,
    g,
    send_file,
    current_app
)
from sqlalchemy.exc import SQLAlchemyError

from app.utils.auth import token_required

from app.services.file_service import (
    upload_file,
    get_owned_file_for_download
)

from app.services.recycle_bin_service import (
    move_file_to_recycle_bin
)


file_bp = Blueprint("file", __name__)


def _success(data=None, message="操作成功", status=200):
    """统一成功响应"""

    return jsonify({
        "code": status,
        "message": message,
        "data": data
    }), status


def _error(message, status=400):
    """统一错误响应"""

    return jsonify({
        "code": status,
        "message": message,
        "data": None
    }), status


def _validate_positive_integer(value, field_name):
    """验证正整数参数"""

    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name}必须是正整数")

    if value <= 0:
        raise ValueError(f"{field_name}必须是正整数")

    return value


def _serialize_file(file):
    """将 File 模型转换为 JSON 可序列化的数据"""

    return {
        "id": file.id,
        "repository_id": file.repository_id,
        "folder_id": file.folder_id,
        "original_name": file.original_name,
        "mime_type": file.mime_type,
        "file_size": file.file_size,
        "status": file.status,
        "created_at": file.created_at.isoformat() if file.created_at else None,
        "updated_at": file.updated_at.isoformat() if file.updated_at else None
    }


# =========================
# 上传文件
# POST /api/repositories/<repository_id>/files
# =========================

@file_bp.route(
    "/api/repositories/<int:repository_id>/files",
    methods=["POST"]
)
@token_required
def upload_repository_file(repository_id):
    """上传文件到指定仓库或文件夹"""

    file_storage = request.files.get("file")

    if file_storage is None:
        return _error("请选择要上传的文件")

    folder_id = request.form.get("folder_id")

    if folder_id is not None and folder_id.strip():
        try:
            folder_id = _validate_positive_integer(
                folder_id,
                "文件夹 ID"
            )
        except ValueError as e:
            return _error(str(e))
    else:
        folder_id = None

    try:
        file = upload_file(
            user_id=g.current_user.id,
            repository_id=repository_id,
            file_storage=file_storage,
            folder_id=folder_id
        )

        if file is None:
            return _error("仓库或目标文件夹不存在", 404)

        return _success(
            data=_serialize_file(file),
            message="文件上传成功",
            status=201
        )

    except ValueError as e:
        return _error(str(e))

    except SQLAlchemyError:
        return _error("文件信息保存失败", 500)

    except OSError:
        return _error("文件存储失败", 500)


# =========================
# 下载文件
# GET /api/files/<file_id>/download
# =========================

@file_bp.route(
    "/api/files/<int:file_id>/download",
    methods=["GET"]
)
@token_required
def download_file(file_id):
    """下载当前用户有权访问的文件"""

    try:
        result = get_owned_file_for_download(
            user_id=g.current_user.id,
            file_id=file_id
        )

        if result is None:
            return _error("文件不存在或无权访问", 404)

        file, file_path = result

        return send_file(
            file_path,
            mimetype=file.mime_type or "application/octet-stream",
            as_attachment=True,
            download_name=file.original_name,
            conditional=True
        )

    except FileNotFoundError:
        return _error("服务器上的文件不存在", 404)

    except OSError:
        return _error("文件读取失败", 500)

    except SQLAlchemyError:
        return _error("文件信息查询失败", 500)


# =========================
# 预览文件
# GET /api/files/<file_id>/preview
# =========================

@file_bp.route(
    "/api/files/<int:file_id>/preview",
    methods=["GET"]
)
@token_required
def preview_file(file_id):
    """预览当前用户有权访问的图片、视频、PDF 和 DOCX"""

    try:
        # ① 查询文件，同时验证当前用户是否拥有访问权限
        result = get_owned_file_for_download(
            user_id=g.current_user.id,
            file_id=file_id
        )

        if result is None:
            return _error("文件不存在或无权访问", 404)

        file, file_path = result

        # ② 允许预览的 MIME 类型
        allowed_mime_types = {
            "image/jpeg",
            "image/png",
            "image/gif",
            "image/webp",
            "image/avif",
            "image/bmp",
            "video/mp4",
            "video/webm",
            "video/ogg",
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        }

        mime_type = (
            file.mime_type or "application/octet-stream"
        ).lower()

        if mime_type not in allowed_mime_types:
            return _error("该文件类型暂不支持预览", 415)

        # ③ 以内联方式返回文件，而不是强制浏览器下载
        # conditional=True 支持 HTTP Range 请求
        response = send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=False,
            conditional=True
        )

        # ④ 设置安全响应头
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Content-Disposition"] = "inline"

        return response

    except FileNotFoundError:
        return _error("服务器上的文件不存在", 404)

    except OSError:
        return _error("文件读取失败", 500)

    except SQLAlchemyError:
        return _error("文件信息查询失败", 500)


# =========================
# 将文件移入回收站
# DELETE /api/files/<file_id>
# =========================

@file_bp.route(
    "/api/files/<int:file_id>",
    methods=["DELETE"]
)
@token_required
def delete_file(file_id):
    """将文件移入当前用户的回收站"""

    try:
        # ① 根据当前登录用户和文件 ID 执行软删除
        recycle_bin_item = move_file_to_recycle_bin(
            user_id=g.current_user.id,
            file_id=file_id
        )

        # ② 文件不存在、无权操作或不符合移入条件
        if recycle_bin_item is None:
            return _error("文件不存在或无权操作", 404)

        # ③ 返回成功响应
        return _success(
            message="文件已移入回收站"
        )

    except ValueError as e:
        return _error(str(e))

    except SQLAlchemyError:
        current_app.logger.exception("文件移入回收站失败")
        return _error("文件移入回收站失败", 500)
