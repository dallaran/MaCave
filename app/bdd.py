import sqlite3


class DB:
    def __init__(self, db_name="cave.db"):
        self.db_name = db_name
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()

    # ======================
    # Table creation & status
    # ======================
    def create_tables(self):
        with self.conn:
            cur = self.conn.cursor()

            cur.execute("""
            CREATE TABLE IF NOT EXISTS user (
                id_user INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                mdp TEXT NOT NULL,
                mail TEXT UNIQUE NOT NULL
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS cave (
                id_cave INTEGER PRIMARY KEY AUTOINCREMENT,
                name_cave TEXT NOT NULL,
                id_user INTEGER UNIQUE NOT NULL,
                FOREIGN KEY (id_user)
                    REFERENCES user(id_user)
                    ON DELETE CASCADE
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS shelf (
                id_shelf INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                max_capacity INTEGER NOT NULL CHECK(max_capacity > 0),
                id_cave INTEGER NOT NULL,
                UNIQUE(id_cave, name COLLATE NOCASE),
                FOREIGN KEY (id_cave)
                    REFERENCES cave(id_cave)
                    ON DELETE CASCADE
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS wine (
                id_wine INTEGER PRIMARY KEY AUTOINCREMENT,
                domaine TEXT NOT NULL,
                nom TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('Rouge', 'Blanc', 'Rosé', 'Effervescent')),
                millesime INTEGER NOT NULL,
                region TEXT NOT NULL,
                description TEXT DEFAULT '',
                photo_url TEXT DEFAULT '',
                normalized_key TEXT UNIQUE NOT NULL
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS bottle (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                price REAL NOT NULL CHECK(price >= 0),
                date_ajout TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'en_stock' CHECK(status IN ('en_stock', 'archivee')),
                date_sortie TEXT,
                id_wine INTEGER NOT NULL,
                id_cave INTEGER NOT NULL,
                id_shelf INTEGER,
                FOREIGN KEY (id_wine)
                    REFERENCES wine(id_wine)
                    ON DELETE RESTRICT,
                FOREIGN KEY (id_cave)
                    REFERENCES cave(id_cave)
                    ON DELETE CASCADE,
                FOREIGN KEY (id_shelf)
                    REFERENCES shelf(id_shelf)
                    ON DELETE RESTRICT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS evaluation (
                id_eval INTEGER PRIMARY KEY AUTOINCREMENT,
                note REAL NOT NULL CHECK(note >= 0 AND note <= 20),
                comment TEXT DEFAULT '',
                date_eval TEXT NOT NULL,
                id_user INTEGER NOT NULL,
                id_wine INTEGER NOT NULL,
                id_bottle INTEGER UNIQUE NOT NULL,
                FOREIGN KEY (id_user)
                    REFERENCES user(id_user)
                    ON DELETE CASCADE,
                FOREIGN KEY (id_wine)
                    REFERENCES wine(id_wine)
                    ON DELETE CASCADE,
                FOREIGN KEY (id_bottle)
                    REFERENCES bottle(id)
                    ON DELETE CASCADE
            )
            """)

    def is_empty(self):
        """Return True if no users and no wines exist in the database."""
        cur = self.conn.cursor()
        user_count = cur.execute("SELECT COUNT(*) AS n FROM user").fetchone()["n"]
        wine_count = cur.execute("SELECT COUNT(*) AS n FROM wine").fetchone()["n"]
        return user_count == 0 and wine_count == 0

    # ======================
    # User & Cave
    # ======================
    def create_user_with_cave(self, username, mdp_hash, mail, cave_name):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                "INSERT INTO user (username, mdp, mail) VALUES (?, ?, ?)",
                (username, mdp_hash, mail),
            )
            id_user = cur.lastrowid
            cur.execute(
                "INSERT INTO cave (name_cave, id_user) VALUES (?, ?)",
                (cave_name, id_user),
            )
            id_cave = cur.lastrowid
            return id_user, id_cave

    def get_user_by_id(self, id_user):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM user WHERE id_user = ?", (id_user,))
        return cur.fetchone()

    def get_user_by_identifier(self, identifier):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM user WHERE LOWER(username) = LOWER(?) OR LOWER(mail) = LOWER(?)",
            (identifier, identifier),
        )
        return cur.fetchone()

    def update_user(self, id_user, username, mail, mdp_hash=None):
        with self.conn:
            cur = self.conn.cursor()
            if mdp_hash is not None:
                cur.execute(
                    "UPDATE user SET username = ?, mail = ?, mdp = ? WHERE id_user = ?",
                    (username, mail, mdp_hash, id_user),
                )
            else:
                cur.execute(
                    "UPDATE user SET username = ?, mail = ? WHERE id_user = ?",
                    (username, mail, id_user),
                )
            return cur.rowcount > 0

    def get_cave_by_user(self, id_user):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM cave WHERE id_user = ?", (id_user,))
        return cur.fetchone()

    def get_cave_by_id(self, id_cave):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM cave WHERE id_cave = ?", (id_cave,))
        return cur.fetchone()

    # ======================
    # Shelf
    # ======================
    def add_shelf(self, name, max_capacity, id_cave):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                "INSERT INTO shelf (name, max_capacity, id_cave) VALUES (?, ?, ?)",
                (name, max_capacity, id_cave),
            )
            return cur.lastrowid

    def get_shelf_by_id(self, id_shelf):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM shelf WHERE id_shelf = ?", (id_shelf,))
        return cur.fetchone()

    def get_shelves_by_cave(self, id_cave):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM shelf WHERE id_cave = ? ORDER BY name COLLATE NOCASE ASC",
            (id_cave,),
        )
        return cur.fetchall()

    def update_shelf(self, id_shelf, name, max_capacity):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE shelf SET name = ?, max_capacity = ? WHERE id_shelf = ?",
                (name, max_capacity, id_shelf),
            )
            return cur.rowcount > 0

    def delete_shelf(self, id_shelf):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM shelf WHERE id_shelf = ?", (id_shelf,))
            return cur.rowcount > 0

    def count_bottles_in_shelf(self, id_shelf):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT COUNT(*) AS total FROM bottle WHERE id_shelf = ? AND status = 'en_stock'",
            (id_shelf,),
        )
        return cur.fetchone()["total"]

    # ======================
    # Wine
    # ======================
    def add_wine(self, domaine, nom, wine_type, millesime, region, description, photo_url, normalized_key):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO wine (
                    domaine, nom, type, millesime, region,
                    description, photo_url, normalized_key
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (domaine, nom, wine_type, millesime, region, description, photo_url, normalized_key),
            )
            return cur.lastrowid

    def get_wine_by_id(self, id_wine):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM wine WHERE id_wine = ?", (id_wine,))
        return cur.fetchone()

    def get_wine_by_key(self, normalized_key):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM wine WHERE normalized_key = ?", (normalized_key,))
        return cur.fetchone()

    def get_all_wines(self):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM wine ORDER BY domaine COLLATE NOCASE, nom COLLATE NOCASE, millesime DESC")
        return cur.fetchall()

    def update_wine_optional_fields(self, id_wine, description, photo_url):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE wine SET description = ?, photo_url = ? WHERE id_wine = ?",
                (description, photo_url, id_wine),
            )
            return cur.rowcount > 0

    # ======================
    # Bottle
    # ======================
    def add_bottles(self, id_wine, id_cave, id_shelf, quantity, price, date_ajout):
        """Add multiple identical bottles in a single atomic transaction."""
        with self.conn:
            cur = self.conn.cursor()
            cur.execute("SELECT max_capacity FROM shelf WHERE id_shelf = ? AND id_cave = ?", (id_shelf, id_cave))
            shelf_row = cur.fetchone()
            if shelf_row is None:
                raise ValueError("Shelf not found in this cave.")

            cur.execute(
                "SELECT COUNT(*) AS total FROM bottle WHERE id_shelf = ? AND status = 'en_stock'",
                (id_shelf,),
            )
            occupation = cur.fetchone()["total"]
            if occupation + quantity > shelf_row["max_capacity"]:
                raise OverflowError("Shelf maximum capacity exceeded.")

            inserted_ids = []
            for _ in range(quantity):
                cur.execute(
                    """
                    INSERT INTO bottle (price, date_ajout, status, date_sortie, id_wine, id_cave, id_shelf)
                    VALUES (?, ?, 'en_stock', NULL, ?, ?, ?)
                    """,
                    (price, date_ajout, id_wine, id_cave, id_shelf),
                )
                inserted_ids.append(cur.lastrowid)
            return inserted_ids

    def get_bottle_by_id(self, id_bottle):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM bottle WHERE id = ?", (id_bottle,))
        return cur.fetchone()

    def get_bottles_by_shelf(self, id_shelf):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM bottle WHERE id_shelf = ? AND status = 'en_stock' ORDER BY id ASC",
            (id_shelf,),
        )
        return cur.fetchall()

    def get_bottles_by_cave(self, id_cave, status="en_stock"):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM bottle WHERE id_cave = ? AND status = ? ORDER BY id ASC",
            (id_cave, status),
        )
        return cur.fetchall()

    def update_bottle_price(self, id_bottle, new_price):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute("UPDATE bottle SET price = ? WHERE id = ?", (new_price, id_bottle))
            return cur.rowcount > 0

    def move_bottle(self, id_bottle, target_shelf_id, id_cave):
        """Move a bottle to another shelf atomically."""
        with self.conn:
            cur = self.conn.cursor()
            cur.execute("SELECT max_capacity FROM shelf WHERE id_shelf = ? AND id_cave = ?", (target_shelf_id, id_cave))
            shelf_row = cur.fetchone()
            if shelf_row is None:
                raise ValueError("Destination shelf not found in this cave.")

            cur.execute(
                "SELECT COUNT(*) AS total FROM bottle WHERE id_shelf = ? AND status = 'en_stock'",
                (target_shelf_id,),
            )
            occupation = cur.fetchone()["total"]
            if occupation + 1 > shelf_row["max_capacity"]:
                raise OverflowError("Destination shelf is full.")

            cur.execute(
                "UPDATE bottle SET id_shelf = ? WHERE id = ? AND status = 'en_stock'",
                (target_shelf_id, id_bottle),
            )
            return cur.rowcount > 0

    def delete_bottle(self, id_bottle):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM bottle WHERE id = ? AND status = 'en_stock'", (id_bottle,))
            return cur.rowcount > 0

    def archive_bottle(self, id_bottle, date_sortie, id_user, id_wine, note=None, comment=""):
        """Archive a bottle and record its evaluation in the same transaction."""
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                """
                UPDATE bottle
                SET status = 'archivee', id_shelf = NULL, date_sortie = ?
                WHERE id = ? AND status = 'en_stock'
                """,
                (date_sortie, id_bottle),
            )
            if cur.rowcount == 0:
                return None

            id_eval = None
            if note is not None:
                cur.execute(
                    """
                    INSERT INTO evaluation (note, comment, date_eval, id_user, id_wine, id_bottle)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (note, comment, date_sortie, id_user, id_wine, id_bottle),
                )
                id_eval = cur.lastrowid
            return id_eval

    # ======================
    # Evaluation
    # ======================
    def get_evaluation_by_id(self, id_eval):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT e.*, u.username AS author_username
            FROM evaluation e
            JOIN user u ON e.id_user = u.id_user
            WHERE e.id_eval = ?
            """,
            (id_eval,),
        )
        return cur.fetchone()

    def get_evaluation_by_bottle(self, id_bottle):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT e.*, u.username AS author_username
            FROM evaluation e
            JOIN user u ON e.id_user = u.id_user
            WHERE e.id_bottle = ?
            """,
            (id_bottle,),
        )
        return cur.fetchone()

    def get_evaluations_by_wine(self, id_wine):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT e.*, u.username AS author_username
            FROM evaluation e
            JOIN user u ON e.id_user = u.id_user
            WHERE e.id_wine = ?
            ORDER BY e.date_eval DESC, e.id_eval DESC
            """,
            (id_wine,),
        )
        return cur.fetchall()

    def get_average_note_by_wine(self, id_wine):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT AVG(note) AS avg_note, COUNT(note) AS nb_notes FROM evaluation WHERE id_wine = ?",
            (id_wine,),
        )
        row = cur.fetchone()
        if row["nb_notes"] == 0 or row["avg_note"] is None:
            return None
        return round(row["avg_note"], 2)

    def update_evaluation(self, id_eval, note, comment):
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE evaluation SET note = ?, comment = ? WHERE id_eval = ?",
                (note, comment, id_eval),
            )
            return cur.rowcount > 0

    # ======================
    # Close connection
    # ======================
    def close(self):
        self.conn.close()