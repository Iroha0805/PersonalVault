from datetime import datetime, timezone

import jwt

from flask import current_app
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db
from app.models.user import User
from app.models.user_session import UserSession
from app.models.refresh_token import RefreshToken
from app.models.login_log import LoginLog

from app.utils.validators import (
    validate_username,
    validate_email,
    validate_password,
    validate_password_confirmation,
    normalize_email
)

from app.utils.tokens import (
    generate_access_token,
    generate_refresh_token,
    hash_refresh_token,
    get_refresh_token_expiration
)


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

    # 6. 检查用户名是否已经存在
    existing_username = db.session.scalar(
        select(User.id).where(User.username == username)
    )

    if existing_username is not None:
        return False, "用户名已经被注册", None

    # 7. 检查邮箱是否已经存在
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
        db.session.rollback()

        # 重新检查具体是哪项数据重复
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

        current_app.logger.exception(
            "注册时发生数据库完整性约束错误"
        )

        return False, "注册信息不符合数据库要求，请检查后重试", None

    except SQLAlchemyError:
        db.session.rollback()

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

    # 1. 统一处理登录标识
    if isinstance(login_identifier, str):
        login_identifier = login_identifier.strip()

    # 2. 检查必要参数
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

    # 3. 根据用户名或邮箱查询用户
    user = db.session.scalar(
        select(User).where(
            (User.username == login_identifier)
            | (User.email == login_identifier.lower())
        )
    )

    # 4. 用户不存在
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

    # 5. 验证密码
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

    # 6. 检查账户状态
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

    # 7. 登录成功，记录登录日志
    record_login_log(
        user_id=user.id,
        login_identifier=login_identifier,
        ip_address=ip_address,
        user_agent=user_agent,
        login_status=1
    )

    return True, "登录验证成功", user


def _add_refresh_token(user_session):
    """生成刷新令牌并添加到当前数据库事务"""

    # 1. 生成原始 Refresh Token
    raw_token = generate_refresh_token()

    # 2. 计算令牌摘要
    token_hash = hash_refresh_token(raw_token)

    # 3. 计算过期时间
    expires_at = get_refresh_token_expiration()

    # 4. 创建数据库记录
    # user_id 直接从 Session 获取，避免传入不一致的用户 ID
    refresh_token = RefreshToken(
        user_id=user_session.user_id,
        session_id=user_session.id,
        token_hash=token_hash,
        expires_at=expires_at
    )

    # 5. 添加到当前数据库事务，不提交
    db.session.add(refresh_token)

    return raw_token


def issue_tokens(user, user_session):
    """为用户的指定 Session 签发认证令牌"""

    # 1. 确认 Session 属于当前用户
    if user_session.user_id != user.id:
        raise ValueError("用户与登录会话不匹配")

    # 2. 生成绑定 Session ID 的 Access Token
    access_token = generate_access_token(
        user.id,
        user_session.id
    )

    # 3. 生成绑定当前 Session 的 Refresh Token
    refresh_token = _add_refresh_token(user_session)

    # 4. 返回令牌
    # 注意：这里不 commit，由调用方统一控制事务
    return {
        "access_token": access_token,
        "refresh_token": refresh_token
    }


