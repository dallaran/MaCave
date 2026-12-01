# MaCave — Collaborative Wine Cellar Manager

Web application built with **Python 3**, **Flask**, **SQLite**, and **Bootstrap 5**.


## Installation & Usage

### 1. Install dependencies

```bash
pip install -r app/requirements.txt
```

### 2. Initialize & run the application

```bash
python app/app.py
```

Open `http://127.0.0.1:5000` in your browser.  
If `cave.db` does not exist or is empty, the tables are created automatically and `demo.py` insert two demo accounts (each with 2 shelves, shared wine references, identical bottles, and tasting evaluations):

- **User 1**: `toto` / password `toto` (`toto@test.com`)
- **User 2**: `tata` / password `tata` (`tata@test.com`)

You can also run `python app/demo.py` directly if needed.

### 3. Run automated tests

```bash
pytest -v app/Tests/test_macave.py
```

The test suite covers capacity overflow and invalid inputs, bottle removal, moving between shelves, archiving, community rating averages, server-side access control (`403`), and persistence across restarts.

## Design Choices & Conventions

- **Modular architecture**: The app is split into four layers — Jinja2 templates (`templates/`), Flask Blueprints (`routes/`), domain classes (`models/`), and SQLite persistence (`bdd.py`). Business rules (`R1`–`R12`) live in `models/` and are tested independently from HTTP routes.
- **Wine reference vs. physical bottle**: `Wine` is a shared catalog entry; `Bottle` is a physical copy linked to a user's `Cave` and stored on a `Shelf` (`status = 'en_stock'`) or archived (`status = 'archivee'`, `id_shelf = NULL`, `date_sortie`).
- **Deduplication**: Text inputs are trimmed and normalized (lowercase, collapsed spaces) into a unique `normalized_key` on `(domaine, nom, type, millesime, region)` so casing or extra spaces do not create duplicate wines. Shelf names are also unique per cellar (`COLLATE NOCASE`).
- **Security & access control**: Passwords are stored as hashes via `werkzeug.security`. Ownership checks are enforced server-side in `routes/helpers.py` and in domain methods (`403` on unauthorized direct URL access).
- **Conventions & edge cases**:
  - Allowed wine types: `Rouge`, `Blanc`, `Rosé`, `Effervescent`.
  - Ratings range from `0` to `20`. Unrated wines or tastings return `None` (displayed as `Unrated`, never `0`) and are placed at the end when sorting.
  - When a cellar has no shelves, overall occupancy is `None` (`No shelves configured`) to avoid division by zero.
  - Atomic SQLite transactions (`with self.conn:`) ensure bulk additions, moves, and archiving leave no partial updates on failure.

## Relational Model

- `user (id_user PK, username UNIQUE, mdp, mail UNIQUE)`
- `cave (id_cave PK, name_cave, id_user UNIQUE FK -> user)`
- `shelf (id_shelf PK, name, max_capacity > 0, id_cave FK -> cave, UNIQUE(id_cave, name))`
- `wine (id_wine PK, domaine, nom, type, millesime, region, description, normalized_key UNIQUE)`
- `bottle (id PK, price >= 0, date_ajout, status, date_sortie, id_wine FK -> wine, id_cave FK -> cave, id_shelf NULLABLE FK -> shelf)`
- `evaluation (id_eval PK, note [0..20], comment, date_eval, id_user FK -> user, id_wine FK -> wine, id_bottle UNIQUE FK -> bottle)`

## UML Diagrams

Editable UML diagrams are located in `Diagramme_Cave-a-Vin.drawio` (3 tabs: Use Case, Class Diagram, and Sequence Diagram for archiving and evaluating a bottle).
