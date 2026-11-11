"""Initial schema for TaskFlow.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-04
"""
from alembic import op
from app.db.base import Base
from app import models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Metadata-driven bootstrap keeps the first migration aligned with ORM models.
    # Subsequent schema changes should use Alembic autogenerate and reviewed operations.
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
