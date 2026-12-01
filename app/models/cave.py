"""Cave domain model (private cellar, stock queries, history, dashboard stats)."""

import sqlite3
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from .exceptions import PermissionDeniedError, ValidationError
from .validators import (
    canonicalize_wine_type,
    clean_text,
    normalize_text,
    sort_with_missing_last,
    validate_strict_positive_int,
)

if TYPE_CHECKING:
    from .bottle import Bottle
    from .shelf import Shelf


class Cave:
    def __init__(self, id_cave: int, name_cave: str, id_user: int):
        self.id_cave = id_cave
        self.name_cave = name_cave
        self.id_user = id_user

    def check_owner(self, user_id: int) -> None:
        if self.id_user != user_id:
            raise PermissionDeniedError("Access denied: this cellar does not belong to you.")

    def get_shelves(self, db) -> List["Shelf"]:
        from .shelf import Shelf

        return [Shelf.from_row(row) for row in db.get_shelves_by_cave(self.id_cave)]

    def add_shelf(self, db, name: str, max_capacity: int, user_id: int) -> "Shelf":
        from .shelf import Shelf

        self.check_owner(user_id)
        cleaned_name = clean_text(name)
        if not cleaned_name:
            raise ValidationError("Shelf name is required.")
        capacity = validate_strict_positive_int(max_capacity, "Maximum capacity")

        try:
            id_shelf = db.add_shelf(cleaned_name, capacity, self.id_cave)
        except sqlite3.IntegrityError:
            raise ValidationError("A shelf with this name already exists in your cellar.")

        return Shelf(id_shelf, cleaned_name, capacity, self.id_cave)

    def get_bottles_in_stock(
        self,
        db,
        search: str = "",
        wine_type: str = "",
        sort_by: str = "domaine",
        order: str = "asc",
        id_shelf: Optional[int] = None,
    ) -> List["Bottle"]:
        from .bottle import Bottle

        rows = (
            db.get_bottles_by_shelf(id_shelf)
            if id_shelf is not None
            else db.get_bottles_by_cave(self.id_cave, "en_stock")
        )
        bottles = [Bottle.from_row(db, row) for row in rows if row["id_cave"] == self.id_cave]

        search_norm = normalize_text(search)
        if search_norm:
            bottles = [
                b for b in bottles
                if search_norm in normalize_text(b.wine.nom)
                or search_norm in normalize_text(b.wine.domaine)
            ]

        if wine_type:
            canonical = canonicalize_wine_type(wine_type)
            bottles = [b for b in bottles if b.wine.type == canonical]

        avg_cache: Dict[int, Optional[float]] = {}
        if sort_by == "note_communautaire":
            for b in bottles:
                if b.wine.id_wine not in avg_cache:
                    avg_cache[b.wine.id_wine] = b.wine.get_average_note(db)

        key_map = {
            "domaine": lambda b: normalize_text(b.wine.domaine),
            "nom": lambda b: normalize_text(b.wine.nom),
            "type": lambda b: normalize_text(b.wine.type),
            "millesime": lambda b: b.wine.millesime,
            "region": lambda b: normalize_text(b.wine.region),
            "prix": lambda b: b.price,
            "note_communautaire": lambda b: avg_cache.get(b.wine.id_wine),
        }
        key_func = key_map.get(sort_by, key_map["domaine"])
        reverse = (order == "desc")
        return sort_with_missing_last(bottles, key_func, reverse=reverse)

    def get_history(self, db, sort_by: str = "date_sortie", order: str = "desc") -> List[Dict[str, Any]]:
        from .bottle import Bottle
        from .evaluation import Evaluation

        rows = db.get_bottles_by_cave(self.id_cave, "archivee")
        entries = []
        for row in rows:
            bottle = Bottle.from_row(db, row)
            eval_row = db.get_evaluation_by_bottle(bottle.id)
            evaluation = Evaluation.from_row(eval_row) if eval_row else None
            entries.append({"bottle": bottle, "evaluation": evaluation})

        key_map = {
            "date_sortie": lambda e: e["bottle"].date_sortie,
            "note_personnelle": lambda e: e["evaluation"].note if e["evaluation"] else None,
            "domaine": lambda e: normalize_text(e["bottle"].wine.domaine),
            "nom": lambda e: normalize_text(e["bottle"].wine.nom),
            "millesime": lambda e: e["bottle"].wine.millesime,
            "prix": lambda e: e["bottle"].price,
        }
        key_func = key_map.get(sort_by, key_map["date_sortie"])
        reverse = (order == "desc")
        return sort_with_missing_last(entries, key_func, reverse=reverse)

    def get_dashboard_stats(self, db) -> Dict[str, Any]:
        shelves = self.get_shelves(db)
        bottles = self.get_bottles_in_stock(db)

        nb_bouteilles = len(bottles)
        nb_references = len({b.wine.id_wine for b in bottles})
        nb_etageres = len(shelves)
        capacite_totale = sum(s.max_capacity for s in shelves)
        occupation_globale = (
            round((nb_bouteilles / capacite_totale) * 100, 1)
            if capacite_totale > 0
            else None
        )
        valeur_stock = round(sum(b.price for b in bottles), 2)

        return {
            "nb_bouteilles": nb_bouteilles,
            "nb_references": nb_references,
            "nb_etageres": nb_etageres,
            "capacite_totale": capacite_totale,
            "occupation_globale": occupation_globale,
            "valeur_stock": valeur_stock,
        }

    @classmethod
    def from_row(cls, row) -> "Cave":
        return cls(row["id_cave"], row["name_cave"], row["id_user"])

    @classmethod
    def get_by_id(cls, db, id_cave: int) -> Optional["Cave"]:
        row = db.get_cave_by_id(id_cave)
        return cls.from_row(row) if row else None
