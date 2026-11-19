
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    current_app,
    g,
    session,
    url_for
)

from sqlalchemy.exc import SQLAlchemyError

from app.services.auth_service import (
    register_user,
    authenticate_user,
    issue_tokens,
    refresh_auth_tokens,
    revoke_refresh_token,
)

from app.utils.auth import token_required


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """处理用户网页登录请求"""

    # ① GET 请求：显示登录页面
    if request.method == "GET":
        return render_template("login.html")

    # ② POST 请求：获取用户提交的表单数据
    login_identifier = request.form.get("login_identifier", "")
    password = request.form.get("password", "")

    # ③ 获取登录来源信息
    ip_address = request.remote_addr
    user_agent = request.headers.get("User-Agent")

    # ④ 验证用户账号和密码
    success, message, user = authenticate_user(
        login_identifier=login_identifier,
        password=password,
        ip_address=ip_address,
        user_agent=user_agent
    )

    # ⑤ 验证失败：返回登录页面
    if not success:
        flash(message, "error")
        return render_template(
            "login.html",
            login_identifier=login_identifier
        )

    # ⑥ 验证成功：建立 Flask Session
    session.clear()
    session["user_id"] = user.id

    # ⑦ 登录成功：跳转到首页
    flash(message, "success")
    return redirect(url_for("main.dashboard"))

@auth_bp.route("/logout")
def logout():

    # ① 清除当前浏览器的登录状态
    session.clear()

    # ② 提示用户已经退出
    flash("已成功退出登录", "success")

    # ③ 跳转到登录页面
    return redirect(url_for("auth.login"))


@auth_bp.route("/api/auth/register", methods=["POST"])
def register_api():
    """处理 JSON 格式的用户注册请求"""

    data = request.get_json(silent=True)

    # 检查请求数据是否为 JSON 对象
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

    # 检查字段类型，避免非字符串数据进入校验逻辑
    if not all(
        isinstance(value, str)
        for value in (username, email, password, confirmation)
    ):
        return jsonify({
            "code": 400,
            "message": "注册参数格式错误",
            "data": None
        }), 400

    # 调用注册业务层，完成校验、密码哈希和数据库写入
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

    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    login_identifier = data.get("login_identifier", "")
    password = data.get("password", "")

    if not isinstance(login_identifier, str) or not isinstance(password, str):
        return jsonify({
            "code": 400,
            "message": "登录账号或密码格式错误",
            "data": None
        }), 400

    ip_address = request.remote_addr
    user_agent = request.headers.get("User-Agent")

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
        # 登录成功后签发访问令牌和刷新令牌
        tokens = issue_tokens(user)

    except SQLAlchemyError:
        current_app.logger.exception("登录时签发刷新令牌失败")

        return jsonify({
            "code": 500,
            "message": "登录暂时失败，请稍后重试",
            "data": None
        }), 500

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

    # 4. 检查令牌格式
    if not isinstance(refresh_token, str) or not refresh_token:
        return jsonify({
            "code": 400,
            "message": "刷新令牌不能为空",
            "data": None
        }), 400

    try:
        # 5. 调用业务层，验证旧令牌并签发新令牌
        success, message, tokens = refresh_auth_tokens(refresh_token)

    except SQLAlchemyError:
        return jsonify({
            "code": 500,
            "message": "令牌刷新失败，请稍后重试",
            "data": None
        }), 500

    # 6. 处理刷新失败
    if not success:
        return jsonify({
            "code": 401,
            "message": message,
            "data": None
        }), 401

    # 7. 返回新的认证令牌
    return jsonify({
        "code": 200,
        "message": message,
        "data": tokens
    }), 200

@auth_bp.route("/api/auth/logout", methods=["POST"])
def logout_api():
    """用户退出登录"""

    # ① 获取 JSON 请求数据
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "code": 400,
            "message": "请求数据格式错误",
            "data": None
        }), 400

    # ② 获取 Refresh Token
    refresh_token = data.get("refresh_token", "")

    if not isinstance(refresh_token, str) or not refresh_token:
        return jsonify({
            "code": 400,
            "message": "刷新令牌不能为空",
            "data": None
        }), 400

    # ③ 调用业务层撤销令牌
    try:
        success, message = revoke_refresh_token(refresh_token)

    except SQLAlchemyError:
        return jsonify({
            "code": 500,
            "message": "退出登录失败，请稍后重试",
            "data": None
        }), 500

    # ④ 根据业务处理结果返回响应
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
