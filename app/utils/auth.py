from functools import wraps

import jwt

from flask import request, jsonify, g, current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.user import User
from app.services.session_service import validate_session_by_id


def token_required(view_function):
    """验证 JWT 访问令牌及其关联登录会话的装饰器"""

    @wraps(view_function)
    def decorated(*args, **kwargs):

        # ① 从请求头获取身份认证信息
        authorization = request.headers.get("Authorization", "")
        parts = authorization.split()

        # 检查 Bearer Token 格式
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({
                "code": 401,
                "message": "缺少有效的身份认证凭证",
                "data": None
            }), 401

        token = parts[1]

        try:
            # ② 验证 JWT 签名、有效期及必要声明
            # session_id 是我们项目自定义的登录会话标识
            payload = jwt.decode(
                token,
                current_app.config["JWT_SECRET_KEY"],
                algorithms=[current_app.config["JWT_ALGORITHM"]],
                options={
                    "require": ["exp", "iat", "sub", "session_id"]
                }
            )

        except jwt.ExpiredSignatureError:
            return jsonify({
                "code": 401,
                "message": "访问令牌已过期",
                "data": None
            }), 401

        except jwt.InvalidTokenError:
            return jsonify({
                "code": 401,
                "message": "访问令牌无效",
                "data": None
            }), 401

        # ③ 确保当前令牌是 Access Token
        if payload.get("type") != "access":
            return jsonify({
                "code": 401,
                "message": "令牌类型错误",
                "data": None
            }), 401

        # ④ 获取 JWT 中的用户 ID 和 Session ID
        user_id = payload.get("sub")
        session_id = payload.get("session_id")

        # 检查 ID 是否为有效的正整数
        try:
            if isinstance(user_id, bool) or isinstance(session_id, bool):
                raise ValueError

            user_id = int(user_id)
            session_id = int(session_id)

            if user_id <= 0 or session_id <= 0:
                raise ValueError

        except (TypeError, ValueError):
            return jsonify({
                "code": 401,
                "message": "令牌内容无效",
                "data": None
            }), 401

        try:
            # ⑤ 根据 JWT 中的用户 ID 查询用户
            user = db.session.get(User, user_id)

            if user is None:
                return jsonify({
                    "code": 401,
                    "message": "用户不存在",
                    "data": None
                }), 401

            # ⑥ 检查账户是否处于正常状态
            if user.status != 1:
                return jsonify({
                    "code": 403,
                    "message": "当前账户已被禁用",
                    "data": None
                }), 403

            # ⑦ 根据 Session ID 和用户 ID 验证数据库登录会话
            # 必须同时匹配两个 ID，防止使用其他用户的 Session
            user_session = validate_session_by_id(
                session_id=session_id,
                user_id=user_id
            )

            if user_session is None:
                return jsonify({
                    "code": 401,
                    "message": "登录会话已失效，请重新登录",
                    "data": None
                }), 401

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "身份认证时查询数据库失败"
            )

            return jsonify({
                "code": 500,
                "message": "身份认证暂时失败，请稍后重试",
                "data": None
            }), 500

        # ⑧ 将认证结果保存到当前请求上下文
        g.current_user = user
        g.current_session = user_session

        # ⑨ 身份认证全部通过，执行原来的路由函数
        return view_function(*args, **kwargs)

    return decorated