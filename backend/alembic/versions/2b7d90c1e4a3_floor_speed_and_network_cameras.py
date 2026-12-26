"""floor, speed and network cameras

Revision ID: 2b7d90c1e4a3
Revises: 115214a58784
"""

import sqlalchemy as sa

from alembic import op

revision = "2b7d90c1e4a3"
down_revision = "115214a58784"
branch_labels = None
depends_on = None

KINDS = "'no_helmet', 'no_vest', 'near_forklift', 'no_entry'"
SOURCES = "'live', 'video', 'photo'"


def change_values(table: str, column: str, values: str) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, f"{column} IN ({values})")


def upgrade() -> None:
    op.add_column("cameras", sa.Column("speed", sa.Double(), nullable=False, server_default="0"))
    op.add_column("cameras", sa.Column("floor", sa.JSON(), nullable=True))
    op.add_column("cameras", sa.Column("address", sa.String(length=300), nullable=True))
    op.alter_column("checks", "user_id", existing_type=sa.Uuid(), nullable=True)
    change_values("checks", "source", f"{SOURCES}, 'stream'")
    change_values("incidents", "kind", f"{KINDS}, 'too_fast'")


def downgrade() -> None:
    op.execute("DELETE FROM incidents WHERE kind = 'too_fast'")
    op.execute("DELETE FROM checks WHERE source = 'stream'")
    change_values("incidents", "kind", KINDS)
    change_values("checks", "source", SOURCES)
    op.alter_column("checks", "user_id", existing_type=sa.Uuid(), nullable=False)
    for column in ("address", "floor", "speed"):
        op.drop_column("cameras", column)
