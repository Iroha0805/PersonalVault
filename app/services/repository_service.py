
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models.user import User
from app.models.repository import Repository
from app.models.folder import Folder
from app.models.file import File
from app.models.article import Article


# 用于区分没有传入参数和明确传入 None
_UNSET = object()


def _validate_repository_name(name):
    """验证仓库名称"""

    if not isinstance(name, str):
        raise ValueError("仓库名称必须是字符串")

    name = name.strip()

    if not name:
        raise ValueError("仓库名称不能为空")

    if len(name) > 100:
        raise ValueError("仓库名称不能超过 100 个字符")

    return name


def _validate_repository_description(description):
    """验证仓库描述"""

    if description is None:
        return None

    if not isinstance(description, str):
        raise ValueError("仓库描述必须是字符串")

    description = description.strip()

    if len(description) > 500:
        raise ValueError("仓库描述不能超过 500 个字符")

    return description or None


def _is_duplicate_key_error(error):
    """判断是否为 MySQL 重复键错误"""

    error_args = getattr(error.orig, "args", ())

    # MySQL 错误码 1062 表示 Duplicate entry
    return bool(error_args) and error_args[0] == 1062


def _get_owned_repository(user_id, repository_id, lock=False):
    """查询指定用户拥有的仓库"""

    statement = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id
    )

    if lock:
        statement = statement.with_for_update()

    return db.session.scalar(statement)


def create_repository(user_id, name, description=None):
    """为指定用户创建仓库"""

    name = _validate_repository_name(name)
    description = _validate_repository_description(description)

    try:
        # ① 确认用户存在且账户正常
        user = db.session.get(User, user_id)

        if user is None:
            raise ValueError("用户不存在")

        if user.status != 1:
            raise ValueError("当前账户已被禁用，无法创建仓库")

        # ② 只检查当前用户自己的仓库名称
        existing_repository = db.session.scalar(
            select(Repository).where(
                Repository.user_id == user_id,
                Repository.name == name
            )
        )

        if existing_repository is not None:
            raise ValueError("你已经创建过同名仓库")

        # ③ 创建仓库对象
        repository = Repository(
            user_id=user_id,
            name=name,
            description=description
        )

        # ④ 添加并提交事务
        db.session.add(repository)
        db.session.commit()

        return repository

    except ValueError:
        db.session.rollback()
        raise

    except IntegrityError as error:
        db.session.rollback()

        if _is_duplicate_key_error(error):
            raise ValueError("你已经创建过同名仓库") from error

        raise

    except SQLAlchemyError:
        db.session.rollback()
        raise


def get_user_repositories(user_id):
    """获取指定用户的全部仓库"""

    statement = (
        select(Repository)
        .where(Repository.user_id == user_id)
        .order_by(
            Repository.created_at.desc(),
            Repository.id.desc()
        )
    )

    return list(db.session.scalars(statement).all())


def get_repository(user_id, repository_id):
    """获取指定用户拥有的某个仓库"""

    return _get_owned_repository(
        user_id=user_id,
        repository_id=repository_id
    )


def update_repository(
    user_id,
    repository_id,
    name=_UNSET,
    description=_UNSET
):
    """修改仓库名称或描述"""

    # ① 至少需要修改一个字段
    if name is _UNSET and description is _UNSET:
        raise ValueError("没有提供需要修改的仓库信息")

    # ② 验证本次需要修改的字段
    if name is not _UNSET:
        name = _validate_repository_name(name)

    if description is not _UNSET:
        description = _validate_repository_description(description)

    try:
        # ③ 查询并锁定当前用户自己的仓库
        repository = _get_owned_repository(
            user_id=user_id,
            repository_id=repository_id,
            lock=True
        )

        if repository is None:
            db.session.rollback()
            return None

        # ④ 如果修改名称，检查当前用户是否已有同名仓库
        if name is not _UNSET:
            existing_repository = db.session.scalar(
                select(Repository).where(
                    Repository.user_id == user_id,
                    Repository.name == name,
                    Repository.id != repository_id
                )
            )

            if existing_repository is not None:
                raise ValueError("你已经创建过同名仓库")

            repository.name = name

        # ⑤ 修改描述
        if description is not _UNSET:
            repository.description = description

        # ⑥ 提交修改
        db.session.commit()

        return repository

    except ValueError:
        db.session.rollback()
        raise

    except IntegrityError as error:
        db.session.rollback()

        if _is_duplicate_key_error(error):
            raise ValueError("你已经创建过同名仓库") from error

        raise

    except SQLAlchemyError:
        db.session.rollback()
        raise


def delete_repository(user_id, repository_id):
    """删除完全为空的仓库"""

    try:
        # ① 查询并锁定当前用户自己的仓库
        repository = _get_owned_repository(
            user_id=user_id,
            repository_id=repository_id,
            lock=True
        )

        if repository is None:
            db.session.rollback()
            return False

        # ② 检查仓库中是否存在文件夹
        has_folders = db.session.scalar(
            select(Folder.id)
            .where(Folder.repository_id == repository_id)
            .limit(1)
        ) is not None

        # ③ 检查仓库中是否存在文件
        has_files = db.session.scalar(
            select(File.id)
            .where(File.repository_id == repository_id)
            .limit(1)
        ) is not None

        # ④ 检查仓库中是否存在文章
        has_articles = db.session.scalar(
            select(Article.id)
            .where(Article.repository_id == repository_id)
            .limit(1)
        ) is not None

        # ⑤ 只要存在任何资源，就禁止删除
        if has_folders or has_files or has_articles:
            db.session.rollback()
            return False

        # ⑥ 仓库完全为空，允许删除
        db.session.delete(repository)
        db.session.commit()

        return True

    except SQLAlchemyError:
        db.session.rollback()
        raise
