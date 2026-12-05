"""A pre-Alembic database is adopted only when it is exactly the 0001 schema.

If a new migration adds tables or columns without extending LATER_TABLES or
LATER_COLUMNS in app.database, the first test fails.
"""
from typing import Any

import pytest
from alembic import command
from sqlalchemy import Engine, create_engine, inspect, text

from app.database import migrate, migration_config, schema_current


def expect(condition: bool, message: str) -> None:
    if not condition:
        pytest.fail(message)


def legacy_database(tmp_path: Any) -> Engine:
    """The 0001 schema without its Alembic stamp, as a create_all-era database looked."""
    engine = create_engine("sqlite:///" + str(tmp_path / "legacy.sqlite"))
    config = migration_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(text("INSERT INTO users (id,email,name,password_hash,created_at) "
                                "VALUES ('legacy-user','legacy@example.com','Legacy','test-hash',1)"))
    return engine


def test_unstamped_0001_schema_is_adopted_and_upgraded(tmp_path: Any) -> None:
    engine = legacy_database(tmp_path)
    migrate(engine)
    expect(schema_current(engine), "adopted database must reach the current head")
    with engine.connect() as connection:
        expect(connection.scalar(text("SELECT count(*) FROM users")) == 1, "existing rows must survive adoption")
    engine.dispose()


def test_unstamped_0001_schema_with_an_unknown_column_is_refused(tmp_path: Any) -> None:
    engine = legacy_database(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE users ADD COLUMN unexpected TEXT"))
    with pytest.raises(ValueError, match="Legacy schema drift"):
        migrate(engine)
    expect("alembic_version" not in inspect(engine).get_table_names(), "a drifted schema must never be stamped")
    engine.dispose()


def test_unstamped_schema_with_a_later_column_is_refused(tmp_path: Any) -> None:
    engine = legacy_database(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE users ADD COLUMN mfa_secret TEXT"))
    with pytest.raises(ValueError, match="Legacy schema drift"):
        migrate(engine)
    expect("alembic_version" not in inspect(engine).get_table_names(), "a partly migrated schema must not be stamped")
    engine.dispose()


def test_unstamped_schema_missing_a_0001_table_is_refused(tmp_path: Any) -> None:
    engine = legacy_database(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE messages"))
    with pytest.raises(ValueError, match="Legacy schema drift"):
        migrate(engine)
    engine.dispose()
