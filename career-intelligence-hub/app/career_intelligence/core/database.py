
from pathlib import Path

from sqlalchemy import URL, create_engine, event, make_url
from sqlalchemy.engine import Engine

from career_intelligence.core.base import Base
from career_intelligence.core.config import PROJECT_ROOT, settings


def prepare_database_url(database_url: str) -> URL:
    """Prepare the database URL and resolve SQLite paths."""

    url = make_url(database_url)

    if url.get_backend_name() == "sqlite":
        database_path = url.database

        if database_path and database_path != ":memory:":
            path = Path(database_path)

            if not path.is_absolute():
                path = PROJECT_ROOT / path

            path = path.resolve()
            path.parent.mkdir(parents=True, exist_ok=True)

            url = url.set(database=str(path))

    return url


DATABASE_URL = prepare_database_url(settings.database_url)

engine_options = {
    "echo": settings.debug,
}

if DATABASE_URL.get_backend_name() == "sqlite":
    engine_options["connect_args"] = {
        "check_same_thread": False
    }

engine = create_engine(
    DATABASE_URL,
    **engine_options,
)


if DATABASE_URL.get_backend_name() == "sqlite":

    @event.listens_for(Engine, "connect")
    def enable_sqlite_foreign_keys(
        dbapi_connection,
        connection_record,
    ):
        """Enable SQLite foreign key enforcement."""

        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
