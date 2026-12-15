"""Punto de entrada HTTP de StockFlow."""

from fastapi import FastAPI

app = FastAPI(title="StockFlow")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Comprueba que el proceso HTTP responde; no comprueba la base de datos."""
    return {"status": "ok"}
