from datetime import date
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from MaCave import Bottle, MaCaveError, NotFoundError, Shelf, ValidationError, Wine
from .helpers import (
    get_db,
    get_owned_bottle_or_abort,
    get_owned_shelf_or_abort,
    login_required,
)

bottles_bp = Blueprint("bottles", __name__)


@bottles_bp.route("/bouteilles/ajouter", methods=["GET", "POST"])
@login_required
def bottle_add():
    db = get_db()
    shelves = g.cave.get_shelves(db)
    shelves_info = [
        {"shelf": s, "occupation": s.get_occupation(db), "free": s.get_free_space(db)}
        for s in shelves
    ]
    wines = Wine.get_all(db)
    preselected_wine = request.args.get("id_wine", type=int)
    preselected_shelf = request.args.get("id_shelf", type=int)

    if request.method == "POST":
        mode = request.form.get("wine_mode", "existing")
        shelf_id_raw = request.form.get("id_shelf", "")
        quantity = request.form.get("quantity", "1")
        price = request.form.get("price", "")
        date_ajout = request.form.get("date_ajout", "") or date.today().isoformat()

        try:
            try:
                shelf_id = int(shelf_id_raw)
            except (TypeError, ValueError):
                raise ValidationError("Please select a destination shelf.")

            shelf = Shelf.get_by_id(db, shelf_id)
            if shelf is None:
                raise NotFoundError("Shelf not found.")
            if shelf.id_cave != g.cave.id_cave:
                abort(403)

            if mode == "existing":
                wine_id_raw = request.form.get("id_wine", "")
                try:
                    wine_id = int(wine_id_raw)
                except (TypeError, ValueError):
                    raise ValidationError("Please select an existing wine from the catalog.")
                wine = Wine.get_by_id(db, wine_id)
                if wine is None:
                    raise NotFoundError("Wine reference not found.")
            else:
                wine = Wine.get_or_create(
                    db,
                    domaine=request.form.get("domaine", ""),
                    nom=request.form.get("nom", ""),
                    wine_type=request.form.get("type", ""),
                    millesime=request.form.get("millesime", ""),
                    region=request.form.get("region", ""),
                    description=request.form.get("description", ""),
                    photo_url=request.form.get("photo_url", ""),
                )

            added = Bottle.add_multiple(
                db,
                cave=g.cave,
                shelf=shelf,
                wine=wine,
                quantity=quantity,
                price=price,
                user_id=g.user.id_user,
                date_ajout=date_ajout,
            )
            flash(
                f"{len(added)} bottle(s) of {wine.domaine} - {wine.nom} ({wine.millesime}) added to '{shelf.name}'.",
                "success",
            )
            return redirect(url_for("cellar.shelf_detail", id_shelf=shelf.id_shelf))
        except MaCaveError as exc:
            flash(str(exc), "danger")

    return render_template(
        "add_bottles.html",
        shelves_info=shelves_info,
        wines=wines,
        preselected_wine=preselected_wine,
        preselected_shelf=preselected_shelf,
    )


@bottles_bp.route("/bouteilles/<int:id_bottle>/modifier", methods=["GET", "POST"])
@login_required
def bottle_edit(id_bottle):
    db = get_db()
    bottle = get_owned_bottle_or_abort(id_bottle)
    if bottle.status != "en_stock":
        flash("An archived bottle cannot be modified.", "warning")
        return redirect(url_for("catalog.history"))

    shelves = g.cave.get_shelves(db)
    shelves_info = [
        {"shelf": s, "occupation": s.get_occupation(db), "free": s.get_free_space(db)}
        for s in shelves
    ]

    if request.method == "POST":
        new_price = request.form.get("price", "")
        target_shelf_raw = request.form.get("id_shelf", "")
        try:
            bottle.update_price(db, new_price, g.user.id_user)
            if target_shelf_raw:
                target_shelf_id = int(target_shelf_raw)
                target_shelf = get_owned_shelf_or_abort(target_shelf_id)
                bottle.move(db, target_shelf, g.user.id_user)
            flash("Bottle updated successfully.", "success")
            return redirect(url_for("cellar.stock"))
        except (MaCaveError, ValueError) as exc:
            flash(str(exc), "danger")

    return render_template(
        "bottle_edit.html",
        bottle=bottle,
        shelves_info=shelves_info,
    )


@bottles_bp.route("/bouteilles/<int:id_bottle>/deplacer", methods=["POST"])
@login_required
def bottle_move(id_bottle):
    bottle = get_owned_bottle_or_abort(id_bottle)
    target_shelf_raw = request.form.get("target_shelf_id", "")
    next_url = request.form.get("next") or url_for("cellar.stock")

    try:
        target_shelf_id = int(target_shelf_raw)
    except (TypeError, ValueError):
        flash("Invalid destination shelf.", "danger")
        return redirect(next_url)

    target_shelf = get_owned_shelf_or_abort(target_shelf_id)
    try:
        bottle.move(get_db(), target_shelf, g.user.id_user)
        flash(f"Bottle moved to '{target_shelf.name}'.", "success")
    except MaCaveError as exc:
        flash(str(exc), "danger")

    return redirect(next_url)


@bottles_bp.route("/bouteilles/<int:id_bottle>/supprimer", methods=["POST"])
@login_required
def bottle_delete(id_bottle):
    bottle = get_owned_bottle_or_abort(id_bottle)
    next_url = request.form.get("next") or url_for("cellar.stock")
    try:
        bottle.delete(get_db(), g.user.id_user)
        flash("Bottle permanently removed from stock. The wine reference remains in the catalog.", "success")
    except MaCaveError as exc:
        flash(str(exc), "danger")
    return redirect(next_url)


@bottles_bp.route("/bouteilles/<int:id_bottle>/archiver", methods=["GET", "POST"])
@login_required
def bottle_archive(id_bottle):
    bottle = get_owned_bottle_or_abort(id_bottle)
    if bottle.status != "en_stock":
        flash("This bottle is already archived.", "warning")
        return redirect(url_for("catalog.history"))

    if request.method == "POST":
        date_sortie = request.form.get("date_sortie", "") or date.today().isoformat()
        note_raw = request.form.get("note", "").strip()
        comment = request.form.get("comment", "")

        if comment.strip() and not note_raw:
            flash(
                "Please enter a rating between 0 and 20 to publish a community evaluation, or leave the comment blank.",
                "warning",
            )
            return render_template(
                "bottle_archive.html",
                bottle=bottle,
                date_sortie=date_sortie,
                note=note_raw,
                comment=comment,
            )

        try:
            bottle.archive(
                get_db(),
                user_id=g.user.id_user,
                note=note_raw if note_raw != "" else None,
                comment=comment,
                date_sortie=date_sortie,
            )
            flash("Bottle archived to your tasting history.", "success")
            return redirect(url_for("catalog.history"))
        except MaCaveError as exc:
            flash(str(exc), "danger")
            return render_template(
                "bottle_archive.html",
                bottle=bottle,
                date_sortie=date_sortie,
                note=note_raw,
                comment=comment,
            )

    return render_template("bottle_archive.html", bottle=bottle)
