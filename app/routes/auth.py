from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from MaCave import MaCaveError, User
from .helpers import get_db, login_required

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/inscription", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("cellar.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "")
        mail = request.form.get("mail", "")
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")
        cave_name = request.form.get("cave_name", "")

        if password != password_confirm:
            flash("Passwords do not match.", "danger")
            return render_template(
                "register.html",
                username=username,
                mail=mail,
                cave_name=cave_name,
            )

        try:
            user = User.register(get_db(), username, password, mail, cave_name)
            session.clear()
            session["user_id"] = user.id_user
            flash("Account created successfully. Welcome to your cellar.", "success")
            return redirect(url_for("cellar.dashboard"))
        except MaCaveError as exc:
            flash(str(exc), "danger")
            return render_template(
                "register.html",
                username=username,
                mail=mail,
                cave_name=cave_name,
            )

    return render_template("register.html")


@auth_bp.route("/connexion", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("cellar.dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "")
        password = request.form.get("password", "")
        user = User.authenticate(get_db(), identifier, password)

        if user is None:
            flash("Invalid username, email, or password.", "danger")
            return render_template("login.html", identifier=identifier)

        session.clear()
        session["user_id"] = user.id_user
        flash(f"Signed in successfully. Welcome, {user.username}.", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("cellar.dashboard"))

    return render_template("login.html")


@auth_bp.route("/deconnexion", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profil", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        username = request.form.get("username", "")
        mail = request.form.get("mail", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if new_password and new_password != confirm_password:
            flash("New password confirmation does not match.", "danger")
            return render_template("profile.html")

        try:
            g.user.update_profile(get_db(), username, mail, new_password or None)
            flash("Profile updated successfully.", "success")
            return redirect(url_for("auth.profile"))
        except MaCaveError as exc:
            flash(str(exc), "danger")

    return render_template("profile.html")
