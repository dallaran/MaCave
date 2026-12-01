import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import pytest
from bdd import DB
from MaCave import (
    Bottle,
    CapacityError,
    PermissionDeniedError,
    User,
    ValidationError,
    Wine,
)

try:
    from app import create_app
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False


@pytest.fixture
def db(tmp_path):
    """Provide a fresh isolated SQLite database for each test."""
    database = DB(str(tmp_path / "test_macave.db"))
    yield database
    database.close()


@pytest.fixture
def users(db):
    """Create two distinct users (alice and bob) with their private cellars."""
    alice = User.register(db, "alice", "secret123", "alice@example.com", "Alice Cellar")
    bob = User.register(db, "bob", "secret456", "bob@example.com", "Bob Cellar")
    return alice, alice.get_cave(db), bob, bob.get_cave(db)


def test_capacity_overflow_and_invalid_data(users, db):
    alice, alice_cave, _, _ = users
    shelf = alice_cave.add_shelf(db, "Top Rack", 10, alice.id_user)
    assert shelf.get_occupation(db) == 0

    with pytest.raises(ValidationError):
        alice_cave.add_shelf(db, "Invalid", 0, alice.id_user)
    with pytest.raises(ValidationError):
        alice_cave.add_shelf(db, "top rack", 5, alice.id_user)

    w1 = Wine.get_or_create(db, "Château Montelena", "Cabernet Sauvignon", "Rouge", 1967, "Californie")
    w2 = Wine.get_or_create(db, "  château montelena ", "CABERNET   sauvignon", "rouge", 1967, "californie")
    assert w1.id_wine == w2.id_wine

    added = Bottle.add_multiple(db, alice_cave, shelf, w1, quantity=5, price=80.0, user_id=alice.id_user)
    assert len(added) == 5
    assert shelf.get_occupation(db) == 5
    assert len(Wine.get_all(db)) == 1

    # Add 6 bottles to a 5/10 shelf
    with pytest.raises(CapacityError):
        Bottle.add_multiple(db, alice_cave, shelf, w1, quantity=6, price=80.0, user_id=alice.id_user)
    assert shelf.get_occupation(db) == 5

    # Cannot reduce capacity below current occupation or delete non-empty shelf
    with pytest.raises(CapacityError):
        shelf.update(db, "Top Rack", 4, alice.id_user)
    with pytest.raises(ValidationError):
        shelf.delete(db, alice.id_user)

def test_bottle_permanent_removal(users, db):
    alice, alice_cave, _, _ = users
    shelf = alice_cave.add_shelf(db, "Main Rack", 10, alice.id_user)
    wine = Wine.get_or_create(db, "Château Margaux", "Pavillon Rouge", "Rouge", 2018, "Bordeaux")
    bottles = Bottle.add_multiple(db, alice_cave, shelf, wine, quantity=5, price=140.0, user_id=alice.id_user)

    # Removing 1 bottle out of 5 leaves 4 in stock and keeps the wine reference in the catalog
    bottles[0].delete(db, alice.id_user)
    assert shelf.get_occupation(db) == 4
    assert Wine.get_by_id(db, wine.id_wine) is not None


def test_move_bottle_between_shelves(users, db):
    alice, alice_cave, _, _ = users
    src = alice_cave.add_shelf(db, "Source", 5, alice.id_user)
    dst = alice_cave.add_shelf(db, "Destination", 1, alice.id_user)
    wine = Wine.get_or_create(db, "Maison Bollinger", "Special Cuvée", "Effervescent", 2020, "Champagne")
    bottles = Bottle.add_multiple(db, alice_cave, src, wine, quantity=2, price=55.0, user_id=alice.id_user)

    # First move succeeds and updates both shelves
    bottles[0].move(db, dst, alice.id_user)
    assert src.get_occupation(db) == 1
    assert dst.get_occupation(db) == 1

    # Second move to full destination shelf is rejected
    with pytest.raises(CapacityError):
        bottles[1].move(db, dst, alice.id_user)
    assert src.get_occupation(db) == 1
    assert dst.get_occupation(db) == 1


def test_archive_bottle_and_prevent_duplicate(users, db):
    alice, alice_cave, _, _ = users
    shelf = alice_cave.add_shelf(db, "Aging Rack", 10, alice.id_user)
    wine = Wine.get_or_create(db, "Domaine William Fèvre", "Chablis", "Blanc", 2021, "Bourgogne")
    bottles = Bottle.add_multiple(db, alice_cave, shelf, wine, quantity=5, price=38.0, user_id=alice.id_user)

    # Archiving 1 bottle out of 5 leaves 4 in stock and 1 in personal history
    bottles[0].archive(db, alice.id_user, note=16, comment="Fresh and mineral")
    assert shelf.get_occupation(db) == 4
    assert len(alice_cave.get_history(db)) == 1

    # An already archived bottle cannot be archived or deleted again
    with pytest.raises(ValidationError):
        bottles[0].archive(db, alice.id_user, note=18)
    with pytest.raises(ValidationError):
        bottles[0].delete(db, alice.id_user)


