"""add session_id to refresh tokens

Revision ID: b99bb76ea59c
Revises: 15fabcc2af3b
Create Date: 2026-11-20 15:08:26.668134

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = 'b99bb76ea59c'
down_revision = '15fabcc2af3b'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        # 新增 Session 外键字段
        batch_op.add_column(
            sa.Column(
                'session_id',
                mysql.BIGINT(unsigned=True),
                nullable=False
            )
        )

        # 新增普通索引
        batch_op.create_index(
            'idx_refresh_tokens_session_id',
            ['session_id'],
            unique=False
        )

        # 新增外键约束
        batch_op.create_foreign_key(
            'fk_refresh_tokens_session_id_user_sessions',
            'user_sessions',
            ['session_id'],
            ['id']
        )

    # ### end Alembic commands ###


def downgrade():
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        # 先删除外键
        batch_op.drop_constraint(
            'fk_refresh_tokens_session_id_user_sessions',
            type_='foreignkey'
        )

        # 再删除索引
        batch_op.drop_index('idx_refresh_tokens_session_id')

        # 最后删除字段
        batch_op.drop_column('session_id')

    # ### end Alembic commands ###
