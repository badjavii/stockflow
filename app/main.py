"""Punto de entrada HTTP de StockFlow."""

from fastapi import FastAPI

from app.inventory.adapters.inbound.http.router import router as products_router

from app.orders.adapters.inbound.http.router import items_router

app = FastAPI(title="StockFlow")
app.include_router(products_router)
app.include_router(items_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Comprueba que el proceso HTTP responde; no comprueba la base de datos."""
    return {"status": "ok"}
