"""Bootstrap repairs a database whose Alembic bookkeeping table went missing."""

from sqlalchemy import text

from app.db.session import get_sync_engine
from scripts.bootstrap import _migrate, _repair_version_table


def _version() -> str | None:
    with get_sync_engine().connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_missing_version_table_is_restored_instead_of_recreating_tables() -> None:
    with get_sync_engine().begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))

    _repair_version_table()
    assert _version() == "0002"
    _migrate()  # would fail with 'relation "users" already exists' without the repair
    assert _version() == "0002"


def test_healthy_database_is_left_alone() -> None:
    _repair_version_table()
    assert _version() == "0002"
