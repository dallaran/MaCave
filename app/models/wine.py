"""Wine domain model (shared catalog reference, deduplication, community average)."""

from datetime import date
from typing import TYPE_CHECKING, List, Optional

from .exceptions import ValidationError
from .validators import (
    canonicalize_wine_type,
    clean_text,
    normalize_text,
    validate_strict_positive_int,
)

if TYPE_CHECKING:
    from .evaluation import Evaluation


class Wine:
    def __init__(
        self,
        id_wine: int,
        domaine: str,
        nom: str,
        wine_type: str,
        millesime: int,
        region: str,
        description: str = "",
        photo_url: str = "",
    ):
        self.id_wine = id_wine
        self.domaine = domaine
        self.nom = nom
        self.type = wine_type
        self.millesime = millesime
        self.region = region
        self.description = description
        self.photo_url = photo_url

    def get_evaluations(self, db) -> List["Evaluation"]:
        from .evaluation import Evaluation

        return [Evaluation.from_row(row) for row in db.get_evaluations_by_wine(self.id_wine)]

    def get_average_note(self, db) -> Optional[float]:
        return db.get_average_note_by_wine(self.id_wine)

    @staticmethod
    def build_normalized_key(domaine: str, nom: str, wine_type: str, millesime: int, region: str) -> str:
        return "|".join([
            normalize_text(domaine),
            normalize_text(nom),
            normalize_text(wine_type),
            str(millesime),
            normalize_text(region),
        ])

    @classmethod
    def from_row(cls, row) -> "Wine":
        return cls(
            row["id_wine"],
            row["domaine"],
            row["nom"],
            row["type"],
            row["millesime"],
            row["region"],
            row["description"] or "",
            row["photo_url"] or "",
        )

    @classmethod
    def get_by_id(cls, db, id_wine: int) -> Optional["Wine"]:
        row = db.get_wine_by_id(id_wine)
        return cls.from_row(row) if row else None

    @classmethod
    def get_all(cls, db) -> List["Wine"]:
        return [cls.from_row(row) for row in db.get_all_wines()]

    @classmethod
    def get_or_create(
        cls,
        db,
        domaine: str,
        nom: str,
        wine_type: str,
        millesime: int,
        region: str,
        description: str = "",
        photo_url: str = "",
    ) -> "Wine":
        c_domaine = clean_text(domaine)
        c_nom = clean_text(nom)
        c_region = clean_text(region)
        c_type = canonicalize_wine_type(wine_type)
        c_millesime = validate_strict_positive_int(millesime, "Vintage year")

        if not c_domaine or not c_nom or not c_region:
            raise ValidationError("Estate/domain, wine name/cuvée, and region are required.")
        if c_millesime < 1800 or c_millesime > date.today().year + 1:
            raise ValidationError("Vintage year is out of valid range.")

        key = cls.build_normalized_key(c_domaine, c_nom, c_type, c_millesime, c_region)
        existing = db.get_wine_by_key(key)
        if existing is not None:
            return cls.from_row(existing)

        c_desc = clean_text(description)
        c_photo = clean_text(photo_url)
        id_wine = db.add_wine(c_domaine, c_nom, c_type, c_millesime, c_region, c_desc, c_photo, key)
        return cls(id_wine, c_domaine, c_nom, c_type, c_millesime, c_region, c_desc, c_photo)
