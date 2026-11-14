from flask import Flask
from dotenv import load_dotenv
load_dotenv()
from app.config import Config
from app.routes.auth import auth_bp
from app.routes.main import main_bp
from app.routes.resource import resource_bp
from app.routes.article import article_bp
from app.routes.file import file_bp
from app.routes.repository import repository_bp
from app.routes.favorite import favorite_bp
from app.routes.recycle_bin import recycle_bin_bp
from app.routes.settings import settings_bp

from app.extensions import db,migrate

from app import models





def create_app():
    app = Flask(__name__)

#注册蓝图部分
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(resource_bp)
    app.register_blueprint(article_bp)
    app.register_blueprint(file_bp)
    app.register_blueprint(repository_bp)
    app.register_blueprint(favorite_bp)
    app.register_blueprint(recycle_bin_bp)
    app.register_blueprint(settings_bp)
#加载配置
    app.config.from_object(Config)
    db.init_app(app)
    migrate.init_app(app, db)


    return app