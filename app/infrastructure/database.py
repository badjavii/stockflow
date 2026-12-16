# ============================================================
"""
@file app/infrastructure/database.py
@author Javier Otero
@brief Infraestructura compartida de SQLAlchemy (Base, Engine y sesiones).

@details Centraliza la Base declarativa común para los módulos del monolito,
         la normalización hacia el driver psycopg 3, la resolución de URL para
         Alembic, la creación de Engine con hide_parameters=True y el gestor
         transaccional en el límite de la operación.

@security Configura hide_parameters=True en el Engine para impedir exposición
          de parámetros SQL (hashes, credenciales o correos) en trazas.

@note No crea conexiones ni instancia motores globales durante la importación.

@see specs/identity/plan.md
@see docs/architecture.md
"""
# ============================================================

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.infrastructure.config import get_database_settings


# ============================================================
# Base declarativa común y helpers de conexión
# ============================================================


class Base(DeclarativeBase):
    """
    @brief Base declarativa común compartida por los modelos ORM de StockFlow.
    """


def normalize_sqlalchemy_database_url(database_url: str) -> str:
    """
    @brief Normaliza una URL PostgreSQL sin driver explícito hacia psycopg 3.

    @param database_url Cadena de conexión PostgreSQL configurada en entorno.

    @return Cadena de conexión compatible con SQLAlchemy 2 y psycopg 3.
    """
    cleaned = database_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    return cleaned


def resolve_alembic_database_url(
    configured_url: str | None,
    *,
    _env_file: str | None = ".env",
) -> str:
    """
    @brief Resuelve la URL de base de datos para Alembic priorizando configuración explícita.

    @details Si configured_url contiene un valor explícito (por ejemplo, fijado
             para pruebas aisladas), lo normaliza y devuelve sin consultar
             DATABASE_URL. En caso contrario, carga únicamente DatabaseSettings
             sin exigir JWT_SECRET_KEY ni credenciales administrativas.

    @param configured_url Opción sqlalchemy.url recibida desde Alembic Config.
    @param _env_file Ruta opcional al archivo .env o None en pruebas unitarias.

    @return URL normalizada para SQLAlchemy y psycopg 3.
    """
    if configured_url and configured_url.strip():
        return normalize_sqlalchemy_database_url(configured_url)
    return normalize_sqlalchemy_database_url(
        get_database_settings(_env_file=_env_file).database_url_value
    )


def create_db_engine(database_url: str, *, echo: bool = False) -> Engine:
    """
    @brief Crea un Engine SQLAlchemy ocultando parámetros SQL en errores y logs.

    @param database_url Cadena de conexión PostgreSQL.
    @param echo Habilita trazado SQL cuando sea True.

    @return Instancia de Engine configurada con pool_pre_ping y hide_parameters=True.
    """
    normalized_url = normalize_sqlalchemy_database_url(database_url)
    return create_engine(
        normalized_url,
        pool_pre_ping=True,
        hide_parameters=True,
        echo=echo,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """
    @brief Construye una factoría de sesiones SQLAlchemy compartida.

    @param engine Motor SQLAlchemy previamente creado.

    @return Factoría sessionmaker sin autocommit ni expiración al confirmar.
    """
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """
    @brief Administra una unidad transaccional completa en el límite operativo.

    @details Confirma la transacción (commit) únicamente antes de salir sin
             errores; ante cualquier excepción ejecuta rollback y cierra la
             sesión en el bloque finally.

    @param session_factory Factoría de sesiones SQLAlchemy.

    @return Generador contextual que expone una Session activa.
    """
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
