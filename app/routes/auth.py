
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    current_app,
    g
)

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db

from app.services.auth_service import (
    register_user,
    authenticate_user,
    issue_tokens,
    refresh_auth_tokens,
    revoke_refresh_token,
)

from app.services.session_service import (
    create_session,
    revoke_session,
    SESSION_EXPIRES_DAYS
)

from app.utils.auth import token_required


auth_bp = Blueprint("auth", __name__)


# 自定义网页认证 Cookie 名称
AUTH_SESSION_COOKIE_NAME = "personal_vault_session"


def _get_web_device_type():
    """根据 User-Agent 粗略判断网页访问设备类型"""

    user_agent = request.headers.get("User-Agent", "").lower()

    mobile_keywords = (
        "android",
        "iphone",
        "ipad",
        "ipod",
        "mobile"
    )

    if any(keyword in user_agent for keyword in mobile_keywords):
        return "mobile"

    return "pc"


def _set_session_cookie(response, raw_token):
    """将原始 Session Token 写入浏览器 Cookie"""

    response.set_cookie(
        key=AUTH_SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=SESSION_EXPIRES_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=current_app.config.get("SESSION_COOKIE_SECURE", False),
        samesite="Lax",
        path="/"
    )

    return response


def _delete_session_cookie(response):
    """删除浏览器中的自定义 Session Cookie"""

    response.delete_cookie(
        key=AUTH_SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=current_app.config.get("SESSION_COOKIE_SECURE", False),
        samesite="Lax"
    )

    return response


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """处理用户网页登录请求"""

    # 1. GET 请求：显示登录页面
    if request.method == "GET":
        return render_template("login.html")

    # 2. POST 请求：获取用户提交的表单数据
    login_identifier = request.form.get("login_identifier", "")
    password = request.form.get("password", "")

    # 3. 获取登录来源信息
    ip_address = request.remote_addr
    user_agent = request.headers.get("User-Agent")

    # 4. 验证用户账号和密码
    success, message, user = authenticate_user(
        login_identifier=login_identifier,
        password=password,
        ip_address=ip_address,
        user_agent=user_agent
    )

    # 5. 验证失败：返回登录页面
    if not success:
        flash(message, "error")

        return render_template(
            "login.html",
            login_identifier=login_identifier
        )

    try:
        # 6. 根据访问设备创建 Session
        device_type = _get_web_device_type()

        raw_token, user_session = create_session(
            user_id=user.id,
            device_type=device_type
        )

        # 7. 提交 Session 创建及旧 Session 撤销操作
        db.session.commit()

    except (SQLAlchemyError, ValueError):
        db.session.rollback()

        current_app.logger.exception("网页登录时创建 Session 失败")

        flash("登录暂时失败，请稍后重试", "error")

        return render_template(
            "login.html",
            login_identifier=login_identifier
        )

    # 8. 创建响应并设置自定义认证 Cookie
    response = redirect(url_for("main.dashboard"))
    _set_session_cookie(response, raw_token)

    # 9. 提示登录成功
    flash(message, "success")

    return response


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """撤销当前浏览器的 Session 并退出登录"""

    # 1. 获取当前浏览器保存的 Session Token
    raw_token = request.cookies.get(AUTH_SESSION_COOKIE_NAME)

    try:
        # 2. 如果 Cookie 存在，撤销对应 Session
        if raw_token:
            revoke_session(raw_token)

        # 3. 提交 Session 和关联 Refresh Token 的撤销操作
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("网页登录退出时撤销 Session 失败")

        return jsonify({
            "code": 500,
            "message": "退出登录失败，请稍后重试",
            "data": None
        }), 500

    # 4. 删除浏览器中的认证 Cookie
    response = redirect(url_for("auth.login"))
    _delete_session_cookie(response)

    # 5. 提示退出成功
    flash("已成功退出登录", "success")

    return response


@auth_bp.route("/api/auth/register", methods=["POST"])
def register_api():
    """处理 JSON 格式的用户注册请求"""

    data = request.get_json(silent=True)

    # 1. 检查请求数据是否为 JSON 对象
    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    username = data.get("username", "")
    email = data.get("email", "")
    password = data.get("password", "")
    confirmation = data.get("confirmation", "")

    # 2. 检查字段类型
    if not all(
        isinstance(value, str)
        for value in (username, email, password, confirmation)
    ):
        return jsonify({
            "code": 400,
            "message": "注册参数格式错误",
            "data": None
        }), 400

    # 3. 调用注册业务层
    success, message, user = register_user(
        username=username,
        email=email,
        password=password,
        confirmation=confirmation
    )

    if not success:
        return jsonify({
            "code": 400,
            "message": message,
            "data": None
        }), 400

    return jsonify({
        "code": 201,
        "message": "注册成功",
        "data": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email
        }
    }), 201


