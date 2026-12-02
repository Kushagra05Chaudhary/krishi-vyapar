"""Domain exceptions shared by the service layer. Messages are lazily translated."""


class DomainError(Exception):
    status = 400
    code = "invalid"

    def __init__(self, message="", errors=None):
        super().__init__(str(message))
        self.message = message
        self.errors = errors or {}


class ValidationFailed(DomainError):
    code = "validation_failed"


class Forbidden(DomainError):
    status = 403
    code = "forbidden"


class NotFound(DomainError):
    status = 404
    code = "not_found"


class Conflict(DomainError):
    status = 409
    code = "conflict"
