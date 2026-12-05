"""add_session_rotation_columns

Revision ID: d5e8f1a23456
Revises: c4d9a8e12345
Create Date: 2026-12-06 00:59:30.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5e8f1a23456'
down_revision: Union[str, Sequence[str], None] = 'c4d9a8e12345'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add refresh token rotation tracking columns to user_sessions."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("user_sessions")}

    if "previous_refresh_token_hash" not in existing_cols:
        op.add_column(
            "user_sessions",
            sa.Column("previous_refresh_token_hash", sa.String(length=64), nullable=True),
        )
    if "rotated_at" not in existing_cols:
        op.add_column(
            "user_sessions",
            sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    """Remove refresh token rotation tracking columns from user_sessions."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("user_sessions")}

    if "rotated_at" in existing_cols:
        op.drop_column("user_sessions", "rotated_at")
    if "previous_refresh_token_hash" in existing_cols:
        op.drop_column("user_sessions", "previous_refresh_token_hash")
