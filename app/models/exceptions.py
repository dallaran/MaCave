"""Domain exceptions for the MaCave application."""


class MaCaveError(Exception):
    """Base domain exception for MaCave."""


class ValidationError(MaCaveError):
    """Input validation error or business rule violation."""


class PermissionDeniedError(MaCaveError):
    """Access control violation (Rules R1 / R12)."""


class CapacityError(MaCaveError):
    """Shelf capacity violation (Rules R3 / R4 / R7)."""


class NotFoundError(MaCaveError):
    """Requested resource not found."""
