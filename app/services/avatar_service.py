import os
import re
import tempfile
import uuid
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from flask import current_app

from app.extensions import db
from app.models.user_profile import UserProfile


AVATAR_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp"
}

AVATAR_KEY_PATTERN = re.compile(
    r"^[0-9a-f]{32}\.(jpg|png|webp)$"
)


def _get_avatar_path(storage_key):
    """根据头像存储标识安全地获取头像路径"""

    if not isinstance(storage_key, str):
        return None

    if not AVATAR_KEY_PATTERN.fullmatch(storage_key):
        return None

    root = Path(
        current_app.config["AVATAR_STORAGE_ROOT"]
    ).resolve()

    avatar_path = (
        root / storage_key[:2] / storage_key
    ).resolve()

    if not avatar_path.is_relative_to(root):
        return None

    if not avatar_path.is_file():
        return None

    return avatar_path


def get_avatar_path(user):
    """获取用户当前头像的实际文件路径"""

    statement = select(UserProfile).where(
        UserProfile.user_id == user.id
    )

    profile = db.session.scalar(statement)

    if profile is None or not profile.avatar_storage_key:
        return None

    return _get_avatar_path(profile.avatar_storage_key)


def _delete_avatar(storage_key):
    """删除旧头像文件"""

    avatar_path = _get_avatar_path(storage_key)

    if avatar_path is None:
        return

    try:
        avatar_path.unlink(missing_ok=True)

    except OSError:
        current_app.logger.exception(
            "删除旧头像文件失败：%s",
            storage_key
        )


def upload_avatar(user, file_storage):
    """上传并更新用户头像"""

    temp_path = None
    final_path = None
    committed = False

    try:
        # 1. 检查是否选择了文件
        if file_storage is None or not file_storage.filename:
            return False, "请选择头像图片"

        # 2. 获取头像存储目录和允许的图片格式
        allowed_formats = current_app.config[
            "ALLOWED_AVATAR_FORMATS"
        ]

        root = Path(
            current_app.config["AVATAR_STORAGE_ROOT"]
        ).resolve()

        root.mkdir(parents=True, exist_ok=True)

        # 3. 将上传内容写入临时文件
        # 不再检查 5 MB 文件大小
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=root,
            suffix=".tmp",
            delete=False
        ) as temp_file:

            temp_path = Path(temp_file.name)

            while True:
                chunk = file_storage.stream.read(64 * 1024)

                if not chunk:
                    break

                temp_file.write(chunk)

        # 4. 检查文件是否为空
        if temp_path.stat().st_size == 0:
            return False, "上传的图片不能为空"

        # 5. 验证图片格式和完整性
        with warnings.catch_warnings():
            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning
            )

            with Image.open(temp_path) as image:
                image_format = image.format
                image.verify()

            # 再次打开图片，确保图片能够正常解码
            with Image.open(temp_path) as image:
                image.load()

        if image_format not in allowed_formats:
            return False, "仅支持 JPEG、PNG 和 WEBP 格式"

        # 6. 根据真实图片格式确定扩展名
        extension = AVATAR_FORMATS.get(image_format)

        if extension is None:
            return False, "不支持的图片格式"

        # 7. 生成随机存储名称
        storage_key = f"{uuid.uuid4().hex}{extension}"

        # 8. 将临时文件移动到正式头像目录
        final_path = (
            root / storage_key[:2] / storage_key
        )

        final_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        os.replace(temp_path, final_path)
        temp_path = None

        # 9. 查询并锁定用户资料
        statement = (
            select(UserProfile)
            .where(UserProfile.user_id == user.id)
            .with_for_update()
        )

        profile = db.session.scalar(statement)

        # 10. 如果用户资料不存在，则创建资料
        if profile is None:
            profile = UserProfile(
                user_id=user.id,
                nickname=user.username
            )

            db.session.add(profile)
            db.session.flush()

        # 11. 保存旧头像标识，并更新为新头像
        old_storage_key = profile.avatar_storage_key

        profile.avatar_storage_key = storage_key

        # 12. 提交数据库事务
        db.session.commit()
        committed = True

        # 13. 数据库更新成功后，再删除旧头像
        if old_storage_key:
            _delete_avatar(old_storage_key)

        return True, "头像更新成功"

    except SQLAlchemyError:
        db.session.rollback()
        raise

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError
    ):
        db.session.rollback()

        current_app.logger.warning(
            "头像上传失败，图片无效或已损坏",
            exc_info=True
        )

        return False, "图片无效或已损坏，请选择其他图片"

    finally:
        # 14. 清理临时文件
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                current_app.logger.exception(
                    "清理头像临时文件失败"
                )

        # 15. 如果数据库没有提交成功，清理新头像文件
        if final_path is not None and not committed:
            try:
                final_path.unlink(missing_ok=True)
            except OSError:
                current_app.logger.exception(
                    "清理未提交的头像文件失败"
                )