def refresh_auth_tokens(raw_token):
    """验证旧 Refresh Token，并在原 Session 下轮换令牌"""

    # 1. 检查请求参数
    if not isinstance(raw_token, str) or not raw_token:
        return False, "刷新令牌格式错误", None

    # 2. 计算原始令牌摘要
    token_hash = hash_refresh_token(raw_token)

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        # 3. 先查询令牌对应的用户和 Session ID
        # 此处暂时不加锁，只用于确定后续加锁对象
        token_info = db.session.execute(
            select(
                RefreshToken.user_id,
                RefreshToken.session_id
            ).where(
                RefreshToken.token_hash == token_hash
            )
        ).first()

        if token_info is None:
            db.session.rollback()
            return False, "刷新令牌无效", None

        user_id, session_id = token_info

        # 4. 按照 User → UserSession → RefreshToken 的顺序加锁

        # 先锁定用户
        user = db.session.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
        )

        if user is None:
            db.session.rollback()
            return False, "用户不存在", None

        # 再锁定 Session，并确认属于当前用户
        user_session = db.session.scalar(
            select(UserSession)
            .where(
                UserSession.id == session_id,
                UserSession.user_id == user_id
            )
            .with_for_update()
        )

        if user_session is None:
            db.session.rollback()
            return False, "登录会话不存在", None

        # 最后锁定 Refresh Token
        refresh_token = db.session.scalar(
            select(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.user_id == user_id,
                RefreshToken.session_id == session_id
            )
            .with_for_update()
        )

        if refresh_token is None:
            db.session.rollback()
            return False, "刷新令牌无效", None

        # 5. 检查 Refresh Token 是否已经撤销
        if refresh_token.revoked_at is not None:
            db.session.rollback()
            return False, "刷新令牌已经失效", None

        # 6. 检查 Refresh Token 是否过期
        if refresh_token.expires_at <= now:
            db.session.rollback()
            return False, "刷新令牌已经过期", None

        # 7. 检查 Session 是否已经撤销
        if user_session.revoked_at is not None:
            db.session.rollback()
            return False, "登录会话已经失效", None

        # 8. 检查 Session 是否过期
        if user_session.expires_at <= now:
            db.session.rollback()
            return False, "登录会话已经过期", None

        # 9. 检查用户账户状态
        if user.status != 1:
            db.session.rollback()
            return False, "当前账户已被禁用", None

        # 10. 撤销旧 Refresh Token
        refresh_token.revoked_at = now

        # 11. 在同一个 Session 下生成新的 Access Token
        access_token = generate_access_token(
            user.id,
            user_session.id
        )

        # 12. 在同一个 Session 下生成新的 Refresh Token
        new_refresh_token = _add_refresh_token(user_session)

        # 13. 统一提交事务
        db.session.commit()

        # 14. 返回新令牌
        return True, "令牌刷新成功", {
            "access_token": access_token,
            "refresh_token": new_refresh_token
        }

    except SQLAlchemyError:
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

    # 1. 创建登录日志记录
    login_log = LoginLog(
        user_id=user_id,
        login_identifier=(
            login_identifier[:255] if login_identifier else None
        ),
        ip_address=ip_address[:45] if ip_address else None,
        user_agent=user_agent[:500] if user_agent else None,
        login_status=login_status,
        failure_reason=failure_reason
    )

    try:
        # 2. 添加日志
        db.session.add(login_log)

        # 3. 提交日志事务
        db.session.commit()

        return True

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("写入登录日志失败")

        return False


def revoke_refresh_token(raw_token):
    """通过 Refresh Token 撤销其所属的整个 Session"""

    # 1. 检查令牌格式
    if not isinstance(raw_token, str) or not raw_token:
        return False, "刷新令牌格式错误"

    # 2. 计算原始令牌摘要
    token_hash = hash_refresh_token(raw_token)

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    try:
        # 3. 先查询令牌对应的用户和 Session ID
        token_info = db.session.execute(
            select(
                RefreshToken.user_id,
                RefreshToken.session_id
            ).where(
                RefreshToken.token_hash == token_hash
            )
        ).first()

        if token_info is None:
            db.session.rollback()
            return False, "刷新令牌无效"

        user_id, session_id = token_info

        # 4. 按照 User → UserSession → RefreshToken 的顺序加锁

        user = db.session.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
        )

        if user is None:
            db.session.rollback()
            return False, "用户不存在"

        user_session = db.session.scalar(
            select(UserSession)
            .where(
                UserSession.id == session_id,
                UserSession.user_id == user_id
            )
            .with_for_update()
        )

        if user_session is None:
            db.session.rollback()
            return False, "登录会话不存在"

        refresh_token = db.session.scalar(
            select(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.user_id == user_id,
                RefreshToken.session_id == session_id
            )
            .with_for_update()
        )

        if refresh_token is None:
            db.session.rollback()
            return False, "刷新令牌无效"

        # 5. 已经撤销的令牌不能再次用于退出
        if refresh_token.revoked_at is not None:
            db.session.rollback()
            return False, "刷新令牌已经失效"

        # 注意：退出登录不检查 Refresh Token 的自然过期时间。
        # 只要它尚未撤销且仍能定位到 Session，就允许结束该 Session。

        # 6. 撤销当前 Session 关联的全部 Refresh Token
        db.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.session_id == session_id,
                RefreshToken.revoked_at.is_(None)
            )
            .values(revoked_at=now)
        )

        # 7. 撤销整个 Session
        db.session.execute(
            update(UserSession)
            .where(
                UserSession.id == session_id,
                UserSession.revoked_at.is_(None)
            )
            .values(revoked_at=now)
        )

        # 8. 统一提交
        db.session.commit()

        return True, "退出登录成功"

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("撤销登录会话时发生数据库错误")
        raise