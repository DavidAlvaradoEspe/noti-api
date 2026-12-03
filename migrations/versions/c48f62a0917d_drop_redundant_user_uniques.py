"""Drop display-value uniqueness; normalized keys enforce user identity."""

import sqlalchemy as sa
from alembic import op

revision = "c48f62a0917d"
down_revision = "671a3c92fa93"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        # SQLite's original UNIQUE constraints were unnamed. Give reflected
        # constraints predictable names so batch mode can remove just these two.
        with op.batch_alter_table(
            "user",
            naming_convention={"uq": "uq_%(table_name)s_%(column_0_name)s"},
        ) as batch_op:
            batch_op.drop_constraint("uq_user_username", type_="unique")
            batch_op.drop_constraint("uq_user_email", type_="unique")
        return

    inspector = sa.inspect(bind)
    target_columns = {("username",), ("email",)}
    for constraint in inspector.get_unique_constraints("user"):
        name = constraint.get("name")
        column_names = tuple(constraint.get("column_names") or ())
        if name is not None and column_names in target_columns:
            op.drop_constraint(name, "user", type_="unique")


def downgrade() -> None:
    with op.batch_alter_table("user") as batch_op:
        batch_op.create_unique_constraint("uq_user_username", ["username"])
        batch_op.create_unique_constraint("uq_user_email", ["email"])
