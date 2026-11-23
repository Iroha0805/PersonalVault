
import mimetypes
import os
import re
import tempfile
import uuid

from pathlib import Path

from flask import current_app
from sqlalchemy import select

from app.extensions import db
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.file import File


def _validate_original_name(filename):
    """验证并规范化用户上传时的原始文件名"""

    if not isinstance(filename, str):
        raise ValueError("文件名无效")

    filename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()

    if not filename:
        raise ValueError("文件名不能为空")

    if "\x00" in filename:
        raise ValueError("文件名包含非法字符")

    if len(filename) > 255:
        raise ValueError("文件名不能超过 255 个字符")

    return filename


def _get_storage_path(storage_root, storage_key):
    """根据存储根目录和存储标识生成文件路径"""

    return storage_root / storage_key[:2] / storage_key


def upload_file(user_id, repository_id, file_storage, folder_id=None):
    """上传文件并保存文件记录"""

    # ① 校验用户上传的原始文件名
    original_name = _validate_original_name(file_storage.filename)

    # ② 获取文件存储根目录和大小限制
    storage_root = Path(
        current_app.config["FILE_STORAGE_ROOT"]
    ).expanduser()

    max_file_size = current_app.config["MAX_FILE_SIZE_BYTES"]

    # 根据文件扩展名推测 MIME 类型
    mime_type = mimetypes.guess_type(original_name)[0]

    # ③ 创建临时文件目录
    temp_dir = storage_root / ".tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    temp_path = None
    final_path = None

    try:
        # ④ 创建临时文件，避免直接写入最终存储位置
        fd, temp_name = tempfile.mkstemp(
            prefix="upload-",
            suffix=".tmp",
            dir=temp_dir
        )

        temp_path = Path(temp_name)

        # ⑤ 分块读取上传内容，同时统计文件大小
        file_size = 0

        with os.fdopen(fd, "wb") as temp_file:
            while True:
                chunk = file_storage.stream.read(1024 * 1024)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > max_file_size:
                    raise ValueError("文件大小不能超过 50 MB")

                temp_file.write(chunk)

        # ⑥ 生成随机存储标识
        storage_key = uuid.uuid4().hex

        # ⑦ 锁定所属仓库，防止与同仓库的文件夹删除等操作发生并发冲突
        repository = db.session.scalar(
            select(Repository)
            .where(
                Repository.id == repository_id,
                Repository.user_id == user_id
            )
            .with_for_update()
        )

        if repository is None:
            db.session.rollback()
            return None

        # ⑧ 如果指定了文件夹，验证它属于当前仓库
        if folder_id is not None:
            folder = db.session.scalar(
                select(Folder.id)
                .where(
                    Folder.id == folder_id,
                    Folder.repository_id == repository_id
                )
                .with_for_update()
            )

            if folder is None:
                db.session.rollback()
                return None

        # ⑨ 根据存储标识确定最终文件路径
        final_path = _get_storage_path(
            storage_root,
            storage_key
        )

        final_path.parent.mkdir(parents=True, exist_ok=True)

        # ⑩ 将临时文件原子移动到最终存储位置
        os.replace(temp_path, final_path)
        temp_path = None

        # ⑪ 创建文件数据库记录
        file = File(
            repository_id=repository_id,
            folder_id=folder_id,
            original_name=original_name,
            storage_key=storage_key,
            mime_type=mime_type,
            file_size=file_size,
            checksum=None
        )

        db.session.add(file)

        # ⑫ 提交数据库事务
        db.session.commit()

        return file

    except Exception:
        # 发生异常时回滚数据库事务
        db.session.rollback()

        # 如果文件已经移动到最终位置，则删除文件实体
        if final_path is not None:
            final_path.unlink(missing_ok=True)

        raise

    finally:
        # 无论成功还是失败，都清理尚未移动的临时文件
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def get_owned_file_for_download(user_id, file_id):
    """查询当前用户拥有的正常文件，并返回文件实体路径"""

    # ① 联查 File 和 Repository，验证文件归属及正常状态
    file = db.session.scalar(
        select(File)
        .join(
            Repository,
            File.repository_id == Repository.id
        )
        .where(
            File.id == file_id,
            Repository.user_id == user_id,

            # 只允许访问正常文件，回收站文件无法下载或预览
            File.status == 1
        )
    )

    if file is None:
        return None

    # ② 验证存储标识格式，防止非法路径输入
    if not re.fullmatch(r"[0-9a-f]{32}", file.storage_key):
        raise OSError("文件存储标识无效")

    # ③ 获取规范化后的存储根目录
    storage_root = Path(
        current_app.config["FILE_STORAGE_ROOT"]
    ).expanduser().resolve()

    # ④ 根据存储标识生成并规范化文件路径
    file_path = _get_storage_path(
        storage_root,
        file.storage_key
    ).resolve()

    # ⑤ 确保最终路径仍然位于存储根目录内部
    if storage_root not in file_path.parents:
        raise OSError("文件存储路径无效")

    # ⑥ 检查磁盘上的文件实体是否存在
    if not file_path.is_file():
        raise FileNotFoundError("文件实体不存在")

    return file, file_path
