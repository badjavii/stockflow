# ============================================================
"""
@file app/main.py
@author Javier Otero
@brief Punto de entrada HTTP centralizado de StockFlow.

@details Construye la aplicación FastAPI, conserva el endpoint /health,
         registra los manejadores globales de errores sanitizados y compone
         los enrutadores de Identity, Inventory y escrituras autenticadas de
         Orders, liberando el Engine SQLAlchemy compartido durante el cierre.

@note Las rutas de Orders basadas en identidades fijas o repositorios simulados
      no se publican aquí hasta completar su integración funcional posterior.

@see specs/identity/plan.md
@see docs/architecture.md
"""
# ============================================================

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import threading

from fastapi import FastAPI

from app.identity.adapters.inbound.error_handlers import register_identity_error_handlers
from app.identity.adapters.inbound.router import router as identity_router
from app.inventory.adapters.inbound.http.router import router as products_router
from app.orders.adapters.inbound.http.router import items_router


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Gestiona sincronización de estado perezoso y liberación limpia del Engine."""
    application.state._state_lock = threading.Lock()
    try:
        yield
    finally:
        engine = getattr(application.state, "db_engine", None)
        owns_engine = getattr(application.state, "_owns_db_engine", False)
        if engine is not None and owns_engine:
            engine.dispose()


def create_app() -> FastAPI:
    """
    @brief Crea y configura una instancia FastAPI unificada de StockFlow.

    @return Instancia FastAPI con /health, manejadores sanitizados y routers activos.
    """
    application = FastAPI(title="StockFlow", lifespan=_lifespan)
    register_identity_error_handlers(application)

    @application.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        """Comprueba que el proceso HTTP responde; no comprueba la base de datos."""
        return {"status": "ok"}

    application.include_router(identity_router)
    application.include_router(products_router)
    application.include_router(items_router)
    return application


app = create_app()
