"""Database connections and explicit, frozen, additive Alembic migrations."""
from pathlib import Path
from typing import Any

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from .models import Base
from .outbox import install_outbox
from .settings import Settings


def make_engine(settings: Settings, *, migration: bool = False) -> Engine:
    install_outbox()  # every process that opens the database emits live-update events
    configured = settings.migration_database_url if migration and settings.migration_database_url else settings.database_url
    url = configured.get_secret_value()
    if url.startswith("sqlite"):
        connection_args = {"check_same_thread": False, "timeout": settings.sqlite_timeout}
        if url in {"sqlite://", "sqlite:///:memory:"}:
            engine = create_engine(url, connect_args=connection_args, poolclass=StaticPool, hide_parameters=True)
        else:
            engine = create_engine(url, connect_args=connection_args, hide_parameters=True)

        @event.listens_for(engine, "connect")
        def foreign_keys(connection: object, _: object) -> None:
            connection.cursor().execute("PRAGMA foreign_keys=ON")  # type: ignore[attr-defined]

        return engine
    engine = create_engine(url, hide_parameters=True, pool_pre_ping=True, pool_size=settings.database_pool_size,
                           max_overflow=settings.database_max_overflow,
                           pool_timeout=settings.database_pool_timeout)
    if not migration:
        @event.listens_for(engine, "connect")
        def restricted_role(connection: object, _: object) -> None:
            cursor = connection.cursor()  # type: ignore[attr-defined]
            try:
                cursor.execute("""SELECT rolsuper OR rolbypassrls
                    OR has_schema_privilege(current_user, current_schema(), 'CREATE')
                    OR EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                               WHERE n.nspname=current_schema()
                                 AND pg_has_role(current_user, c.relowner, 'MEMBER'))
                    FROM pg_roles r WHERE rolname=current_user""")
                row = cursor.fetchone()
                if not row or row[0]:
                    raise ValueError("Database runtime role must not own schema/tables or bypass row security")
            finally:
                cursor.close()
                connection.rollback()  # type: ignore[attr-defined]
    return engine


# Row-level security context (migration 0004). PostgreSQL policies read these
# transaction-local settings; other dialects ignore them. They guard against a
# missed application authorization check, not against SQL injection: the runtime
# role can set them, so parameter binding remains the injection defense.
TENANT_USER_SETTING = "synq.user_id"
TENANT_SCOPE_SETTING = "synq.scope"
SYSTEM_SCOPE = "system"


def _apply_tenant(connection: Connection, info: dict[str, Any]) -> None:
    if connection.dialect.name != "postgresql" or not ({"synq_user", "synq_system"} & info.keys()):
        return
    connection.execute(text("SELECT set_config(:user_key, :user, true), set_config(:scope_key, :scope, true)"),
                       {"user_key": TENANT_USER_SETTING, "user": info.get("synq_user") or "",
                        "scope_key": TENANT_SCOPE_SETTING,
                        "scope": SYSTEM_SCOPE if info.get("synq_system") else ""})


@event.listens_for(Session, "after_begin")
def _restore_tenant(session: Session, _transaction: object, connection: Connection) -> None:
    """Re-apply the bound context at the start of every transaction, including after commits."""
    _apply_tenant(connection, session.info)


def bind_tenant(db: Session, *, user_id: str | None = None, system: bool = False) -> None:
    """Scope this session's reads and writes to one user's workspaces, or to system work."""
    db.info["synq_user"], db.info["synq_system"] = user_id, system
    _apply_tenant(db.connection(), db.info)


def system_session(engine: Engine, **kwargs: Any) -> Session:
    """A session for the worker and operator tools, which act across workspaces."""
    session = Session(engine, **kwargs)
    session.info["synq_system"] = True
    return session


def migration_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    return config


# What every migration after 0001 adds. A pre-Alembic database is adopted only when
# it differs from the current models by exactly these additions; extend this list
# with each new migration's tables and columns.
LATER_TABLES = frozenset({"repository_grants", "workspace_execution", "knowledge_sources", "mfa_recovery_codes",
                          "workspace_events", "rooms", "room_members", "mentions", "stored_files",
                          "github_deliveries", "erasures", "schedules"})
LATER_COLUMNS = {
    "users": frozenset({"mfa_secret", "mfa_enabled_at", "mfa_last_step", "mfa_failures"}),
    "login_sessions": frozenset({"pending_user_id", "created_at", "client"}),
    "messages": frozenset({"room_id", "parent_id"}),
    "release_intents": frozenset({"external_status", "external_updated_at"}),
}


def _later_addition(diff: object) -> bool:
    if not isinstance(diff, tuple):
        return False
    kind = diff[0]
    if kind == "add_table":
        return diff[1].name in LATER_TABLES
    if kind == "add_column":
        return diff[3].name in LATER_COLUMNS.get(diff[2], frozenset())
    if kind in {"add_fk", "add_index"}:
        table = diff[1].table if kind == "add_index" else diff[1].parent
        columns = {column.name for column in diff[1].columns}
        return table.name in LATER_TABLES or columns <= LATER_COLUMNS.get(table.name, frozenset())
    return False


def is_legacy_baseline(connection: Connection) -> bool:
    """True only for the pre-Alembic 0001 schema: current models minus later additions."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    if tables != set(Base.metadata.tables) - LATER_TABLES:
        return False
    # A later column that already exists produces no diff below, so check it directly:
    # a partly migrated, unstamped schema must never be adopted as 0001.
    for table, columns in LATER_COLUMNS.items():
        if columns & {column["name"] for column in inspector.get_columns(table)}:
            return False
    return all(_later_addition(diff) for diff in compare_metadata(MigrationContext.configure(connection), Base.metadata))


def migrate(engine: Engine) -> None:
    config = migration_config()
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":
            # One protocol-wide migration lock; arbitrary runtime jobs cannot migrate.
            connection.execute(text("SELECT pg_advisory_xact_lock(1936220770)"))
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if tables and "alembic_version" not in tables:
            # Adopt only the verified legacy baseline. Never stamp an arbitrary or
            # partially created schema as migrated; type/index/FK drift also blocks.
            if not is_legacy_baseline(connection):
                raise ValueError("Legacy schema drift requires explicit reconciliation before migration")
            command.stamp(config, "0001")
        command.upgrade(config, "head")
        if compare_metadata(MigrationContext.configure(connection), Base.metadata):
            raise ValueError("Migrated schema differs from the current application contract")


def schema_current(bind: Engine | Connection) -> bool:
    if isinstance(bind, Engine):
        with bind.connect() as connection:
            current = MigrationContext.configure(connection).get_current_heads()
    else:
        current = MigrationContext.configure(bind).get_current_heads()
    return set(current) == set(ScriptDirectory.from_config(migration_config()).get_heads())


if __name__ == "__main__":
    from .settings import get_settings

    engine = make_engine(get_settings(), migration=True)
    try:
        migrate(engine)
    finally:
        engine.dispose()
