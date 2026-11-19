
import os


class Config:
    # Flask 应用密钥，用于 Session、Flash 等功能
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")

    # 数据库连接地址
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")

    # 关闭 SQLAlchemy 对象修改追踪
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT（JSON Web Token）签名密钥，与 Flask 密钥分开
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY")

    # JWT 签名算法
    JWT_ALGORITHM = "HS256"

    # Access Token（访问令牌）有效期，单位：分钟
    ACCESS_TOKEN_EXPIRES_MINUTES = int(
        os.environ.get("ACCESS_TOKEN_EXPIRES_MINUTES", "15")
    )

    # Refresh Token（刷新令牌）有效期，单位：天
    REFRESH_TOKEN_EXPIRES_DAYS = int(
        os.environ.get("REFRESH_TOKEN_EXPIRES_DAYS", "30")
    )
