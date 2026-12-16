# ============================================================
"""
@file app/inventory/adapters/inbound/http/router.py
@author Gustavo Morales
@brief Adaptador HTTP del catálogo.
@details Identity acredita al actor antes de acceder a PostgreSQL.
@see specs/inventory/RN-08/spec.md
"""
# ============================================================

import os
from collections.abc import Callable, Iterator
from functools import lru_cache
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.inventory.adapters.outbound.persistence.repository import SqlAlchemyProductRepository
from app.inventory.application.use_cases import (
    CreateProductUseCase, GetProductUseCase, ListProductsUseCase, VerifiedActor,
)
from app.inventory.domain.exceptions import ProductNotFoundError

from .schemas import ProductInput, ProductResponse

## @brief Rutas autenticadas de catálogo.
router = APIRouter(prefix="/products", tags=["products"])
## @brief Extracción de credenciales OAuth2 sin interpretar el JWT.
bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")
## @brief Identity devuelve una identidad verificada o None ante credenciales inválidas.
Verifier = Callable[[str], VerifiedActor | None]


# ============================================================
def get_verifier() -> Verifier:
    """
    @brief Punto de inyección del verificador de Identity.
    @security Sin proveedor configurado se rechaza cualquier token.
    @return Verificador que deniega el acceso por defecto.
    """
    return lambda token: None


def current_actor(
    token: str = Depends(bearer), verify: Verifier = Depends(get_verifier)
) -> VerifiedActor:
    """
    @brief Exige una identidad válida antes de abrir la sesión.
    @param token Credencial Bearer.
    @param verify Verificador inyectado.
    @return Actor acreditado por Identity.
    @exception HTTPException Credencial ausente, inválida o expirada.
    """
    actor = verify(token)
    if actor is None or actor.role not in ("ADMIN", "CUSTOMER") or not isinstance(actor.user_id, UUID):
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    return actor


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """@brief Comparte el motor entre solicitudes autenticadas."""
    return create_engine(os.environ["DATABASE_URL"])


def get_repository() -> Iterator[SqlAlchemyProductRepository]:
    """
    @brief Proporciona un repositorio de catálogo por solicitud.
    @details La transacción finaliza antes de entregar la respuesta.
    @return Repositorio asociado a la sesión activa.
    """
    with Session(get_engine()) as session, session.begin():
        yield SqlAlchemyProductRepository(session)


# ============================================================
@router.post("", status_code=201, response_model=ProductResponse)
def create_product(
    data: ProductInput,
    actor: VerifiedActor = Depends(current_actor),
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Registra un producto para ADMIN.
    @param data Campos validados del catálogo.
    @param actor Identidad acreditada.
    @param repo Repositorio de la solicitud.
    @return Producto registrado.
    @exception HTTPException El perfil no autoriza el alta.
    """
    try:
        return CreateProductUseCase(repo).execute(actor, **data.model_dump())
    except PermissionError as error:
        raise HTTPException(403, "Product creation forbidden") from error


@router.get("", response_model=list[ProductResponse])
def list_products(
    actor: VerifiedActor = Depends(current_actor),
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Lista productos con saldo exacto.
    @param actor Identidad acreditada.
    @param repo Repositorio de la solicitud.
    @return Catálogo completo.
    """
    return ListProductsUseCase(repo).execute(actor)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    actor: VerifiedActor = Depends(current_actor),
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Obtiene un producto del catálogo.
    @param product_id UUID de la ruta.
    @param actor Identidad acreditada.
    @param repo Repositorio de la solicitud.
    @return Detalle del producto.
    @exception HTTPException El producto no existe.
    """
    try:
        return GetProductUseCase(repo).execute(actor, product_id)
    except ProductNotFoundError as error:
        raise HTTPException(404, "Product not found") from error
