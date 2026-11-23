
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.file import File
from app.models.article import Article



def _validate_folder_name(name):
    """验证并规范化文件夹名称"""

    if not isinstance(name, str):
        raise ValueError("文件夹名称必须是字符串")

    name = name.strip()

    if not name:
        raise ValueError("文件夹名称不能为空")

    if len(name) > 100:
        raise ValueError("文件夹名称不能超过 100 个字符")

    return name


def _get_owned_repository(user_id, repository_id, lock=False):
    """查询当前用户拥有的仓库，可选择加行锁"""

    statement = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id
    )

    if lock:
        statement = statement.with_for_update()

    return db.session.scalar(statement)


def _get_owned_folder_info(user_id, folder_id):
    """查询当前用户拥有的文件夹 ID 和所属仓库 ID"""

    return db.session.execute(
        select(
            Folder.id,
            Folder.repository_id
        )
        .join(
            Repository,
            Folder.repository_id == Repository.id
        )
        .where(
            Folder.id == folder_id,
            Repository.user_id == user_id
        )
    ).first()


def _folder_name_exists(
    repository_id,
    parent_id,
    name,
    exclude_id=None
):
    """使用当前读检查同一父文件夹下是否存在同名文件夹"""

    statement = select(Folder.id).where(
        Folder.repository_id == repository_id,
        Folder.parent_id == parent_id,
        Folder.name == name
    )

    if exclude_id is not None:
        statement = statement.where(
            Folder.id != exclude_id
        )

    # FOR UPDATE 使用当前读，避免读取加锁前建立的旧事务快照
    statement = statement.limit(1).with_for_update()

    return db.session.scalar(statement) is not None


def create_folder(user_id, repository_id, name, parent_id=None):
    """创建文件夹，支持任意层级的子文件夹"""

    name = _validate_folder_name(name)

    try:
        # ① 首先锁定当前用户拥有的仓库
        repository = _get_owned_repository(
            user_id=user_id,
            repository_id=repository_id,
            lock=True
        )

        if repository is None:
            raise ValueError("仓库不存在或无权访问")

        # ② 验证父文件夹属于当前仓库
        if parent_id is not None:
            parent_folder = db.session.scalar(
                select(Folder).where(
                    Folder.id == parent_id,
                    Folder.repository_id == repository_id
                )
            )

            if parent_folder is None:
                raise ValueError("父文件夹不存在或不属于当前仓库")

        # ③ 检查同一父文件夹下是否重名
        if _folder_name_exists(
            repository_id=repository_id,
            parent_id=parent_id,
            name=name
        ):
            raise ValueError("当前目录下已经存在同名文件夹")

        # ④ 创建文件夹
        folder = Folder(
            repository_id=repository_id,
            parent_id=parent_id,
            name=name
        )

        db.session.add(folder)

        # ⑤ 提交事务
        db.session.commit()

        return folder

    except ValueError:
        db.session.rollback()
        raise

    except SQLAlchemyError:
        db.session.rollback()
        raise


def get_folder(user_id, folder_id):
    """查询当前用户拥有的指定文件夹"""

    folder_info = _get_owned_folder_info(
        user_id=user_id,
        folder_id=folder_id
    )

    if folder_info is None:
        return None

    return db.session.scalar(
        select(Folder).where(
            Folder.id == folder_id,
            Folder.repository_id == folder_info.repository_id
        )
    )


def get_folders(user_id, repository_id, parent_id=None):
    """查询仓库根目录或指定父目录下的直接子文件夹"""

    # ① 验证当前用户是否拥有该仓库
    repository = _get_owned_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    if repository is None:
        return None

    # ② 如果指定父文件夹，验证它属于当前仓库
    if parent_id is not None:
        parent_folder = db.session.scalar(
            select(Folder).where(
                Folder.id == parent_id,
                Folder.repository_id == repository_id
            )
        )

        if parent_folder is None:
            return None

    # ③ 只查询直接子文件夹，不递归查询后代
    statement = (
        select(Folder)
        .where(
            Folder.repository_id == repository_id,
            Folder.parent_id == parent_id
        )
        .order_by(
            Folder.created_at.asc(),
            Folder.id.asc()
        )
    )

    return list(db.session.scalars(statement).all())


