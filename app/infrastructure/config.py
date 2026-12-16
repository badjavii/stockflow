# ============================================================
"""
@file app/infrastructure/config.py
@author Javier Otero
@brief Configuración centralizada de StockFlow mediante variables de entorno.

@details Separa DatabaseSettings (para herramientas de migración como Alembic)
         de Settings completo (aplicación y seguridad JWT), validando
         estructuralmente DATABASE_URL mediante SQLAlchemy sin abrir conexión
         durante la importación ni la validación.

@security Protege DATABASE_URL, JWT_SECRET_KEY y ADMIN_PASSWORD mediante
          SecretStr y hide_input_in_errors=True para impedir su exposición
          en repr(), str() o errores de validación.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


# ============================================================
# Constantes de configuración de seguridad
# ============================================================

## @brief Longitud mínima exigida en bytes para JWT_SECRET_KEY.
MIN_JWT_SECRET_BYTES = 32

## @brief Algoritmo JWT único admitido en StockFlow (RT-03).
REQUIRED_JWT_ALGORITHM = "HS256"

## @brief Duración predeterminada de tokens de acceso, en minutos.
DEFAULT_JWT_EXPIRE_MINUTES = 60

## @brief Esquemas y drivers PostgreSQL soportados en configuración, SQLAlchemy y wait_for_db.
SUPPORTED_POSTGRES_DRIVERS = frozenset(
    {
        "postgres",
        "postgresql",
        "postgresql+psycopg",
        "postgresql+psycopg2",
    }
)


# ============================================================
# Modelos de configuración y fábricas bajo demanda
# ============================================================


class DatabaseSettings(BaseSettings):
    """
    @brief Configuración mínima de conexión a PostgreSQL para migraciones y BD.

    @details Permite ejecutar Alembic utilizando únicamente DATABASE_URL sin
             exigir JWT_SECRET_KEY ni credenciales administrativas.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    DATABASE_URL: SecretStr

    @field_validator("DATABASE_URL")
    @classmethod
    def _validate_database_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw:
            raise ValueError("DATABASE_URL debe ser una URL válida de PostgreSQL.")
        try:
            parsed = make_url(raw)
        except (ArgumentError, ValueError) as exc:
            raise ValueError("DATABASE_URL debe ser una URL válida de PostgreSQL.") from exc

        if (
            parsed.get_backend_name() not in ("postgres", "postgresql")
            or parsed.drivername not in SUPPORTED_POSTGRES_DRIVERS
            or not parsed.host
            or not parsed.database
        ):
            raise ValueError(
                "DATABASE_URL debe usar un driver PostgreSQL soportado con host y base de datos."
            )
        return SecretStr(raw)

    @property
    def database_url_value(self) -> str:
        """
        @brief Devuelve la cadena DATABASE_URL desencapsulada para uso interno.

        @return URL de conexión PostgreSQL.
        """
        return self.DATABASE_URL.get_secret_value()


class Settings(DatabaseSettings):
    """
    @brief Configuración completa de infraestructura y seguridad desde entorno.

    @details Extiende DatabaseSettings incorporando los parámetros JWT y las
             variables opcionales del bootstrap administrativo.
    """

    JWT_SECRET_KEY: SecretStr
    JWT_ALGORITHM: str = REQUIRED_JWT_ALGORITHM
    JWT_EXPIRE_MINUTES: int = DEFAULT_JWT_EXPIRE_MINUTES
    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: SecretStr | None = None

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _validate_jwt_secret_key(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            raise ValueError("JWT_SECRET_KEY debe tener al menos 32 bytes de longitud.")
        return value

    @field_validator("JWT_ALGORITHM")
    @classmethod
    def _validate_jwt_algorithm(cls, value: str) -> str:
        if value != REQUIRED_JWT_ALGORITHM:
            raise ValueError("JWT_ALGORITHM debe ser HS256.")
        return value

    @field_validator("JWT_EXPIRE_MINUTES")
    @classmethod
    def _validate_jwt_expire_minutes(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("JWT_EXPIRE_MINUTES debe ser mayor que cero.")
        return value

    @property
    def jwt_secret_key_value(self) -> str:
        """
        @brief Devuelve la clave JWT desencapsulada para firma/verificación interna.

        @return Clave secreta JWT en texto plano para uso criptográfico interno.
        """
        return self.JWT_SECRET_KEY.get_secret_value()

    @property
    def admin_password_value(self) -> str | None:
        """
        @brief Devuelve ADMIN_PASSWORD desencapsulada cuando esté configurada.

        @return Contraseña administrativa configurada o None.
        """
        if self.ADMIN_PASSWORD is None:
            return None
        return self.ADMIN_PASSWORD.get_secret_value()


def get_database_settings(*, _env_file: str | None = ".env") -> DatabaseSettings:
    """
    @brief Construye DatabaseSettings bajo demanda sin exigir secretos JWT ni ADMIN.

    @param _env_file Ruta opcional al archivo .env o None para ignorarlo en pruebas.

    @return Instancia validada de DatabaseSettings.
    """
    return DatabaseSettings(_env_file=_env_file)


def get_settings(*, _env_file: str | None = ".env") -> Settings:
    """
    @brief Construye y valida Settings completo bajo demanda sin efectos al importar.

    @param _env_file Ruta opcional al archivo .env o None para ignorarlo en pruebas.

    @return Instancia validada de Settings.
    """
    return Settings(_env_file=_env_file)
