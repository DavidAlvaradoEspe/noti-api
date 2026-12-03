"""add notification email quota composite index

Revision ID: a62cca7bf70c
Revises: 5f2422d3d16e
Create Date: 2026-12-03 13:32:34.971534

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a62cca7bf70c"
down_revision: str | Sequence[str] | None = "5f2422d3d16e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "ix_notification_channel_created_at_created_by_id",
        "notification",
        ["channel", "created_at", "created_by_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_notification_channel_created_at_created_by_id",
        table_name="notification",
    )
