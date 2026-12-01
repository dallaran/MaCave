"""Shelf domain model (capacity checks, fill rate, rules R2-R5)."""

import sqlite3
from typing import TYPE_CHECKING, List, Optional

from .exceptions import CapacityError, NotFoundError, ValidationError
from .validators import clean_text, validate_strict_positive_int

if TYPE_CHECKING:
    from .bottle import Bottle


class Shelf:
    def __init__(self, id_shelf: int, name: str, max_capacity: int, id_cave: int):
        self.id_shelf = id_shelf
        self.name = name
        self.max_capacity = max_capacity
        self.id_cave = id_cave

    def _check_owner(self, db, user_id: int) -> None:
        from .cave import Cave

        cave = Cave.get_by_id(db, self.id_cave)
        if cave is None:
            raise NotFoundError("Associated cellar not found.")
        cave.check_owner(user_id)

    def get_bottles(self, db) -> List["Bottle"]:
        from .bottle import Bottle

        return [Bottle.from_row(db, row) for row in db.get_bottles_by_shelf(self.id_shelf)]

    def get_occupation(self, db) -> int:
        return db.count_bottles_in_shelf(self.id_shelf)

    def get_free_space(self, db) -> int:
        return self.max_capacity - self.get_occupation(db)

    def get_fill_rate(self, db) -> float:
        return round((self.get_occupation(db) / self.max_capacity) * 100, 1)

    def is_full(self, db) -> bool:
        return self.get_occupation(db) >= self.max_capacity

    def update(self, db, new_name: str, new_capacity: int, user_id: int) -> None:
        self._check_owner(db, user_id)
        cleaned_name = clean_text(new_name)
        if not cleaned_name:
            raise ValidationError("Shelf name is required.")
        capacity = validate_strict_positive_int(new_capacity, "Maximum capacity")

        occupation = self.get_occupation(db)
        if capacity < occupation:
            raise CapacityError(
                f"Cannot reduce capacity to {capacity}: the shelf currently holds {occupation} bottle(s)."
            )

        try:
            db.update_shelf(self.id_shelf, cleaned_name, capacity)
        except sqlite3.IntegrityError:
            raise ValidationError("Another shelf already uses this name in your cellar.")

        self.name = cleaned_name
        self.max_capacity = capacity

    def delete(self, db, user_id: int) -> None:
        self._check_owner(db, user_id)
        occupation = self.get_occupation(db)
        if occupation > 0:
            raise ValidationError(
                f"Cannot delete shelf '{self.name}': it still contains {occupation} bottle(s)."
            )
        db.delete_shelf(self.id_shelf)

    @classmethod
    def from_row(cls, row) -> "Shelf":
        return cls(row["id_shelf"], row["name"], row["max_capacity"], row["id_cave"])

    @classmethod
    def get_by_id(cls, db, id_shelf: int) -> Optional["Shelf"]:
        row = db.get_shelf_by_id(id_shelf)
        return cls.from_row(row) if row else None
