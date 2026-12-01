"""Input cleaning, normalization, validation, and sorting helpers."""

from typing import Any, List
from .exceptions import ValidationError

WINE_TYPES = ("Rouge", "Blanc", "Rosé", "Effervescent")


def clean_text(value: str) -> str:
    """Strip leading, trailing, and repeated internal whitespace."""
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def normalize_text(value: str) -> str:
    """Normalize text for case- and whitespace-insensitive deduplication."""
    return clean_text(value).lower()


def validate_strict_positive_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{field_name} must be a strictly positive integer.")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a strictly positive integer.")
    if parsed <= 0 or (isinstance(value, float) and not value.is_integer()):
        raise ValidationError(f"{field_name} must be a strictly positive integer.")
    return parsed


def validate_non_negative_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{field_name} must be a non-negative number.")
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a non-negative number.")
    if parsed < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return round(parsed, 2)


def validate_note(value: Any) -> float:
    if isinstance(value, bool):
        raise ValidationError("Rating must be a number between 0 and 20.")
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError("Rating must be a number between 0 and 20.")
    if parsed < 0 or parsed > 20:
        raise ValidationError("Rating must be between 0 and 20.")
    return round(parsed, 2)


def canonicalize_wine_type(wine_type: str) -> str:
    cleaned = normalize_text(wine_type)
    mapping = {
        "rouge": "Rouge",
        "blanc": "Blanc",
        "rosé": "Rosé",
        "rose": "Rosé",
        "effervescent": "Effervescent",
    }
    if cleaned not in mapping:
        raise ValidationError(
            f"Invalid wine type. Allowed values: {', '.join(WINE_TYPES)}."
        )
    return mapping[cleaned]


def sort_with_missing_last(items: List[Any], key_func, reverse: bool = False) -> List[Any]:
    """Sort items while always placing missing values (None) at the end."""
    present = [item for item in items if key_func(item) is not None]
    missing = [item for item in items if key_func(item) is None]
    present.sort(key=key_func, reverse=reverse)
    return present + missing


_sort_with_missing_last = sort_with_missing_last
