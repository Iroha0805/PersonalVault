
from functools import wraps

import jwt

from flask import request, jsonify, g, current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.user import User


def token_required(view_function):
    """验证 JWT 访问令牌的装饰器"""

    @wraps(view_function)
    def decorated(*args, **kwargs):

        # 从请求头获取身份认证信息
        authorization = request.headers.get("Authorization", "")
        parts = authorization.split()

        # 检查 Bearer Token 的格式
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({
                "code": 401,
                "message": "缺少有效的身份认证凭证",
                "data": None
            }), 401

        token = parts[1]

        try:
            # 验证令牌签名、有效期及必要的声明
            payload = jwt.decode(
                token,
                current_app.config["JWT_SECRET_KEY"],
                algorithms=[current_app.config["JWT_ALGORITHM"]],
                options={
                    "require": ["exp", "iat", "sub"]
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

        # 确保当前令牌是访问令牌，而不是其他类型的令牌
        if payload.get("type") != "access":
            return jsonify({
                "code": 401,
                "message": "令牌类型错误",
                "data": None
            }), 401

        # 获取令牌中的用户 ID
        user_id = payload.get("sub")

        # 检查用户 ID 是否为有效的正整数
        try:
            user_id = int(user_id)

            if user_id <= 0:
                raise ValueError

        except (TypeError, ValueError):
            return jsonify({
                "code": 401,
                "message": "令牌内容无效",
                "data": None
            }), 401

        try:
            # 根据令牌中的用户 ID 查询用户
            user = db.session.get(User, user_id)

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("身份认证时查询用户失败")

            return jsonify({
                "code": 500,
                "message": "身份认证暂时失败，请稍后重试",
                "data": None
            }), 500

        # 检查用户是否存在
        if user is None:
            return jsonify({
                "code": 401,
                "message": "用户不存在",
                "data": None
            }), 401

        # 检查账户是否处于正常状态
        if user.status != 1:
            return jsonify({
                "code": 403,
                "message": "当前账户已被禁用",
                "data": None
            }), 403

        # 将当前用户保存到本次请求的上下文中
        g.current_user = user

        # 身份验证通过，执行原来的路由函数
        return view_function(*args, **kwargs)

    return decorated
