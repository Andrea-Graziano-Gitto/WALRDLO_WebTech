import os
from typing import Optional

from flask import Flask

from app.auth import auth_bp
from app.database import ROOT_DIR, close_db, init_db
from app.game_api import game_api_bp
from app.routes import routes_bp


def create_app(test_config: Optional[dict] = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("WALRDLO_SECRET_KEY", "dev-walrdlo-secret-key"),
        DATABASE=str(ROOT_DIR / "instance" / "walrdlo.sqlite"),
        GENERATED_MAPS_DIR=str(ROOT_DIR / "instance" / "generated_maps"),
        ENABLE_TEST_COIN_GRANT=os.environ.get("WALRDLO_ENABLE_TEST_COIN_GRANT") == "1",
    )

    if test_config is not None:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)

    app.register_blueprint(routes_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(game_api_bp)

    with app.app_context():
        init_db()

    return app
