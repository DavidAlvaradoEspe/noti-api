"""add unicode user keys

Revision ID: 671a3c92fa93
Revises: 3b3b76b69d3e
Create Date: 2026-12-01 15:28:18.676457

"""

from collections.abc import Sequence
from unicodedata import normalize

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "671a3c92fa93"
down_revision: str | Sequence[str] | None = "3b3b76b69d3e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _identifier_key(value: str) -> str:
    canonical = normalize("NFC", value)
    return normalize("NFC", canonical.casefold())


def upgrade() -> None:
    connection = op.get_bind()
    users = (
        connection.execute(sa.text('SELECT id, username, email FROM "user"'))
        .mappings()
        .all()
    )

    username_keys: set[str] = set()
    email_keys: set[str] = set()
    prepared = []

    for user in users:
        username_key = _identifier_key(user["username"])
        email_key = _identifier_key(user["email"])

        if username_key in username_keys:
            raise ValueError("Existen usernames equivalentes con normalización Unicode")

        if email_key in email_keys:
            raise ValueError("Existen emails equivalentes con normalización Unicode")

        username_keys.add(username_key)
        email_keys.add(email_key)

        prepared.append(
            {
                "id": user["id"],
                "username_key": username_key,
                "email_key": email_key,
            }
        )

    op.add_column("user", sa.Column("username_key", sa.String(), nullable=True))
    op.add_column("user", sa.Column("email_key", sa.String(), nullable=True))

    if prepared:
        connection.execute(
            sa.text(
                'UPDATE "user" SET username_key = :username_key, '
                "email_key = :email_key WHERE id = :id"
            ),
            prepared,
        )

    with op.batch_alter_table("user") as batch_op:
        batch_op.alter_column(
            "username_key",
            existing_type=sa.String(),
            nullable=False,
        )
        batch_op.alter_column(
            "email_key",
            existing_type=sa.String(),
            nullable=False,
        )
        batch_op.create_unique_constraint("uq_user_username_key", ["username_key"])
        batch_op.create_unique_constraint("uq_user_email_key", ["email_key"])


def downgrade() -> None:
    with op.batch_alter_table("user") as batch_op:
        batch_op.drop_constraint("uq_user_email_key", type_="unique")
        batch_op.drop_constraint("uq_user_username_key", type_="unique")
        batch_op.drop_column("email_key")
        batch_op.drop_column("username_key")
