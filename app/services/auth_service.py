
from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.user import User
from app.utils.validators import (
    validate_username,
    validate_email,
    validate_password,
    validate_password_confirmation,
    normalize_email
)

from werkzeug.security import check_password_hash

from sqlalchemy.exc import SQLAlchemyError

from app.models.refresh_token import RefreshToken

from app.utils.tokens import (
    generate_access_token,
    generate_refresh_token,
    hash_refresh_token,
    get_refresh_token_expiration
)

from app.models.login_log import LoginLog

from datetime import datetime, timezone


def register_user(username, email, password, confirmation):
    """处理用户注册业务"""

    # 1. 校验用户名
    is_valid, message = validate_username(username)

    if not is_valid:
        return False, message, None

    # 2. 统一邮箱格式
    email = normalize_email(email)

    # 3. 校验邮箱
    is_valid, message = validate_email(email)

    if not is_valid:
        return False, message, None

    # 4. 校验密码
    is_valid, message = validate_password(password)

    if not is_valid:
        return False, message, None

    # 5. 校验确认密码
    is_valid, message = validate_password_confirmation(
        password,
        confirmation
    )

    if not is_valid:
        return False, message, None

    # 6. 检查用户名是否已经存在，只查询用户 ID
    existing_username = db.session.scalar(
        select(User.id).where(User.username == username)
    )

    if existing_username is not None:
        return False, "用户名已经被注册", None

    # 7. 检查邮箱是否已经存在，只查询用户 ID
    existing_email = db.session.scalar(
        select(User.id).where(User.email == email)
    )

    if existing_email is not None:
        return False, "邮箱已经被注册", None

    # 8. 对密码进行哈希处理
    password_hash = generate_password_hash(password)

    # 9. 创建用户对象
    user = User(
        username=username,
        email=email,
        password_hash=password_hash
    )

    # 10. 保存用户
    try:
        db.session.add(user)
        db.session.commit()

    except IntegrityError:
        # 唯一约束冲突时回滚，防止重复数据写入
        db.session.rollback()

        # 回滚后重新检查，确定具体是哪项数据重复
        existing_username = db.session.scalar(
            select(User.id).where(User.username == username)
        )

        existing_email = db.session.scalar(
            select(User.id).where(User.email == email)
        )

        if existing_username is not None:
            return False, "用户名已经被注册", None

        if existing_email is not None:
            return False, "邮箱已经被注册", None

        # 如果不是用户名或邮箱重复，则属于其他完整性约束错误
        current_app.logger.exception("注册时发生数据库完整性约束错误")
        return False, "注册信息不符合数据库要求，请检查后重试", None

    except SQLAlchemyError:
        # 其他数据库异常也必须回滚
        db.session.rollback()

        # 记录真实异常，不能把数据库内部错误直接暴露给用户
        current_app.logger.exception("注册时发生数据库错误")
        return False, "注册暂时失败，请稍后重试", None

    return True, "注册成功", user



def authenticate_user(
    login_identifier,
    password,
    ip_address=None,
    user_agent=None
):
    """验证用户登录凭证并记录登录结果"""

    # 统一处理登录标识，避免前后空格影响查询
    if isinstance(login_identifier, str):
        login_identifier = login_identifier.strip()

    # 检查必要参数
    if (
        not isinstance(login_identifier, str)
        or not login_identifier
        or not isinstance(password, str)
        or not password
    ):
        record_login_log(
            user_id=None,
            login_identifier=login_identifier,
            ip_address=ip_address,
            user_agent=user_agent,
            login_status=2,
            failure_reason="invalid_request"
        )
        return False, "请输入用户名或邮箱以及密码", None

    # 根据用户名或邮箱查询用户
    user = db.session.scalar(
        select(User).where(
            (User.username == login_identifier)
            | (User.email == login_identifier.lower())
        )
    )

    # 用户不存在
    if user is None:
        record_login_log(
            user_id=None,
            login_identifier=login_identifier,
            ip_address=ip_address,
            user_agent=user_agent,
            login_status=2,
            failure_reason="invalid_credentials"
        )
        return False, "用户名或密码错误", None

    # 验证密码
    if not check_password_hash(user.password_hash, password):
        record_login_log(
            user_id=user.id,
            login_identifier=login_identifier,
            ip_address=ip_address,
            user_agent=user_agent,
            login_status=2,
            failure_reason="invalid_credentials"
        )
        return False, "用户名或密码错误", None

    # 检查账户状态
    if user.status != 1:
        record_login_log(
            user_id=user.id,
            login_identifier=login_identifier,
            ip_address=ip_address,
            user_agent=user_agent,
            login_status=2,
            failure_reason="account_disabled"
        )
        return False, "当前账户已被禁用，无法登录", None

    # 登录成功，记录成功日志
    record_login_log(
        user_id=user.id,
        login_identifier=login_identifier,
        ip_address=ip_address,
        user_agent=user_agent,
        login_status=1
    )

    return True, "登录验证成功", user

