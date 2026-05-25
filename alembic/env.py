from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.config import get_settings
from app.db.base import Base  # noqa: F401  imports models for metadata

config = context.config

# Inject the runtime DB URL from app settings so we honour .env.
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(object_, name, type_, reflected, compare_to):
    """Whitelist autogenerate to tables/indexes we actually declare.

    The PostGIS image enables ``postgis_tiger_geocoder`` which dumps ~30
    Tiger lookup tables into the public schema. Without this filter,
    Alembic would try to drop them on every autogenerate run.
    """
    managed_tables = set(target_metadata.tables.keys())

    if type_ == "table":
        # If reflected (i.e. exists in DB but not in our metadata), skip it.
        return not (reflected and name not in managed_tables)

    if type_ in {"index", "unique_constraint", "foreign_key_constraint", "column"}:
        table = getattr(object_, "table", None)
        table_name = getattr(table, "name", None)
        if table_name is not None and table_name not in managed_tables:
            return False

    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