def update_folder(user_id, folder_id, name):
    """修改文件夹名称"""

    name = _validate_folder_name(name)

    try:
        # ① 查询文件夹归属信息，取得所属仓库 ID
        folder_info = _get_owned_folder_info(
            user_id=user_id,
            folder_id=folder_id
        )

        if folder_info is None:
            db.session.rollback()
            return None

        repository_id = folder_info.repository_id

        # ② 锁定所属仓库，串行化同一仓库的资源变更
        repository = _get_owned_repository(
            user_id=user_id,
            repository_id=repository_id,
            lock=True
        )

        if repository is None:
            db.session.rollback()
            return None

        # ③ 使用当前读重新查询并锁定文件夹
        folder = db.session.scalar(
            select(Folder)
            .where(
                Folder.id == folder_id,
                Folder.repository_id == repository_id
            )
            .with_for_update()
        )

        if folder is None:
            db.session.rollback()
            return None

        # ④ 使用当前读检查同级目录是否重名，排除自身
        if _folder_name_exists(
            repository_id=repository_id,
            parent_id=folder.parent_id,
            name=name,
            exclude_id=folder_id
        ):
            raise ValueError("当前目录下已经存在同名文件夹")

        # ⑤ 修改名称
        folder.name = name

        # ⑥ 提交事务
        db.session.commit()

        return folder

    except ValueError:
        db.session.rollback()
        raise

    except SQLAlchemyError:
        db.session.rollback()
        raise


def delete_folder(user_id, folder_id):
    """只允许删除完全为空的文件夹"""

    try:
        # ① 查询文件夹归属信息，取得所属仓库 ID
        folder_info = _get_owned_folder_info(
            user_id=user_id,
            folder_id=folder_id
        )

        if folder_info is None:
            db.session.rollback()
            return False

        repository_id = folder_info.repository_id

        # ② 锁定所属仓库
        repository = _get_owned_repository(
            user_id=user_id,
            repository_id=repository_id,
            lock=True
        )

        if repository is None:
            db.session.rollback()
            return False

        # ③ 使用当前读重新查询并锁定文件夹
        folder = db.session.scalar(
            select(Folder)
            .where(
                Folder.id == folder_id,
                Folder.repository_id == repository_id
            )
            .with_for_update()
        )

        if folder is None:
            db.session.rollback()
            return False

        # ④ 使用当前读检查是否存在子文件夹
        has_children = db.session.scalar(
            select(Folder.id)
            .where(
                Folder.parent_id == folder_id
            )
            .limit(1)
            .with_for_update()
        ) is not None

        # ⑤ 使用当前读检查是否存在文件
        has_files = db.session.scalar(
            select(File.id)
            .where(
                File.folder_id == folder_id
            )
            .limit(1)
            .with_for_update()
        ) is not None

        # ⑥ 使用当前读检查是否存在文章
        has_articles = db.session.scalar(
            select(Article.id)
            .where(
                Article.folder_id == folder_id
            )
            .limit(1)
            .with_for_update()
        ) is not None

        # ⑦ 只要存在任何资源，就禁止删除
        if has_children or has_files or has_articles:
            db.session.rollback()
            return False

        # ⑧ 文件夹完全为空，允许删除
        db.session.delete(folder)

        db.session.commit()

        return True

    except SQLAlchemyError:
        db.session.rollback()
        raise



def get_folder_breadcrumb(user_id, repository_id, folder_id):
    """获取当前文件夹从根目录到自身的完整路径"""

    # ① 验证仓库归属
    repository = _get_owned_repository(
        user_id=user_id,
        repository_id=repository_id
    )

    if repository is None:
        return None

    # ② 从当前文件夹开始，逐级向上查找父文件夹
    breadcrumb = []
    current_folder_id = folder_id

    while current_folder_id is not None:

        folder = db.session.scalar(
            select(Folder).where(
                Folder.id == current_folder_id,
                Folder.repository_id == repository_id
            )
        )

        # ③ 当前文件夹不存在，或者不属于该仓库
        if folder is None:
            return None

        # ④ 将当前文件夹加入路径
        breadcrumb.append({
            "id": folder.id,
            "name": folder.name
        })

        # ⑤ 继续查找父文件夹
        current_folder_id = folder.parent_id

    # ⑥ 查询结果是从子级到父级，需要反转
    breadcrumb.reverse()

    return breadcrumb
