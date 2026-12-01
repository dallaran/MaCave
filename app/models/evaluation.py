"""Evaluation domain model (community ratings and comments, Rules R9-R12)."""

from typing import Optional

from .exceptions import PermissionDeniedError
from .validators import clean_text, validate_note


class Evaluation:
    def __init__(
        self,
        id_eval: int,
        note: float,
        comment: str,
        date_eval: str,
        id_user: int,
        id_wine: int,
        id_bottle: int,
        author_username: str = "",
    ):
        self.id_eval = id_eval
        self.note = note
        self.comment = comment
        self.date_eval = date_eval
        self.id_user = id_user
        self.id_wine = id_wine
        self.id_bottle = id_bottle
        self.author_username = author_username

    def update(self, db, user_id: int, new_note: float, new_comment: str = "") -> None:
        if self.id_user != user_id:
            raise PermissionDeniedError("You can only edit your own evaluations.")
        validated_note = validate_note(new_note)
        cleaned_comment = clean_text(new_comment)
        db.update_evaluation(self.id_eval, validated_note, cleaned_comment)
        self.note = validated_note
        self.comment = cleaned_comment

    @classmethod
    def from_row(cls, row) -> "Evaluation":
        return cls(
            row["id_eval"],
            row["note"],
            row["comment"] or "",
            row["date_eval"],
            row["id_user"],
            row["id_wine"],
            row["id_bottle"],
            row["author_username"] if "author_username" in row.keys() else "",
        )

    @classmethod
    def get_by_id(cls, db, id_eval: int) -> Optional["Evaluation"]:
        row = db.get_evaluation_by_id(id_eval)
        return cls.from_row(row) if row else None
