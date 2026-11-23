
from flask import (
    Flask,
    request,
    redirect,
    url_for,
    make_response,
    current_app,
    g
)

from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError


# ① 先加载环境变量，再导入 Config
load_dotenv()


from app.config import Config
from app.extensions import db, migrate
from app import models

from app.models.user import User
from app.services.session_service import validate_session

from app.routes.auth import auth_bp
from app.routes.main import main_bp
from app.routes.resource import resource_bp
from app.routes.article import article_bp
from app.routes.file import file_bp
from app.routes.repository import repository_bp
from app.routes.favorite import favorite_bp
from app.routes.recycle_bin import recycle_bin_bp
from app.routes.settings import settings_bp
from app.routes.folder import folder_bp


# 需要登录才能访问的网页蓝图
WEB_AUTH_BLUEPRINTS = {
    "main",
    "resource",
    "article",
    "file",
    "repository",
    "favorite",
    "recycle_bin",
    "settings"
}


# 必须与 auth.py 中的 Cookie 名称一致
AUTH_SESSION_COOKIE_NAME = "personal_vault_session"


def create_app():

    # ② 创建 Flask 应用实例
    app = Flask(__name__)

    # ③ 加载项目配置
    app.config.from_object(Config)

    # ④ 初始化数据库和迁移扩展
    db.init_app(app)
    migrate.init_app(app, db)

    # ⑤ 注册各个功能蓝图
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(resource_bp)
    app.register_blueprint(article_bp)
    app.register_blueprint(file_bp)
    app.register_blueprint(repository_bp)
    app.register_blueprint(favorite_bp)
    app.register_blueprint(recycle_bin_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(folder_bp)

    # ⑥ 注册应用级请求钩子
    @app.before_request
    def authenticate_web_request():

        # API 请求不使用网页 Cookie 认证
        # 受保护的 API 由各自的 token_required 装饰器验证 JWT
        if request.path.startswith("/api/"):
            return None

        # 只保护指定的网页蓝图
        if request.blueprint not in WEB_AUTH_BLUEPRINTS:
            return None

        # 获取浏览器中的 Session Token
        raw_token = request.cookies.get(AUTH_SESSION_COOKIE_NAME)

        # 没有 Cookie，说明用户没有登录
        if not raw_token:
            return redirect(url_for("auth.login"))

        try:
            # 验证数据库中的 Session 是否有效
            user_session = validate_session(raw_token)

            if user_session is None:
                response = make_response(
                    redirect(url_for("auth.login"))
                )

                response.delete_cookie(
                    AUTH_SESSION_COOKIE_NAME,
                    path="/",
                    httponly=True,
                    secure=app.config.get(
                        "SESSION_COOKIE_SECURE", False
                    ),
                    samesite="Lax"
                )

                return response

            # 根据 Session 查询当前用户
            user = db.session.get(User, user_session.user_id)

            # 检查用户是否存在，以及账户是否被禁用
            if user is None or user.status != 1:
                response = make_response(
                    redirect(url_for("auth.login"))
                )

                response.delete_cookie(
                    AUTH_SESSION_COOKIE_NAME,
                    path="/",
                    httponly=True,
                    secure=app.config.get(
                        "SESSION_COOKIE_SECURE", False
                    ),
                    samesite="Lax"
                )

                return response

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "应用级网页认证时查询数据库失败"
            )

            return "服务暂时不可用，请稍后重试", 500

        # 将认证结果放入当前请求上下文
        g.current_user = user
        g.current_session = user_session

        return None

    return app
