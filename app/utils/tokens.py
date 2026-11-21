import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from flask import current_app


def generate_access_token(user_id, session_id):
    """生成 JWT 访问令牌"""

    # 1. 获取当前 UTC 时间
    now = datetime.now(timezone.utc)

    # 2. 计算访问令牌过期时间
    expires_at = now + timedelta(
        minutes=current_app.config["ACCESS_TOKEN_EXPIRES_MINUTES"]
    )

    # 3. 构造 JWT 载荷
    payload = {
        "sub": str(user_id),
        "session_id": session_id,
        "type": "access",
        "iat": now,
        "exp": expires_at
    }

    # 4. 使用密钥签名，生成 JWT
    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"]
    )

    return token


def generate_refresh_token():
    """生成随机刷新令牌"""

    # 使用安全随机数生成器生成 32 字节随机凭证
    token = secrets.token_urlsafe(32)

    return token


def hash_refresh_token(token):
    """计算刷新令牌的 SHA-256 摘要"""

    # 将刷新令牌转换为 SHA-256 摘要，供数据库保存
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_refresh_token_expiration():
    """计算刷新令牌的过期时间（UTC）"""

    return (
        datetime.now(timezone.utc).replace(tzinfo=None)
        + timedelta(
            days=current_app.config["REFRESH_TOKEN_EXPIRES_DAYS"]
        )
    )