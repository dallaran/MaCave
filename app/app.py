import os
from datetime import date
from flask import Flask, g, render_template, session

from bdd import DB
from MaCave import WINE_TYPES, User
from routes import auth_bp, bottles_bp, catalog_bp, cellar_bp
from demo import demo_data

def create_app(db_name=None, init_demo=True):
    """Create and configure the Flask application using Blueprints."""
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "macave-dev-local-key")

    database_path = db_name or os.environ.get("MACAVE_DB", "cave.db")
    db = DB(database_path)
    if init_demo:
        demo_data(db, only_if_empty=True)
    app.config["DB"] = db

    # ======================
    # Request lifecycle & template globals
    # ======================
    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
            g.cave = None
            return

        user = User.get_by_id(db, user_id)
        if user is None:
            session.clear()
            g.user = None
            g.cave = None
        else:
            g.user = user
            g.cave = user.get_cave(db)

    @app.context_processor
    def inject_globals():
        return {
            "current_user": g.get("user"),
            "current_cave": g.get("cave"),
            "wine_types": WINE_TYPES,
            "today_iso": date.today().isoformat(),
        }

    # ======================
    # HTTP error handlers
    # ======================
    @app.errorhandler(403)
    def forbidden(error):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access denied",
                message="You are not authorized to view or modify this private resource.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(error):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page not found",
                message="The requested resource does not exist or has been deleted.",
            ),
            404,
        )

    # ======================
    # Register Blueprints
    # ======================
    app.register_blueprint(auth_bp)
    app.register_blueprint(cellar_bp)
    app.register_blueprint(bottles_bp)
    app.register_blueprint(catalog_bp)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
