# ============================================================
"""
@file app/inventory/adapters/inbound/http/router.py
@author Gustavo Morales, Javier Otero
@brief Adaptador HTTP del catálogo integrado con Identity e infraestructura compartida.
@details Valida identidad vigente y perfil mediante las dependencias reales de
         Identity y opera sobre sesiones transaccionales de la factoría común.
@see specs/inventory/RN-08/spec.md
@see specs/integration/spec.md
@see specs/integration/plan.md
"""
# ============================================================

from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.inbound.dependencies import (
    get_current_user,
    get_session_factory,
    require_admin,
)
from app.identity.domain.models import AuthenticatedUser
from app.infrastructure.database import session_scope
from app.inventory.adapters.outbound.persistence.repository import SqlAlchemyProductRepository
from app.inventory.application.use_cases import (
    CreateProductUseCase,
    GetProductUseCase,
    ListProductsUseCase,
)
from app.inventory.domain.exceptions import ProductNotFoundError

from .schemas import ProductInput, ProductResponse

## @brief Rutas autenticadas de catálogo.
router = APIRouter(prefix="/products", tags=["products"])


# ============================================================
def get_repository(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[SqlAlchemyProductRepository]:
    """
    @brief Proporciona un repositorio de catálogo por solicitud sobre la sesión compartida.
    @details La transacción finaliza vía session_scope antes de entregar la respuesta.
    @param session_factory Factoría compartida de sesiones SQLAlchemy.
    @return Repositorio asociado a la sesión activa.
    """
    with session_scope(session_factory) as session:
        yield SqlAlchemyProductRepository(session)


# ============================================================
@router.post("", status_code=201, response_model=ProductResponse)
def create_product(
    data: ProductInput,
    actor: Annotated[AuthenticatedUser, Depends(require_admin)],
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Registra un producto exclusivamente para ADMIN autenticado y vigente.
    @param data Campos validados del catálogo.
    @param actor Identidad administrativa acreditada por require_admin.
    @param repo Repositorio transaccional de la solicitud.
    @return Producto registrado.
    @exception HTTPException El perfil no autoriza el alta.
    """
    try:
        return CreateProductUseCase(repo).execute(actor, **data.model_dump())
    except PermissionError as error:
        raise HTTPException(403, "Product creation forbidden") from error


@router.get("", response_model=list[ProductResponse])
def list_products(
    actor: Annotated[AuthenticatedUser, Depends(get_current_user)],
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Lista productos con saldo exacto para ADMIN y CUSTOMER vigentes.
    @param actor Identidad autenticada acreditada por get_current_user.
    @param repo Repositorio de la solicitud.
    @return Catálogo completo.
    """
    return ListProductsUseCase(repo).execute(actor)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    actor: Annotated[AuthenticatedUser, Depends(get_current_user)],
    repo: SqlAlchemyProductRepository = Depends(get_repository, scope="function"),
):
    """
    @brief Obtiene un producto del catálogo para ADMIN y CUSTOMER vigentes.
    @param product_id UUID de la ruta.
    @param actor Identidad autenticada acreditada por get_current_user.
    @param repo Repositorio de la solicitud.
    @return Detalle del producto.
    @exception HTTPException El producto no existe.
    """
    try:
        return GetProductUseCase(repo).execute(actor, product_id)
    except ProductNotFoundError as error:
        raise HTTPException(404, "Product not found") from error
