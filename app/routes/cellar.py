from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from MaCave import MaCaveError, ValidationError
from .helpers import get_db, get_owned_shelf_or_abort, login_required

cellar_bp = Blueprint("cellar", __name__)


@cellar_bp.route("/")
def index():
    if g.user is not None:
        return redirect(url_for("cellar.dashboard"))
    return redirect(url_for("auth.login"))


@cellar_bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    stats = g.cave.get_dashboard_stats(db)
    shelves_data = [
        {
            "shelf": shelf,
            "occupation": shelf.get_occupation(db),
            "fill_rate": shelf.get_fill_rate(db),
        }
        for shelf in g.cave.get_shelves(db)
    ]
    recent_history = g.cave.get_history(db, sort_by="date_sortie", order="desc")[:5]
    return render_template(
        "dashboard.html",
        stats=stats,
        shelves_data=shelves_data,
        recent_history=recent_history,
    )


@cellar_bp.route("/etageres", methods=["GET", "POST"])
@login_required
def shelves_list():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "")
        max_capacity = request.form.get("max_capacity", "")
        try:
            g.cave.add_shelf(db, name, max_capacity, g.user.id_user)
            flash(f"Shelf '{name.strip()}' created successfully.", "success")
            return redirect(url_for("cellar.shelves_list"))
        except MaCaveError as exc:
            flash(str(exc), "danger")

    shelves_data = [
        {
            "shelf": shelf,
            "occupation": shelf.get_occupation(db),
            "fill_rate": shelf.get_fill_rate(db),
        }
        for shelf in g.cave.get_shelves(db)
    ]
    return render_template("shelves.html", shelves_data=shelves_data)


@cellar_bp.route("/etageres/<int:id_shelf>")
@login_required
def shelf_detail(id_shelf):
    db = get_db()
    shelf = get_owned_shelf_or_abort(id_shelf)

    search = request.args.get("search", "").strip()
    wine_type = request.args.get("type", "").strip()
    sort_by = request.args.get("sort_by", "domaine").strip()
    order = request.args.get("order", "asc").strip()

    try:
        bottles = g.cave.get_bottles_in_stock(
            db,
            search=search,
            wine_type=wine_type,
            sort_by=sort_by,
            order=order,
            id_shelf=shelf.id_shelf,
        )
    except ValidationError as exc:
        flash(str(exc), "danger")
        bottles = g.cave.get_bottles_in_stock(db, id_shelf=shelf.id_shelf)

    avg_notes = {b.wine.id_wine: b.wine.get_average_note(db) for b in bottles}
    all_shelves = g.cave.get_shelves(db)

    return render_template(
        "shelf_detail.html",
        shelf=shelf,
        occupation=shelf.get_occupation(db),
        fill_rate=shelf.get_fill_rate(db),
        bottles=bottles,
        avg_notes=avg_notes,
        all_shelves=all_shelves,
        search=search,
        wine_type=wine_type,
        sort_by=sort_by,
        order=order,
    )


@cellar_bp.route("/etageres/<int:id_shelf>/modifier", methods=["POST"])
@login_required
def shelf_edit(id_shelf):
    shelf = get_owned_shelf_or_abort(id_shelf)
    new_name = request.form.get("name", "")
    new_capacity = request.form.get("max_capacity", "")
    try:
        shelf.update(get_db(), new_name, new_capacity, g.user.id_user)
        flash("Shelf updated successfully.", "success")
    except MaCaveError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("cellar.shelf_detail", id_shelf=id_shelf))


@cellar_bp.route("/etageres/<int:id_shelf>/supprimer", methods=["POST"])
@login_required
def shelf_delete(id_shelf):
    shelf = get_owned_shelf_or_abort(id_shelf)
    try:
        shelf.delete(get_db(), g.user.id_user)
        flash(f"Shelf '{shelf.name}' deleted.", "success")
        return redirect(url_for("cellar.shelves_list"))
    except MaCaveError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("cellar.shelf_detail", id_shelf=id_shelf))


@cellar_bp.route("/stock")
@login_required
def stock():
    db = get_db()
    search = request.args.get("search", "").strip()
    wine_type = request.args.get("type", "").strip()
    sort_by = request.args.get("sort_by", "domaine").strip()
    order = request.args.get("order", "asc").strip()
    shelf_filter = request.args.get("id_shelf", "").strip()

    id_shelf_int = None
    if shelf_filter:
        try:
            id_shelf_int = int(shelf_filter)
            get_owned_shelf_or_abort(id_shelf_int)
        except ValueError:
            flash("Invalid shelf filter.", "danger")
            id_shelf_int = None

    try:
        bottles = g.cave.get_bottles_in_stock(
            db,
            search=search,
            wine_type=wine_type,
            sort_by=sort_by,
            order=order,
            id_shelf=id_shelf_int,
        )
    except ValidationError as exc:
        flash(str(exc), "danger")
        bottles = g.cave.get_bottles_in_stock(db)

    shelves = g.cave.get_shelves(db)
    shelf_map = {s.id_shelf: s for s in shelves}
    avg_notes = {b.wine.id_wine: b.wine.get_average_note(db) for b in bottles}

    return render_template(
        "stock.html",
        bottles=bottles,
        shelves=shelves,
        shelf_map=shelf_map,
        avg_notes=avg_notes,
        search=search,
        wine_type=wine_type,
        sort_by=sort_by,
        order=order,
        selected_shelf=id_shelf_int,
    )
