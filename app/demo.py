from bdd import DB
from MaCave import Bottle, User, Wine


DEMO_WINES = [
    (
        "Château Montelena",
        "Cabernet Sauvignon",
        "Rouge",
        1967,
        "Californie",
        "Classic Napa Valley cabernet with fine tannins and ripe blackcurrant notes.",
    ),
    (
        "Château Margaux",
        "Pavillon Rouge",
        "Rouge",
        2018,
        "Bordeaux",
        "Elegant second wine with dark fruit aromas and sweet spices.",
    ),
    (
        "Domaine William Fèvre",
        "Chablis Premier Cru Vaillons",
        "Blanc",
        2021,
        "Bourgogne",
        "Crisp mineral white with citrus notes and a lively finish.",
    ),
    (
        "Domaine Marcel Deiss",
        "Riesling Grand Cru Schoenenbourg",
        "Blanc",
        2019,
        "Alsace",
        "Complex age-worthy riesling with white blossoms and saline tension.",
    ),
    (
        "Château d'Esclans",
        "Whispering Angel",
        "Rosé",
        2023,
        "Provence",
        "Fresh and fruity rosé suited for warm-weather tastings.",
    ),
    (
        "Maison Bollinger",
        "Special Cuvée Brut",
        "Effervescent",
        2020,
        "Champagne",
        "Pinot Noir-driven champagne with fine bubbles and brioche notes.",
    ),
]


def demo_data(db: DB, only_if_empty: bool = True) -> bool:
    """
    Init the database with demonstration data via domain models:
    - 2 users: toto (password: toto) and tata (password: tata)
    - 2 shelves per user
    - 6 wine references covering all 4 types
    - Identical bottles in stock and archived tastings with community ratings
    """
    if only_if_empty and not db.is_empty():
        return False

    wines = {}
    for domaine, nom, wtype, millesime, region, desc in DEMO_WINES:
        wines[nom] = Wine.get_or_create(db, domaine, nom, wtype, millesime, region, desc)

    # 2. User 1: toto
    if db.get_user_by_identifier("toto") is None:
        toto = User.register(db, "toto", "toto", "toto@test.com", "Toto Cellar")
        toto_cave = toto.get_cave(db)
        shelf_reds = toto_cave.add_shelf(db, "Aging Reds", 10, toto.id_user)
        shelf_whites = toto_cave.add_shelf(db, "Whites and Sparkling", 8, toto.id_user)

        # Add 6 Montelena and archive 2 -> leaves 4 in stock + 2 evaluations (16, 17)
        montelena_toto = Bottle.add_multiple(
            db, toto_cave, shelf_reds, wines["Cabernet Sauvignon"], 6, 85.00, toto.id_user, "2025-11-10"
        )
        montelena_toto[0].archive(
            db, toto.id_user, note=16.0, comment="Great length on the palate and well balanced.", date_sortie="2026-01-20"
        )
        montelena_toto[1].archive(
            db, toto.id_user, note=17.0, comment="Even better after an hour in the decanter.", date_sortie="2026-02-14"
        )
        Bottle.add_multiple(
            db, toto_cave, shelf_reds, wines["Pavillon Rouge"], 2, 145.00, toto.id_user, "2025-12-02"
        )

        # Add 4 Chablis and archive 1 -> leaves 3 in stock + 1 evaluation (15.5)
        chablis_toto = Bottle.add_multiple(
            db, toto_cave, shelf_whites, wines["Chablis Premier Cru Vaillons"], 4, 38.50, toto.id_user, "2026-01-15"
        )
        chablis_toto[0].archive(
            db, toto.id_user, note=15.5, comment="Crisp and refreshing with seafood.", date_sortie="2026-03-05"
        )
        Bottle.add_multiple(
            db, toto_cave, shelf_whites, wines["Special Cuvée Brut"], 2, 56.00, toto.id_user, "2026-02-01"
        )

    # 3. User 2: tata
    if db.get_user_by_identifier("tata") is None:
        tata = User.register(db, "tata", "tata", "tata@test.com", "Tata Cellar")
        tata_cave = tata.get_cave(db)
        shelf_main = tata_cave.add_shelf(db, "Main Shelf", 12, tata.id_user)
        shelf_summer = tata_cave.add_shelf(db, "Summer Picks", 6, tata.id_user)

        # Add 3 Montelena and archive 1 (note 12) -> community average = (16 + 17 + 12) / 3 = 15.0/20
        montelena_tata = Bottle.add_multiple(
            db, tata_cave, shelf_main, wines["Cabernet Sauvignon"], 3, 92.00, tata.id_user, "2025-10-05"
        )
        montelena_tata[0].archive(
            db, tata.id_user, note=12.0, comment="Slightly too oaky for my taste, yet interesting.", date_sortie="2026-02-28"
        )
        Bottle.add_multiple(
            db, tata_cave, shelf_main, wines["Riesling Grand Cru Schoenenbourg"], 3, 49.00, tata.id_user, "2026-01-12"
        )

        # Add 5 Whispering Angel and archive 1 (note 14.5) -> leaves 4 in stock
        rose_tata = Bottle.add_multiple(
            db, tata_cave, shelf_summer, wines["Whispering Angel"], 5, 21.50, tata.id_user, "2026-02-20"
        )
        rose_tata[0].archive(
            db, tata.id_user, note=14.5, comment="Very pleasant well chilled as an aperitif.", date_sortie="2026-03-10"
        )

    return True


if __name__ == "__main__":
    database = DB("cave.db")
    demo_data(database, only_if_empty=False)
    print("Demo data create into cave.db (toto/toto and tata/tata).")
    database.close()