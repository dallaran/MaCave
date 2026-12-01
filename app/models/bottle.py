"""Bottle domain model (physical copy, atomic bulk add, move, delete, archive)."""

from datetime import date
from typing import TYPE_CHECKING, List, Optional

from .exceptions import (
    CapacityError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from .validators import (
    clean_text,
    validate_non_negative_float,
    validate_note,
    validate_strict_positive_int,
)
from .wine import Wine

if TYPE_CHECKING:
    from .cave import Cave
    from .evaluation import Evaluation
    from .shelf import Shelf


class Bottle:
    def __init__(
        self,
        id_bottle: int,
        wine: Wine,
        price: float,
        date_ajout: str,
        status: str,
        date_sortie: Optional[str],
        id_cave: int,
        id_shelf: Optional[int],
    ):
        self.id = id_bottle
        self.wine = wine
        self.price = price
        self.date_ajout = date_ajout
        self.status = status
        self.date_sortie = date_sortie
        self.id_cave = id_cave
        self.id_shelf = id_shelf

    def _check_owner(self, db, user_id: int) -> None:
        from .cave import Cave

        cave = Cave.get_by_id(db, self.id_cave)
        if cave is None:
            raise NotFoundError("Associated cellar not found.")
        cave.check_owner(user_id)

    def _check_in_stock(self) -> None:
        if self.status != "en_stock":
            raise ValidationError("This bottle is already archived and can no longer be modified or removed.")

    def move(self, db, target_shelf: "Shelf", user_id: int) -> None:
        self._check_owner(db, user_id)
        self._check_in_stock()

        if target_shelf.id_cave != self.id_cave:
            raise PermissionDeniedError("Cannot move a bottle to a shelf from another cellar.")
        if self.id_shelf == target_shelf.id_shelf:
            return

        try:
            moved = db.move_bottle(self.id, target_shelf.id_shelf, self.id_cave)
        except OverflowError as exc:
            raise CapacityError(str(exc))
        except ValueError as exc:
            raise ValidationError(str(exc))

        if not moved:
            raise ValidationError("Failed to move bottle.")
        self.id_shelf = target_shelf.id_shelf

    def update_price(self, db, new_price: float, user_id: int) -> None:
        self._check_owner(db, user_id)
        self._check_in_stock()
        validated_price = validate_non_negative_float(new_price, "Purchase price")
        db.update_bottle_price(self.id, validated_price)
        self.price = validated_price

    def delete(self, db, user_id: int) -> None:
        """Permanently remove a single bottle from stock (Rules R6, R8)."""
        self._check_owner(db, user_id)
        self._check_in_stock()
        deleted = db.delete_bottle(self.id)
        if not deleted:
            raise ValidationError("Failed to remove bottle.")

    def archive(
        self,
        db,
        user_id: int,
        note: Optional[float] = None,
        comment: str = "",
        date_sortie: Optional[str] = None,
    ) -> Optional["Evaluation"]:
        """Archive the bottle after tasting and save its evaluation (Rules R8 to R11)."""
        from .evaluation import Evaluation

        self._check_owner(db, user_id)
        self._check_in_stock()

        validated_note = validate_note(note) if note is not None and str(note).strip() != "" else None
        cleaned_comment = clean_text(comment)
        exit_date = date_sortie or date.today().isoformat()

        id_eval = db.archive_bottle(
            self.id, exit_date, user_id, self.wine.id_wine, validated_note, cleaned_comment
        )
        self.status = "archivee"
        self.id_shelf = None
        self.date_sortie = exit_date

        if id_eval is not None:
            row = db.get_evaluation_by_id(id_eval)
            return Evaluation.from_row(row) if row else None
        return None

    @classmethod
    def from_row(cls, db, row) -> "Bottle":
        wine = Wine.get_by_id(db, row["id_wine"])
        return cls(
            row["id"],
            wine,
            row["price"],
            row["date_ajout"],
            row["status"],
            row["date_sortie"],
            row["id_cave"],
            row["id_shelf"],
        )

    @classmethod
    def get_by_id(cls, db, id_bottle: int) -> Optional["Bottle"]:
        row = db.get_bottle_by_id(id_bottle)
        return cls.from_row(db, row) if row else None

    @classmethod
    def add_multiple(
        cls,
        db,
        cave: "Cave",
        shelf: "Shelf",
        wine: Wine,
        quantity: int,
        price: float,
        user_id: int,
        date_ajout: Optional[str] = None,
    ) -> List["Bottle"]:
        """Add N identical bottles atomically (Rules R3, R7)."""
        cave.check_owner(user_id)
        if shelf.id_cave != cave.id_cave:
            raise PermissionDeniedError("This shelf does not belong to your cellar.")

        qty = validate_strict_positive_int(quantity, "Quantity")
        validated_price = validate_non_negative_float(price, "Purchase price")
        entry_date = date_ajout or date.today().isoformat()

        try:
            ids = db.add_bottles(
                wine.id_wine, cave.id_cave, shelf.id_shelf, qty, validated_price, entry_date
            )
        except OverflowError:
            free = shelf.get_free_space(db)
            raise CapacityError(
                f"Cannot add {qty} bottle(s): only {free} spot(s) left on '{shelf.name}'."
            )
        except ValueError as exc:
            raise ValidationError(str(exc))

        return [
            cls(b_id, wine, validated_price, entry_date, "en_stock", None, cave.id_cave, shelf.id_shelf)
            for b_id in ids
        ]
