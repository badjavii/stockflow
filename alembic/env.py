# ============================================================
"""
@file alembic/env.py
@author Javier Otero
@brief Entorno único de migraciones Alembic para StockFlow.

@details Obtiene la URL de conexión desde DATABASE_URL y unifica los
         metadatos de la Base compartida (Identity) y de OrdersBase mientras
         se completa la unificación definitiva de modelos ORM de Orders.

@see specs/identity/plan.md
@see docs/architecture.md
"""
# ============================================================

from logging.config import fileConfig
import os
import sys

from alembic import context
from sqlalchemy import MetaData, engine_from_config, pool

# Asegura que el paquete raíz app/ esté disponible en sys.path.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.identity.adapters.outbound.persistence.models import UserModel  # noqa: F401
from app.infrastructure.database import Base as SharedBase
from app.infrastructure.database import resolve_alembic_database_url
from app.orders.adapters.outbound.persistence.models import Base as OrdersBase

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Combina los metadatos de la Base común y de Orders sin perder tablas ni FKs.
target_metadata = MetaData()
for table in SharedBase.metadata.tables.values():
    table.to_metadata(target_metadata)
for table in OrdersBase.metadata.tables.values():
    if table.name not in target_metadata.tables:
        table.to_metadata(target_metadata)


def _resolve_database_url() -> str:
    """Resuelve la URL de Alembic priorizando sqlalchemy.url explícita sobre DATABASE_URL."""
    return resolve_alembic_database_url(config.get_main_option("sqlalchemy.url"))


def run_migrations_offline() -> None:
    """
    @brief Ejecuta migraciones en modo offline usando DATABASE_URL.
    """
    url = _resolve_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    @brief Ejecuta migraciones en modo online contra PostgreSQL.
    """
    section = dict(config.get_section(config.config_ini_section, {}))
    section["sqlalchemy.url"] = _resolve_database_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
