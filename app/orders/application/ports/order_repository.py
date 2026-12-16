from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from app.orders.domain.entities import Order


class OrderRepository(ABC):
    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        ...

    @abstractmethod
    def save(self, order: Order) -> None:
        ...

    @abstractmethod
    def list_by_customer(self, customer_id: UUID) -> List[Order]:
        ...