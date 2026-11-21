from sqlalchemy.orm import configure_mappers
from app.models.refresh_token import RefreshToken
from app.models.user_session import UserSession

from app import create_app
from app.extensions import db

# 创建 Flask 应用
app = create_app()

with app.app_context():
    # 触发 SQLAlchemy ORM 映射配置
    configure_mappers()

    print("ORM 映射配置成功！")

    # 查看已经注册的数据表
    print("\n当前注册的数据表：")
    for table_name in db.metadata.tables.keys():
        print(table_name)

    # 检查 User 和 UserSession 的双向关系
    from app.models.user import User
    from app.models.user_session import UserSession

    print("\nUser.user_sessions:")
    print(User.user_sessions.property)

    print("\nUserSession.user:")
    print(UserSession.user.property)

    print("\nUserSession.refresh_tokens:")
    print(UserSession.refresh_tokens)

    print("\nRefreshToken.user_session:")
    print(RefreshToken.user_session)