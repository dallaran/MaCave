"""
Backward-compatible facade for domain models.

All domain classes, exceptions, and validators are modularized under `models/`
(one file per UML class) and re-exported here so existing imports
(`from MaCave import ...`) continue working without changes.
"""

from models import (
    WINE_TYPES,
    Bottle,
    CapacityError,
    Cave,
    Evaluation,
    MaCaveError,
    NotFoundError,
    PermissionDeniedError,
    Shelf,
    User,
    ValidationError,
    Wine,
    _sort_with_missing_last,
    canonicalize_wine_type,
    clean_text,
    normalize_text,
    sort_with_missing_last,
    validate_non_negative_float,
    validate_note,
    validate_strict_positive_int,
)

__all__ = [
    "WINE_TYPES",
    "MaCaveError",
    "ValidationError",
    "PermissionDeniedError",
    "CapacityError",
    "NotFoundError",
    "clean_text",
    "normalize_text",
    "validate_strict_positive_int",
    "validate_non_negative_float",
    "validate_note",
    "canonicalize_wine_type",
    "sort_with_missing_last",
    "_sort_with_missing_last",
    "User",
    "Cave",
    "Shelf",
    "Wine",
    "Bottle",
    "Evaluation",
]
