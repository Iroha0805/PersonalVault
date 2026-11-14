from sqlalchemy.orm import configure_mappers

from app import create_app
from app.extensions import db
from app.models.resource_tag import ResourceTag

app = create_app()

with app.app_context():
    configure_mappers()
    print("ORM 映射配置成功！")

    print("\n当前已注册的数据表：")
    for table_name in db.metadata.tables.keys():
        print(table_name)

    print("\nResourceTag 普通索引：")
    for index in ResourceTag.__table__.indexes:
        columns = [column.name for column in index.columns]
        print(index.name, columns)

    print("\nResourceTag 唯一约束：")
    for constraint in ResourceTag.__table__.constraints:
        if constraint.__class__.__name__ == "UniqueConstraint":
            columns = [column.name for column in constraint.columns]
            print(constraint.name, columns)

    print("\nResourceTag 外键：")
    for column in ResourceTag.__table__.columns:
        for foreign_key in column.foreign_keys:
            print(column.name, "->", foreign_key.target_fullname)

if __name__ == "__main__":
    app.run(debug=True)