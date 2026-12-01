from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from MaCave import (
    MaCaveError,
    ValidationError,
    Wine,
    canonicalize_wine_type,
    normalize_text,
    sort_with_missing_last,
)
from .helpers import get_db, get_owned_eval_or_abort, login_required

catalog_bp = Blueprint("catalog", __name__)


@catalog_bp.route("/historique")
@login_required
def history():
    sort_by = request.args.get("sort_by", "date_sortie").strip()
    order = request.args.get("order", "desc").strip()
    entries = g.cave.get_history(get_db(), sort_by=sort_by, order=order)
    return render_template(
        "history.html",
        entries=entries,
        sort_by=sort_by,
        order=order,
    )


@catalog_bp.route("/evaluations/<int:id_eval>/modifier", methods=["GET", "POST"])
@login_required
def evaluation_edit(id_eval):
    db = get_db()
    evaluation = get_owned_eval_or_abort(id_eval)
    wine = Wine.get_by_id(db, evaluation.id_wine)

    if request.method == "POST":
        note_raw = request.form.get("note", "")
        comment = request.form.get("comment", "")
        try:
            evaluation.update(db, g.user.id_user, note_raw, comment)
            flash("Evaluation updated. The community average has been recalculated.", "success")
            return redirect(url_for("catalog.wine_detail", id_wine=evaluation.id_wine))
        except MaCaveError as exc:
            flash(str(exc), "danger")

    return render_template("evaluation_edit.html", evaluation=evaluation, wine=wine)


@catalog_bp.route("/vins")
@login_required
def wines_catalog():
    db = get_db()
    search = request.args.get("search", "").strip()
    wine_type = request.args.get("type", "").strip()
    sort_by = request.args.get("sort_by", "domaine").strip()
    order = request.args.get("order", "asc").strip()

    wines = Wine.get_all(db)
    search_norm = normalize_text(search)
    if search_norm:
        wines = [
            w for w in wines
            if search_norm in normalize_text(w.nom)
            or search_norm in normalize_text(w.domaine)
        ]

    if wine_type:
        try:
            canonical = canonicalize_wine_type(wine_type)
            wines = [w for w in wines if w.type == canonical]
        except ValidationError as exc:
            flash(str(exc), "danger")

    my_bottles = g.cave.get_bottles_in_stock(db)
    my_counts = {}
    for b in my_bottles:
        my_counts[b.wine.id_wine] = my_counts.get(b.wine.id_wine, 0) + 1

    wine_entries = [
        {
            "wine": w,
            "avg_note": w.get_average_note(db),
            "nb_evals": len(w.get_evaluations(db)),
            "my_count": my_counts.get(w.id_wine, 0),
        }
        for w in wines
    ]

    key_map = {
        "domaine": lambda e: normalize_text(e["wine"].domaine),
        "nom": lambda e: normalize_text(e["wine"].nom),
        "type": lambda e: normalize_text(e["wine"].type),
        "millesime": lambda e: e["wine"].millesime,
        "region": lambda e: normalize_text(e["wine"].region),
        "note_communautaire": lambda e: e["avg_note"],
    }
    key_func = key_map.get(sort_by, key_map["domaine"])
    wine_entries = sort_with_missing_last(wine_entries, key_func, reverse=(order == "desc"))

    return render_template(
        "wines.html",
        wine_entries=wine_entries,
        search=search,
        wine_type=wine_type,
        sort_by=sort_by,
        order=order,
    )


@catalog_bp.route("/vins/ajouter", methods=["GET", "POST"])
@login_required
def wine_add():
    if request.method == "POST":
        try:
            wine = Wine.get_or_create(
                get_db(),
                domaine=request.form.get("domaine", ""),
                nom=request.form.get("nom", ""),
                wine_type=request.form.get("type", ""),
                millesime=request.form.get("millesime", ""),
                region=request.form.get("region", ""),
                description=request.form.get("description", ""),
                photo_url=request.form.get("photo_url", ""),
            )
            flash(
                f"Reference '{wine.domaine} - {wine.nom} ({wine.millesime})' saved to the catalog.",
                "success",
            )
            return redirect(url_for("catalog.wine_detail", id_wine=wine.id_wine))
        except MaCaveError as exc:
            flash(str(exc), "danger")
            return render_template("wine_form.html", form_data=request.form)

    return render_template("wine_form.html", form_data={})


@catalog_bp.route("/vins/<int:id_wine>")
@login_required
def wine_detail(id_wine):
    db = get_db()
    wine = Wine.get_by_id(db, id_wine)
    if wine is None:
        abort(404)

    evaluations = wine.get_evaluations(db)
    avg_note = wine.get_average_note(db)

    # Only bottles owned by the logged-in user (Rules R1 & 3.3)
    my_bottles = [
        b for b in g.cave.get_bottles_in_stock(db)
        if b.wine.id_wine == wine.id_wine
    ]
    shelf_map = {s.id_shelf: s for s in g.cave.get_shelves(db)}

    return render_template(
        "wine_detail.html",
        wine=wine,
        evaluations=evaluations,
        avg_note=avg_note,
        my_bottles=my_bottles,
        shelf_map=shelf_map,
    )
