
# 导入全部模型，确保所有模型注册到 SQLAlchemy
from app import models

# 导入数据库扩展对象
from app.extensions import db

# 导入 ORM 映射配置函数
from sqlalchemy.orm import configure_mappers

# 导入唯一约束类型
from sqlalchemy import UniqueConstraint


def check_models():
    """统一检查所有模型的字段、主键、外键、索引和约束。"""

    # 配置 ORM 映射，检查 relationship 和 back_populates
    configure_mappers()

    # 获取全部已注册的数据表
    tables = db.metadata.tables

    print("=" * 70)
    print("Personal Vault 数据库模型统一检查")
    print("=" * 70)

    # 输出数据表总数
    print(f"\n数据表总数：{len(tables)}")

    # 按照表名排序，逐张检查
    for table_name in sorted(tables):

        # 获取当前数据表对象
        table = tables[table_name]

        print("\n" + "=" * 70)
        print(f"数据表：{table_name}")
        print("=" * 70)

        # 检查字段定义
        print("\n【字段信息】")

        for column in table.columns:

            # 获取字段的数据类型
            column_type = column.type

            # 获取 MySQL 数据类型的 UNSIGNED 属性
            unsigned = getattr(column_type, "unsigned", None)

            # 将 UNSIGNED 属性转换为便于阅读的文字
            if unsigned is True:
                unsigned_info = "是"
            elif unsigned is False:
                unsigned_info = "否"
            else:
                # VARCHAR、DATETIME 等类型不适用 UNSIGNED
                unsigned_info = "不适用"

            # 获取字段默认值
            default = column.server_default

            if default is not None:
                default_info = str(default.arg)
            else:
                default_info = "无"

            # 输出字段详细信息
            print(
                f"字段：{column.name} | "
                f"类型：{column_type} | "
                f"UNSIGNED：{unsigned_info} | "
                f"允许为空：{column.nullable} | "
                f"主键：{column.primary_key} | "
                f"默认值：{default_info} | "
                f"自增：{column.autoincrement}"
            )

        # 检查主键
        print("\n【主键信息】")

        primary_key = table.primary_key

        if primary_key:
            print(
                "主键字段：",
                [column.name for column in primary_key.columns]
            )
        else:
            print("没有主键")

        # 检查外键
        print("\n【外键信息】")

        foreign_keys = list(table.foreign_keys)

        if foreign_keys:
            for foreign_key in foreign_keys:
                print(
                    f"{foreign_key.parent.name} "
                    f"-> {foreign_key.target_fullname}"
                )
        else:
            print("没有外键")

        # 检查独立唯一约束
        print("\n【唯一约束】")

        unique_constraints = [
            constraint
            for constraint in table.constraints
            if isinstance(constraint, UniqueConstraint)
        ]

        if unique_constraints:
            for constraint in unique_constraints:
                print(
                    f"名称：{constraint.name} | "
                    f"字段：{[column.name for column in constraint.columns]}"
                )
        else:
            print("没有独立唯一约束")

        # 检查普通索引和唯一索引
        print("\n【索引信息】")

        indexes = list(table.indexes)

        if indexes:
            for index in indexes:
                print(
                    f"名称：{index.name} | "
                    f"字段：{[column.name for column in index.columns]} | "
                    f"唯一索引：{index.unique}"
                )
        else:
            print("没有独立索引")

    print("\n" + "=" * 70)
    print("全部模型结构检查完成！")
    print("=" * 70)


# 直接运行本文件时，执行统一检查
if __name__ == "__main__":
    check_models()
