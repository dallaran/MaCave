from functools import wraps
from flask import abort, current_app, flash, g, redirect, request, url_for

from MaCave import Bottle, Evaluation, Shelf


def get_db():
    """Return the active DB instance stored in Flask app config."""
    return current_app.config["DB"]


def login_required(view):
    """Redirect unauthenticated visitors to the login page."""
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped_view


def get_owned_shelf_or_abort(id_shelf):
    """Fetch a shelf and enforce cellar ownership (Rule R1)."""
    shelf = Shelf.get_by_id(get_db(), id_shelf)
    if shelf is None:
        abort(404)
    if shelf.id_cave != g.cave.id_cave:
        abort(403)
    return shelf


def get_owned_bottle_or_abort(id_bottle):
    """Fetch a bottle and enforce cellar ownership (Rule R1)."""
    bottle = Bottle.get_by_id(get_db(), id_bottle)
    if bottle is None:
        abort(404)
    if bottle.id_cave != g.cave.id_cave:
        abort(403)
    return bottle


def get_owned_eval_or_abort(id_eval):
    """Fetch an evaluation and enforce author ownership (Rule R12)."""
    evaluation = Evaluation.get_by_id(get_db(), id_eval)
    if evaluation is None:
        abort(404)
    if evaluation.id_user != g.user.id_user:
        abort(403)
    return evaluation