@auth_bp.route("/api/auth/login", methods=["POST"])
def login_api():
    """处理 JSON 格式的用户登录请求"""

    data = request.get_json(silent=True)

    # 1. 检查请求数据格式
    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    login_identifier = data.get("login_identifier", "")
    password = data.get("password", "")
    device_type = data.get("device_type")

    # 2. 检查登录参数类型
    if (
        not isinstance(login_identifier, str)
        or not isinstance(password, str)
    ):
        return jsonify({
            "code": 400,
            "message": "登录账号或密码格式错误",
            "data": None
        }), 400

    # 3. 检查设备类型
    if device_type not in {"pc", "mobile"}:
        return jsonify({
            "code": 400,
            "message": "设备类型必须为 pc 或 mobile",
            "data": None
        }), 400

    # 4. 获取登录来源信息
    ip_address = request.remote_addr
    user_agent = request.headers.get("User-Agent")

    # 5. 验证用户账号和密码
    success, message, user = authenticate_user(
        login_identifier=login_identifier,
        password=password,
        ip_address=ip_address,
        user_agent=user_agent
    )

    if not success:
        return jsonify({
            "code": 401,
            "message": message,
            "data": None
        }), 401

    try:
        # 6. 创建 UserSession
        raw_session_token, user_session = create_session(
            user_id=user.id,
            device_type=device_type
        )

        # 7. 签发绑定当前 Session 的 Access Token 和 Refresh Token
        tokens = issue_tokens(user, user_session)

        # 8. 统一提交
        # 包含旧 Session 撤销、新 Session 创建和 Refresh Token 创建
        db.session.commit()

    except (SQLAlchemyError, ValueError):
        db.session.rollback()

        current_app.logger.exception("API 登录时创建认证凭证失败")

        return jsonify({
            "code": 500,
            "message": "登录暂时失败，请稍后重试",
            "data": None
        }), 500

    # 9. 返回认证令牌
    return jsonify({
        "code": 200,
        "message": "登录成功",
        "data": {
            "user": {
                "id": str(user.id),
                "username": user.username,
                "email": user.email
            },
            **tokens
        }
    }), 200


@auth_bp.route("/api/auth/me", methods=["GET"])
@token_required
def get_current_user():
    """获取当前登录用户的信息"""

    user = g.current_user

    return jsonify({
        "code": 200,
        "message": "获取用户信息成功",
        "data": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email
        }
    }), 200


@auth_bp.route("/api/auth/refresh", methods=["POST"])
def refresh_api():
    """使用 Refresh Token 刷新认证令牌"""

    # 1. 获取客户端提交的 JSON 数据
    data = request.get_json(silent=True)

    # 2. 检查请求数据格式
    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    # 3. 获取 Refresh Token
    refresh_token = data.get("refresh_token", "")

    if not isinstance(refresh_token, str) or not refresh_token:
        return jsonify({
            "code": 400,
            "message": "刷新令牌不能为空",
            "data": None
        }), 400

    try:
        # 4. 验证旧令牌，并在原 Session 下签发新令牌
        success, message, tokens = refresh_auth_tokens(refresh_token)

    except SQLAlchemyError:
        return jsonify({
            "code": 500,
            "message": "令牌刷新失败，请稍后重试",
            "data": None
        }), 500

    # 5. 处理刷新失败
    if not success:
        return jsonify({
            "code": 401,
            "message": message,
            "data": None
        }), 401

    # 6. 返回新令牌
    return jsonify({
        "code": 200,
        "message": message,
        "data": tokens
    }), 200


@auth_bp.route("/api/auth/logout", methods=["POST"])
def logout_api():
    """撤销当前 API Session 并退出登录"""

    # 1. 获取 JSON 请求数据
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    # 2. 获取 Refresh Token
    refresh_token = data.get("refresh_token", "")

    if not isinstance(refresh_token, str) or not refresh_token:
        return jsonify({
            "code": 400,
            "message": "刷新令牌不能为空",
            "data": None
        }), 400

    try:
        # 3. 撤销 Refresh Token 所属的整个 Session
        success, message = revoke_refresh_token(refresh_token)

    except SQLAlchemyError:
        return jsonify({
            "code": 500,
            "message": "退出登录失败，请稍后重试",
            "data": None
        }), 500

    if not success:
        return jsonify({
            "code": 401,
            "message": message,
            "data": None
        }), 401

    return jsonify({
        "code": 200,
        "message": message,
        "data": None
    }), 200


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """处理用户注册页面"""

    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "")
    email = request.form.get("email", "")
    password = request.form.get("password", "")
    confirmation = request.form.get("confirmation", "")

    success, message, user = register_user(
        username=username,
        email=email,
        password=password,
        confirmation=confirmation
    )

    if not success:
        flash(message, "error")

        return render_template(
            "register.html",
            username=username,
            email=email
        )

    flash(message, "success")

    return redirect(url_for("auth.login"))
