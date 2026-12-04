"""Excepciones de dominio. La capa API las traduce a respuestas HTTP comprensibles."""


class DomainError(Exception):
    """Error de negocio base."""

    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class BusinessRuleError(DomainError):
    status_code = 422


class InsufficientStockError(BusinessRuleError):
    pass


class InvalidStateTransitionError(BusinessRuleError):
    pass
