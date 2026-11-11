"""Add user experience, cosmetic ranks and award history.

Revision ID: 0002_user_experience
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_user_experience"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}

    # 0001_initial bootstraps from current ORM metadata. These checks also support
    # databases that were migrated with the earlier version of that migration.
    if "experience" not in user_columns:
        op.add_column(
            "users",
            sa.Column("experience", sa.Integer(), nullable=False, server_default="0"),
        )
    if "rank_level" not in user_columns:
        op.add_column(
            "users",
            sa.Column("rank_level", sa.Integer(), nullable=False, server_default="1"),
        )

    if "experience_events" not in inspector.get_table_names():
        op.create_table(
            "experience_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("source_type", sa.String(length=16), nullable=False),
            sa.Column("source_id", sa.Integer(), nullable=False),
            sa.Column("amount", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("source_type", "source_id", name="uq_experience_source"),
        )
        op.create_index("ix_experience_events_user_id", "experience_events", ["user_id"])
        op.create_index(
            "ix_experience_user_created",
            "experience_events",
            ["user_id", "created_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if "experience_events" in inspector.get_table_names():
        indexes = {index["name"] for index in inspector.get_indexes("experience_events")}
        if "ix_experience_user_created" in indexes:
            op.drop_index("ix_experience_user_created", table_name="experience_events")
        if "ix_experience_events_user_id" in indexes:
            op.drop_index("ix_experience_events_user_id", table_name="experience_events")
        op.drop_table("experience_events")

    if "users" in inspector.get_table_names():
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        if "rank_level" in user_columns:
            op.drop_column("users", "rank_level")
        if "experience" in user_columns:
            op.drop_column("users", "experience")
