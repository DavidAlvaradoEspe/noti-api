"""drop unique constraint on users phone_number

Revision ID: 8bdca797d8de
Revises: a62cca7bf70c
Create Date: 2026-12-03 15:37:10.541963

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8bdca797d8de"
down_revision: str | Sequence[str] | None = "a62cca7bf70c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint("users_phone_number_uniq", "users", type_="unique")


def downgrade() -> None:
    """Downgrade schema."""
    op.create_unique_constraint(
        "users_phone_number_uniq",
        "users",
        ["phone_number"],
    )
