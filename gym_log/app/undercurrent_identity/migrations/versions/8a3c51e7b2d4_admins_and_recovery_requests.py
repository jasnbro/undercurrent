"""admins (users.admin_at), confirmed admin actions, recovery requests

Only adds nullable columns and a table, so the previous version keeps
working against this schema.

Revision ID: 8a3c51e7b2d4
Revises: d41d62004971
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "8a3c51e7b2d4"
down_revision = "d41d62004971"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("admin_at", sa.DateTime(timezone=True)))
    op.add_column("challenges", sa.Column("action", sa.Text()))
    op.create_table(
        "recovery_requests",
        sa.Column("user_id", sa.String(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("recovery_requests")
    op.drop_column("challenges", "action")
    op.drop_column("users", "admin_at")
