import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
#数据库连接地址
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    #关闭对象修改追踪
    SQLALCHEMY_TRACK_MODIFICATIONS = False