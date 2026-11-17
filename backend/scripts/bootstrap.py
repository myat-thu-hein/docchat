"""One-shot startup job: wait for dependencies, migrate, create the bucket, seed the demo.

docker compose runs this as the `migrate` service before the API and worker start.
In production, run it as a release/pre-deploy command:  python -m scripts.bootstrap
"""

import logging
import time
from collections.abc import Callable
from pathlib import Path

from alembic.config import Config
from sqlalchemy import text

from alembic import command
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.storage import ensure_bucket
from app.db.session import get_sync_engine

logger = logging.getLogger("bootstrap")
BACKEND_DIR = Path(__file__).resolve().parent.parent


def retry(step: str, fn: Callable[[], None], attempts: int = 30, delay: float = 2.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            fn()
            logger.info("%s: ok", step)
            return
        except Exception as exc:
            if attempt == attempts:
                raise
            logger.warning("%s: not ready (%s), retry %d/%d", step, exc, attempt, attempts)
            time.sleep(delay)


def _ping_database() -> None:
    with get_sync_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def _migrate() -> None:
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


def main() -> None:
    configure_logging(get_settings().log_level)
    retry("database", _ping_database)
    retry("migrations", _migrate, attempts=1)
    retry("storage bucket", ensure_bucket)
    if get_settings().seed_demo_on_bootstrap:
        from scripts.seed_demo import seed

        retry("demo seed", seed, attempts=2)
    logger.info("Bootstrap complete")


if __name__ == "__main__":
    main()
