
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
    change_password,
    get_user_login_logs
)

from app.services.session_service import (
    create_session,
    validate_session,
    revoke_session,
    SESSION_EXPIRES_DAYS
)

from app.utils.auth import token_required
from app.utils.tokens import generate_access_token

from app.models.user import User
from app.models.user_profile import UserProfile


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
    if (
        not isinstance(device_type, str)
        or device_type not in {"pc", "mobile"}
    ):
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


@auth_bp.route("/api/auth/web-token", methods=["POST"])
def get_web_access_token():
    """为已经网页登录的用户签发 API Access Token"""

    # 1. 从浏览器 Cookie 中获取原始 Session Token
    raw_token = request.cookies.get(AUTH_SESSION_COOKIE_NAME)

    if not raw_token:
        return jsonify({
            "code": 401,
            "message": "请先登录",
            "data": None
        }), 401

    try:
        # 2. 验证 Cookie 对应的 UserSession
        user_session = validate_session(raw_token)

        if user_session is None:
            return jsonify({
                "code": 401,
                "message": "登录状态已失效，请重新登录",
                "data": None
            }), 401

        # 3. 根据 Session 关联的用户 ID 查询用户
        user = db.session.get(User, user_session.user_id)

        if user is None:
            return jsonify({
                "code": 401,
                "message": "用户不存在，请重新登录",
                "data": None
            }), 401

        # 4. 检查账户状态
        if user.status != 1:
            return jsonify({
                "code": 403,
                "message": "当前账户已被禁用",
                "data": None
            }), 403

        # 5. 使用原有 Session 签发 Access Token
        access_token = generate_access_token(
            user_id=user.id,
            session_id=user_session.id
        )

        # 6. 返回 Access Token
        return jsonify({
            "code": 200,
            "message": "获取访问令牌成功",
            "data": {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": (
                    current_app.config["ACCESS_TOKEN_EXPIRES_MINUTES"] * 60
                )
            }
        }), 200

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("网页端获取 Access Token 失败")

        return jsonify({
            "code": 500,
            "message": "获取访问令牌失败，请稍后重试",
            "data": None
        }), 500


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


@auth_bp.route("/api/auth/password", methods=["POST"])
@token_required
def change_password_api():
    """修改当前登录用户的密码"""

    # 1. 获取 JSON 请求数据
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    # 2. 获取密码字段
    current_password = data.get("current_password")
    new_password = data.get("new_password")
    confirmation = data.get("confirmation")

    # 3. 获取当前登录用户
    user = g.current_user

    try:
        # 4. 调用密码修改业务
        success, message = change_password(
            user_id=user.id,
            current_password=current_password,
            new_password=new_password,
            confirmation=confirmation
        )

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("API 修改密码时发生数据库错误")

        return jsonify({
            "code": 500,
            "message": "修改密码失败，请稍后重试",
            "data": None
        }), 500

    # 5. 返回业务处理结果
    if not success:
        return jsonify({
            "code": 400,
            "message": message,
            "data": None
        }), 400

    return jsonify({
        "code": 200,
        "message": message,
        "data": None
    }), 200


@auth_bp.route("/api/auth/login-logs", methods=["GET"])
@token_required
def get_login_logs_api():
    """分页获取当前登录用户的登录记录"""

    # 1. 从查询参数中获取页码和每页数量
    # type=int 转换失败时返回 None，交由业务层进行参数校验
    page = request.args.get("page", default=1, type=int)
    page_size = request.args.get("page_size", default=20, type=int)

    # 2. 从认证上下文获取当前用户 ID
    # 不接受前端传入 user_id，避免越权查询其他用户记录
    user_id = g.current_user.id

    try:
        # 3. 调用业务层查询登录记录
        success, message, result = get_user_login_logs(
            user_id=user_id,
            page=page,
            page_size=page_size
        )

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception("查询登录记录时发生数据库错误")

        return jsonify({
            "code": 500,
            "message": "查询登录记录失败，请稍后重试",
            "data": None
        }), 500

    # 4. 处理分页参数错误
    if not success:
        return jsonify({
            "code": 400,
            "message": message,
            "data": None
        }), 400

    # 5. 将 ORM 模型转换为 JSON 可序列化的数据
    items = []

    for log in result["items"]:
        items.append({
            "id": str(log.id),
            "login_identifier": log.login_identifier,
            "ip_address": log.ip_address,
            "user_agent": log.user_agent,
            "login_status": log.login_status,
            "failure_reason": log.failure_reason,
            "created_at": (
                log.created_at.isoformat()
                if log.created_at else None
            )
        })

    # 6. 返回登录记录及分页信息
    return jsonify({
        "code": 200,
        "message": message,
        "data": {
            "items": items,
            "pagination": {
                "page": result["page"],
                "page_size": result["page_size"],
                "total": result["total"],
                "total_pages": result["total_pages"]
            }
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
        db.session.rollback()

        current_app.logger.exception("令牌刷新失败")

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
        db.session.rollback()

        current_app.logger.exception("API 退出登录失败")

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
