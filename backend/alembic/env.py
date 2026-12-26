from alembic import context
from app.db.models import Base, UtcDateTime
from app.db.session import get_engine


def render_item(kind, item, context):
    """Migrations must not import the application, so write the plain MySQL type."""
    if kind == "type" and isinstance(item, UtcDateTime):
        context.imports.add("from sqlalchemy.dialects import mysql")
        return "mysql.DATETIME(fsp=6)"
    return False


def run_migrations() -> None:
    with get_engine().connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            compare_type=True,
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported; set DATABASE_URL.")
run_migrations()
