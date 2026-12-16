class OrderDomainError(Exception):
    pass


class InvalidQuantityError(OrderDomainError):
    pass


class EmptyOrderError(OrderDomainError):
    pass


class AlreadyConfirmedOrderError(OrderDomainError):
    pass


class OrderNotFoundError(OrderDomainError):
    pass


class UnauthorizedOrderAccessError(OrderDomainError):
    pass


class InsufficientStockError(OrderDomainError):
    pass


class ProductNotFoundError(OrderDomainError):
    pass