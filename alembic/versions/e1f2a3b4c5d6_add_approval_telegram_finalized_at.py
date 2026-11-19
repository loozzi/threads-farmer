"""add approval_queue.telegram_finalized_at

Revision ID: e1f2a3b4c5d6
Revises: dbaeaced6b38
Create Date: 2026-11-19 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'e1f2a3b4c5d6'
down_revision: Union[str, Sequence[str], None] = 'dbaeaced6b38'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('approval_queue', sa.Column('telegram_finalized_at', sa.DateTime(timezone=True), nullable=True))
    # Bản nháp đã quyết trước migration: coi như tin Telegram đã xử lý, tránh sửa lại hàng loạt.
    op.execute("UPDATE approval_queue SET telegram_finalized_at = updated_at "
               "WHERE status != 'pending' AND telegram_message_id IS NOT NULL")


def downgrade() -> None:
    op.drop_column('approval_queue', 'telegram_finalized_at')
