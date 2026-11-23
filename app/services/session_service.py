
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.extensions import db
from app.models.user import User
from app.models.user_session import UserSession
from app.models.refresh_token import RefreshToken


SESSION_EXPIRES_DAYS = 7

DEVICE_TYPES = {"pc", "mobile"}


def _utc_now():
    """获取当前 UTC 时间，并转换为无时区时间"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_session_token():
    """生成随机 Session Token"""
    return secrets.token_urlsafe(32)


def _hash_session_token(session_token: str):
    """计算 Session Token 的 SHA-256 摘要"""
    return hashlib.sha256(
        session_token.encode("utf-8")
    ).hexdigest()


def _lock_user(user_id: int):
    """锁定用户记录"""

    return db.session.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    )


def _lock_user_session(session_id: int, user_id: int):
    """按照统一顺序锁定指定 Session"""

    return db.session.scalar(
        select(UserSession)
        .where(
            UserSession.id == session_id,
            UserSession.user_id == user_id
        )
        .with_for_update()
    )


def _lock_refresh_tokens(session_ids: list[int]):
    """锁定指定 Session 关联的有效 Refresh Token"""

    if not session_ids:
        return []

    return list(
        db.session.scalars(
            select(RefreshToken)
            .where(
                RefreshToken.session_id.in_(session_ids),
                RefreshToken.revoked_at.is_(None)
            )
            .with_for_update()
        ).all()
    )


def _revoke_locked_sessions(
    user_sessions: list[UserSession],
    now: datetime
):
    """
    撤销已经锁定的 Session 及其关联 Refresh Token。

    调用前提：
    1. 已经锁定 User。
    2. 已经锁定相关 UserSession。

    此函数接下来才锁定 RefreshToken。
    """

    if not user_sessions:
        return 0

    session_ids = [
        user_session.id
        for user_session in user_sessions
    ]

    # ① 锁定所有关联的 Refresh Token
    refresh_tokens = _lock_refresh_tokens(session_ids)

    # ② 撤销 Refresh Token
    for refresh_token in refresh_tokens:
        refresh_token.revoked_at = now

    # ③ 撤销 UserSession
    for user_session in user_sessions:
        user_session.revoked_at = now

    return len(user_sessions)


def create_session(user_id: int, device_type: str):
    """创建新的用户 Session，并撤销同设备类型的旧 Session"""

    if (not isinstance(device_type, str)or device_type not in DEVICE_TYPES):
        raise ValueError("不支持的设备类型")

    # ① 锁定 User，保证同一用户的并发登录串行执行
    user = _lock_user(user_id)

    if user is None:
        raise ValueError("用户不存在")

    # ② 再次检查账户状态，防止账户被禁用后仍创建 Session
    if user.status != 1:
        raise ValueError("当前账户已被禁用，无法创建登录会话")

    now = _utc_now()

    # ③ 锁定该用户同设备类型下尚未撤销的 Session
    # 包括已经自然过期但 revoked_at 仍然为空的记录
    old_sessions = list(
        db.session.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.device_type == device_type,
                UserSession.revoked_at.is_(None)
            )
            .with_for_update()
        ).all()
    )

    # ④ 按 User → UserSession → RefreshToken 的顺序撤销旧会话
    _revoke_locked_sessions(old_sessions, now)

    # ⑤ 生成新的随机 Session Token
    raw_token = _generate_session_token()
    token_hash = _hash_session_token(raw_token)

    # ⑥ 创建新的 UserSession
    user_session = UserSession(
        user_id=user_id,
        session_token_hash=token_hash,
        device_type=device_type,
        created_at=now,
        expires_at=now + timedelta(days=SESSION_EXPIRES_DAYS)
    )

    db.session.add(user_session)

    # ⑦ 提前写入数据库，获取自增 Session ID
    db.session.flush()

    return raw_token, user_session


def validate_session(session_token: str):
    """通过原始 Session Token 验证网页登录状态"""

    if not isinstance(session_token, str) or not session_token:
        return None

    # ① 计算 Token 摘要
    token_hash = _hash_session_token(session_token)

    # ② 查询数据库
    user_session = db.session.scalar(
        select(UserSession)
        .where(UserSession.session_token_hash == token_hash)
    )

    # ③ 检查是否存在或已经撤销
    if user_session is None or user_session.revoked_at is not None:
        return None

    # ④ 检查是否自然过期
    if user_session.expires_at <= _utc_now():
        return None

    return user_session


def validate_session_by_id(session_id: int, user_id: int):
    """通过 Session ID 和 User ID 验证 API 登录状态"""

    user_session = db.session.scalar(
        select(UserSession)
        .where(
            UserSession.id == session_id,
            UserSession.user_id == user_id
        )
    )

    if user_session is None or user_session.revoked_at is not None:
        return None

    if user_session.expires_at <= _utc_now():
        return None

    return user_session


def revoke_session(session_token: str):
    """通过网页 Session Token 撤销整个登录会话"""

    if not isinstance(session_token, str) or not session_token:
        return False

    # ① 根据 Token 摘要进行初步查询
    # 此处暂时不加锁，只用于获取 user_id
    token_hash = _hash_session_token(session_token)

    token_info = db.session.execute(
        select(
            UserSession.id,
            UserSession.user_id
        )
        .where(UserSession.session_token_hash == token_hash)
    ).first()

    if token_info is None:
        return False

    session_id, user_id = token_info

    # ② 锁定 User
    user = _lock_user(user_id)

    if user is None:
        return False

    # ③ 锁定对应 UserSession
    user_session = _lock_user_session(
        session_id=session_id,
        user_id=user_id
    )

    if user_session is None or user_session.revoked_at is not None:
        return False

    now = _utc_now()

    # ④ 撤销 Session 及其关联 Refresh Token
    _revoke_locked_sessions([user_session], now)

    return True


def revoke_device_sessions(user_id: int, device_type: str):
    """撤销用户指定设备类型的所有 Session"""

    if (not isinstance(device_type, str)or device_type not in DEVICE_TYPES):
        raise ValueError("不支持的设备类型")

    # ① 锁定 User
    user = _lock_user(user_id)

    if user is None:
        return 0

    # ② 锁定指定设备类型的所有有效 Session
    user_sessions = list(
        db.session.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.device_type == device_type,
                UserSession.revoked_at.is_(None)
            )
            .with_for_update()
        ).all()
    )

    # ③ 撤销关联 Refresh Token 和 Session
    return _revoke_locked_sessions(user_sessions, _utc_now())


def revoke_all_sessions(user_id: int):
    """撤销用户所有设备的 Session"""

    # ① 锁定 User
    user = _lock_user(user_id)

    if user is None:
        return 0

    # ② 锁定该用户所有尚未撤销的 Session
    user_sessions = list(
        db.session.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None)
            )
            .with_for_update()
        ).all()
    )

    # ③ 撤销所有关联 Refresh Token 和 Session
    return _revoke_locked_sessions(user_sessions, _utc_now())