def _add_refresh_token(user_id):
    """生成刷新令牌并添加到当前数据库事务"""

    # 1. 生成原始刷新令牌
    raw_token = generate_refresh_token()

    # 2. 计算令牌摘要
    token_hash = hash_refresh_token(raw_token)

    # 3. 计算过期时间
    expires_at = get_refresh_token_expiration()

    # 4. 创建数据库记录
    refresh_token = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at
    )

    # 5. 添加到当前数据库会话，但不提交
    db.session.add(refresh_token)

    return raw_token



def create_refresh_token(user_id):
    """生成并保存刷新令牌"""

    try:
        raw_token = _add_refresh_token(user_id)

        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()
        raise

    return raw_token


def issue_tokens(user):
    """为已通过身份验证的用户签发认证令牌"""

    # 1. 生成短期访问令牌
    access_token = generate_access_token(user.id)

    # 2. 生成并保存长期刷新令牌
    # create_refresh_token 内部会将令牌摘要保存到数据库
    refresh_token = create_refresh_token(user.id)

    # 3. 将两种令牌交给调用方
    return {
        "access_token": access_token,
        "refresh_token": refresh_token
    }

def refresh_auth_tokens(raw_token):
    """验证旧刷新令牌，并轮换签发新令牌"""

    # 1. 检查请求参数
    if not isinstance(raw_token, str) or not raw_token:
        return False, "刷新令牌格式错误", None

    # 2. 计算原始令牌的 SHA-256 摘要
    token_hash = hash_refresh_token(raw_token)

    # 3. 获取当前 UTC 时间
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        # 4. 查询令牌记录，并对记录加行锁
        refresh_token = db.session.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        # 5. 检查令牌是否存在
        if refresh_token is None:
            db.session.rollback()
            return False, "刷新令牌无效", None

        # 6. 检查令牌是否已经撤销
        if refresh_token.revoked_at is not None:
            db.session.rollback()
            return False, "刷新令牌已经失效", None

        # 7. 检查令牌是否过期
        if refresh_token.expires_at <= now:
            db.session.rollback()
            return False, "刷新令牌已经过期", None

        # 8. 获取令牌所属用户
        user = refresh_token.user

        # 9. 检查用户账户状态
        if user.status != 1:
            db.session.rollback()
            return False, "当前账户已被禁用", None

        # 10. 撤销旧 Refresh Token
        refresh_token.revoked_at = now

        # 11. 生成新的 Access Token
        access_token = generate_access_token(user.id)

        # 12. 创建新的 Refresh Token
        new_refresh_token = _add_refresh_token(user.id)

        # 13. 统一提交事务
        db.session.commit()

        # 14. 返回新令牌
        return True, "令牌刷新成功", {
            "access_token": access_token,
            "refresh_token": new_refresh_token
        }

    except SQLAlchemyError:
        # 数据库操作失败，撤销整个事务
        db.session.rollback()

        current_app.logger.exception("刷新令牌时发生数据库错误")
        raise


def record_login_log(
    user_id,
    login_identifier,
    ip_address,
    user_agent,
    login_status,
    failure_reason=None
):
    """记录用户登录日志"""

    # 创建登录日志记录
    login_log = LoginLog(
        user_id=user_id,
        login_identifier=login_identifier[:255] if login_identifier else None,
        ip_address=ip_address[:45] if ip_address else None,
        user_agent=user_agent[:500] if user_agent else None,
        login_status=login_status,
        failure_reason=failure_reason
    )

    try:
        # 将日志对象加入当前数据库会话
        db.session.add(login_log)

        # 提交事务，真正写入数据库
        db.session.commit()

        return True

    except SQLAlchemyError:
        # 数据库操作失败，回滚未完成的事务
        db.session.rollback()

        # 记录异常，方便后续排查
        current_app.logger.exception("写入登录日志失败")

        return False

def revoke_refresh_token(raw_token):
    """撤销指定的 Refresh Token"""

    # ① 检查令牌格式
    if not isinstance(raw_token, str) or not raw_token:
        return False, "刷新令牌格式错误"

    # ② 将原始令牌计算为 SHA-256 摘要
    token_hash = hash_refresh_token(raw_token)

    # ③ 获取当前 UTC 时间，并去除时区信息
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        # ④ 根据摘要查询令牌记录，并锁定该记录
        refresh_token = db.session.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        # ⑤ 判断令牌是否存在
        if refresh_token is None:
            db.session.rollback()
            return False, "刷新令牌无效"

        # ⑥ 判断令牌是否已经撤销
        if refresh_token.revoked_at is not None:
            db.session.rollback()
            return False, "刷新令牌已经失效"

        # ⑦ 判断令牌是否已经过期
        if refresh_token.expires_at <= now:
            db.session.rollback()
            return False, "刷新令牌已经过期"

        # ⑧ 标记令牌为已撤销
        refresh_token.revoked_at = now

        # ⑨ 提交数据库事务
        db.session.commit()

        return True, "退出登录成功"

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("撤销刷新令牌时发生数据库错误")
        raise    




