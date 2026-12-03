"""rename user table align constraints and widen notification columns

Revision ID: 5f2422d3d16e
Revises: c48f62a0917d
Create Date: 2026-12-03 00:32:48.056116

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5f2422d3d16e"
down_revision: str | Sequence[str] | None = "c48f62a0917d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TARGET_UNIQUE_CONSTRAINTS: dict[tuple[str, ...], str] = {
    ("username_key",): "users_username_key_uniq",
    ("email_key",): "users_email_key_uniq",
    ("phone_number",): "users_phone_number_uniq",
}

_DOWNGRADE_CONSTRAINT_RENAMES: tuple[tuple[str, str], ...] = (
    ("users_phone_number_uniq", "user_phone_number_key"),
    ("users_email_key_uniq", "uq_user_email_key"),
    ("users_username_key_uniq", "uq_user_username_key"),
    ("users_pkey", "user_pkey"),
)


def upgrade() -> None:
    """Rename user table to users, align constraint names, and widen columns."""
    op.rename_table("user", "users")

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    quote = bind.dialect.identifier_preparer.quote

    pk_name = inspector.get_pk_constraint("users").get("name")
    if pk_name and pk_name != "users_pkey":
        op.execute(
            f"ALTER TABLE users RENAME CONSTRAINT {quote(pk_name)} TO {quote('users_pkey')}"
        )

    for constraint in inspector.get_unique_constraints("users"):
        current_name = constraint.get("name")
        column_names = tuple(constraint.get("column_names") or ())
        target_name = _TARGET_UNIQUE_CONSTRAINTS.get(column_names)
        if current_name and target_name and current_name != target_name:
            op.execute(
                f"ALTER TABLE users RENAME CONSTRAINT {quote(current_name)} TO {quote(target_name)}"
            )

    op.alter_column(
        "notification",
        "content",
        existing_type=sa.String(500),
        type_=sa.String(1000),
        existing_nullable=False,
    )
    op.alter_column(
        "notification",
        "channel",
        existing_type=sa.String(5),
        type_=sa.String(32),
        existing_nullable=False,
    )
    op.alter_column(
        "notification_delivery",
        "destination",
        existing_type=sa.String(100),
        type_=sa.String(512),
        existing_nullable=False,
    )
    op.alter_column(
        "notification_delivery",
        "delivery_status",
        existing_type=sa.String(7),
        type_=sa.String(32),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Revert notification column widths, constraint names, and users table name."""
    op.alter_column(
        "notification_delivery",
        "delivery_status",
        existing_type=sa.String(32),
        type_=sa.String(7),
        existing_nullable=False,
    )
    op.alter_column(
        "notification_delivery",
        "destination",
        existing_type=sa.String(512),
        type_=sa.String(100),
        existing_nullable=False,
    )
    op.alter_column(
        "notification",
        "channel",
        existing_type=sa.String(32),
        type_=sa.String(5),
        existing_nullable=False,
    )
    op.alter_column(
        "notification",
        "content",
        existing_type=sa.String(1000),
        type_=sa.String(500),
        existing_nullable=False,
    )

    quote = op.get_bind().dialect.identifier_preparer.quote
    for current_name, old_name in _DOWNGRADE_CONSTRAINT_RENAMES:
        op.execute(
            f"ALTER TABLE users RENAME CONSTRAINT {quote(current_name)} TO {quote(old_name)}"
        )

    op.rename_table("users", "user")
