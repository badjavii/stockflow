# ============================================================
"""
@file app/orders/application/ports/order_repository.py
@author Marco Girotto
@brief Puerto de repositorio para la persistencia de agregados Order.

@details Abstrae la consulta y almacenamiento de pedidos para los casos de
         uso de Orders sin acoplarlos a SQLAlchemy (RNF-06).

@see specs/orders/spec.md
@see app/orders/adapters/outbound/persistence/repository.py
"""
# ============================================================

from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from app.orders.domain.entities import Order


class OrderRepository(ABC):
    """
    @brief Contrato abstracto de lectura y escritura de pedidos.
    """

    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        """
        @brief Recupera un pedido por su identificador UUID si existe.

        @param order_id Identificador UUID del pedido buscado.
        @return Entidad Order reconstruida o None si no existe.
        """
        ...

    @abstractmethod
    def save(self, order: Order) -> None:
        """
        @brief Persiste el estado actual de un pedido y sus líneas asociadas.

        @param order Entidad Order a crear o actualizar.
        """
        ...

    @abstractmethod
    def list_by_customer(self, customer_id: UUID) -> List[Order]:
        """
        @brief Lista todos los pedidos pertenecientes a un cliente dado (RF-09, RN-07).

        @param customer_id Identificador UUID del cliente propietario.
        @return Lista de entidades Order asociadas al cliente.
        """
        ...

    @abstractmethod
    def list_all(self) -> List[Order]:
        """
        @brief Lista todos los pedidos registrados en el sistema para consulta ADMIN (RF-09).

        @return Lista completa de entidades Order persistidas.
        """
        ...
