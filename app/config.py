import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY")
    JWT_ALGORITHM = "HS256"

    ACCESS_TOKEN_EXPIRES_MINUTES = int(
        os.environ.get("ACCESS_TOKEN_EXPIRES_MINUTES", "15")
    )

    REFRESH_TOKEN_EXPIRES_DAYS = int(
        os.environ.get("REFRESH_TOKEN_EXPIRES_DAYS", "30")
    )

    # 普通仓库文件存储目录
    FILE_STORAGE_ROOT = os.environ.get(
        "FILE_STORAGE_ROOT",
        r"D:\PersonalVaultStorage"
        if os.name == "nt"
        else "/var/lib/personal-vault/files"
    )

    # 用户头像独立存储目录
    AVATAR_STORAGE_ROOT = os.environ.get(
        "AVATAR_STORAGE_ROOT",
        os.path.join(FILE_STORAGE_ROOT, "avatars")
    )

    # 允许上传的头像格式
    ALLOWED_AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}

    # 单个仓库资源最大允许 5 GB
    MAX_FILE_SIZE_BYTES = int(
        os.environ.get(
            "MAX_FILE_SIZE_BYTES",
            str(5 * 1024 * 1024 * 1024)
        )
    )

    # Flask 请求体上限：文件大小 + multipart 表单开销
    MAX_CONTENT_LENGTH = MAX_FILE_SIZE_BYTES + 1024 * 1024