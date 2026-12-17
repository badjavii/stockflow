# ============================================================
"""
@file app/identity/adapters/inbound/router.py
@author Javier Otero
@brief Enrutador FastAPI de registro público y autenticación OAuth2 (RF-01, RF-03).

@details Expone exclusivamente POST /auth/register y POST /auth/token. Confirma
         las transacciones de escritura mediante session_scope antes de
         devolver HTTP 201 y marca las respuestas de token como no cacheables.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.inbound.dependencies import (
    get_db_session,
    get_password_hasher,
    get_session_factory,
    get_token_service,
)
from app.identity.adapters.inbound.schemas import RegisterRequest, RegisterResponse, TokenResponse
from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.application.authenticate_user import AuthenticateUser
from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.token_service import TokenService
from app.identity.application.register_customer import RegisterCustomer
from app.infrastructure.database import session_scope


# ============================================================
# Router de Identity & Access
# ============================================================

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_customer(
    payload: RegisterRequest,
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
) -> RegisterResponse:
    """
    @brief Registra públicamente una cuenta CUSTOMER confirmando persistencia antes de responder.

    @param payload Solicitud estricta con correo electrónico y contraseña válida.
    @param session_factory Factoría compartida para abrir una unidad transaccional aislada.
    @param password_hasher Adaptador Argon2PasswordHasher.

    @return Datos públicos del usuario registrado (id, email, role, created_at).
    """
    with session_scope(session_factory) as session:
        created_user = RegisterCustomer(
            user_repository=SqlAlchemyUserRepository(session),
            password_hasher=password_hasher,
        ).execute(payload.email, payload.password.get_secret_value())

    return RegisterResponse(
        id=created_user.id,
        email=created_user.email,
        role=created_user.role,
        created_at=created_user.created_at,
    )


@router.post(
    "/token",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
)
def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    response: Response,
    session: Annotated[Session, Depends(get_db_session)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> TokenResponse:
    """
    @brief Autentica credenciales mediante formulario OAuth2 y emite un JWT Bearer.

    @param form_data Formulario application/x-www-form-urlencoded (username como correo).
    @param response Respuesta HTTP utilizada para fijar cabeceras de no caché.
    @param session Sesión SQLAlchemy aislada de solo lectura para consultar al usuario.
    @param password_hasher Adaptador Argon2PasswordHasher.
    @param token_service Adaptador PyJWTTokenService.

    @return TokenResponse con access_token firmado y token_type="bearer".
    """
    access_token = AuthenticateUser(
        user_repository=SqlAlchemyUserRepository(session),
        password_hasher=password_hasher,
        token_service=token_service,
    ).execute(form_data.username, form_data.password)

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return TokenResponse(access_token=access_token, token_type="bearer")