def test_community_average_and_evaluation_permissions(users, db):
    alice, alice_cave, bob, bob_cave = users
    alice_shelf = alice_cave.add_shelf(db, "A1", 10, alice.id_user)
    bob_shelf = bob_cave.add_shelf(db, "B1", 10, bob.id_user)
    wine = Wine.get_or_create(db, "Château Montelena", "Cabernet Sauvignon", "Rouge", 1967, "Californie")

    # Unrated wine returns None
    assert wine.get_average_note(db) is None

    a_bottles = Bottle.add_multiple(db, alice_cave, alice_shelf, wine, quantity=3, price=80.0, user_id=alice.id_user)
    b_bottles = Bottle.add_multiple(db, bob_cave, bob_shelf, wine, quantity=1, price=85.0, user_id=bob.id_user)

    # Archiving without a rating does not count in average
    a_bottles[0].archive(db, alice.id_user, note=None)
    assert wine.get_average_note(db) is None

    # Ratings 16, 12, and 17 -> average of 15.0/20
    ev1 = a_bottles[1].archive(db, alice.id_user, note=16, comment="First tasting")
    b_bottles[0].archive(db, bob.id_user, note=12, comment="Too oaky")
    a_bottles[2].archive(db, alice.id_user, note=17, comment="Second tasting")
    assert wine.get_average_note(db) == 15.0

    # Invalid rating (> 20) and editing another user's evaluation (R12) are rejected
    with pytest.raises(ValidationError):
        ev1.update(db, alice.id_user, 25, "Out of bounds")
    with pytest.raises(PermissionDeniedError):
        ev1.update(db, bob.id_user, 5, "Unauthorized edit")

    # Author editing their rating updates the community average: (19 + 12 + 17) / 3 = 16.0
    ev1.update(db, alice.id_user, 19, "Even better on reflection")
    assert wine.get_average_note(db) == 16.0


def test_access_control_and_persistence_across_restart(tmp_path):
    db_path = str(tmp_path / "persistent.db")

    # Session 1: write data and verify domain access control + zero-shelf dashboard
    db1 = DB(db_path)
    alice = User.register(db1, "alice", "secret", "alice@test.com", "Alice Cellar")
    bob = User.register(db1, "bob", "secret", "bob@test.com", "Bob Cellar")
    assert alice.mdp_hash != "secret"

    alice_cave = alice.get_cave(db1)
    assert alice_cave.get_dashboard_stats(db1)["occupation_globale"] is None

    with pytest.raises(PermissionDeniedError):
        alice_cave.add_shelf(db1, "Intruder", 5, bob.id_user)

    shelf = alice_cave.add_shelf(db1, "Rack 1", 10, alice.id_user)
    wine = Wine.get_or_create(db1, "Château Montelena", "Cabernet Sauvignon", "Rouge", 1967, "Californie")
    bottles = Bottle.add_multiple(db1, alice_cave, shelf, wine, quantity=2, price=90.0, user_id=alice.id_user)
    bottles[0].archive(db1, alice.id_user, note=16, comment="Shared review")
    db1.close()

    # Session 2: reopen database from disk to verify persistence
    db2 = DB(db_path)
    reloaded_alice = User.authenticate(db2, "alice", "secret")
    assert reloaded_alice is not None
    reloaded_cave = reloaded_alice.get_cave(db2)
    assert len(reloaded_cave.get_bottles_in_stock(db2)) == 1
    assert len(reloaded_cave.get_history(db2)) == 1
    assert Wine.get_by_id(db2, wine.id_wine).get_average_note(db2) == 16.0
    db2.close()

    # HTTP server-side access control check (R1 / R12) when Flask is installed
    if HAS_FLASK:
        app = create_app(db_name=db_path, init_demo=False)
        app.config["TESTING"] = True
        client = app.test_client()
        client.post("/connexion", data={"identifier": "bob", "password": "secret"})

        assert client.get(f"/etageres/{shelf.id_shelf}").status_code == 403
        assert client.get(f"/bouteilles/{bottles[1].id}/modifier").status_code == 403
        assert client.get("/evaluations/1/modifier").status_code == 403

        res = client.get(f"/vins/{wine.id_wine}")
        assert res.status_code == 200
        assert "Shared review" in res.get_data(as_text=True)
        app.config["DB"].close()