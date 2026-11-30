"""One-shot startup job: wait for dependencies, migrate, create the bucket, seed the demo.

docker compose runs this as the `migrate` service before the API and worker start.
In production, run it as a release/pre-deploy command:  python -m scripts.bootstrap
"""

import logging
import time
from collections.abc import Callable
from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.storage import ensure_bucket
from app.db.session import get_sync_engine

logger = logging.getLogger("bootstrap")
BACKEND_DIR = Path(__file__).resolve().parent.parent
DOCCHAT_TABLES = {"users", "collections", "documents", "chunks"}


def retry(step: str, fn: Callable[[], None], attempts: int = 30, delay: float = 2.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            fn()
            logger.info("%s: ok", step)
            return
        except Exception as exc:
            if attempt == attempts or _is_refused(exc):
                raise
            logger.warning("%s: not ready (%s), retry %d/%d", step, exc, attempt, attempts)
            time.sleep(delay)


def _is_refused(exc: Exception) -> bool:
    """Storage said 'not allowed' (wrong key, or the provider's daily cap is used up).
    Retrying can't fix that and each retry is another billed request, so stop at once."""
    from botocore.exceptions import ClientError

    if not isinstance(exc, ClientError):
        return False
    status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    if status_code in (401, 403):
        logger.error(
            "Storage refused access (%s). Check the S3_* keys and bucket name, and on "
            "Backblaze B2 check 'Caps & Alerts' for an exceeded daily transaction cap.",
            status_code,
        )
        return True
    return False


def _ping_database() -> None:
    with get_sync_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def _alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def _repair_version_table() -> None:
    """If the tables exist but Alembic's bookkeeping table is missing or empty, record
    which migrations are already applied instead of re-running them (which would fail
    with 'relation "users" already exists' and stop the server from starting)."""
    with get_sync_engine().connect() as connection:
        tables = set(inspect(connection).get_table_names())
        if not tables >= DOCCHAT_TABLES:
            return  # not (all) DocChat's tables: let the migrations decide
        user_columns = {c["name"] for c in inspect(connection).get_columns("users")}
        if "hashed_password" not in user_columns:
            raise RuntimeError(
                "The database has a 'users' table that isn't DocChat's (another app uses "
                "this database). Give DocChat its own database in DATABASE_URL."
            )
        if (
            "alembic_version" in tables
            and connection.execute(text("SELECT count(*) FROM alembic_version")).scalar()
        ):
            return  # bookkeeping is fine
    applied = "0002" if "token_version" in user_columns else "0001"
    logger.warning("Alembic version table missing: marking migrations up to %s as done", applied)
    command.stamp(_alembic_config(), applied, purge=True)


def _migrate() -> None:
    command.upgrade(_alembic_config(), "head")


def main() -> None:
    configure_logging(get_settings().log_level)
    retry("database", _ping_database)
    retry("migration bookkeeping", _repair_version_table, attempts=1)
    retry("migrations", _migrate, attempts=1)
    retry("storage bucket", ensure_bucket)
    if get_settings().seed_demo_on_bootstrap:
        from scripts.seed_demo import seed

        retry("demo seed", seed, attempts=2)
    logger.info("Bootstrap complete")


if __name__ == "__main__":
    main()
