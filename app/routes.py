from pathlib import Path

from flask import Blueprint, abort, current_app, send_from_directory


ROOT_DIR = Path(__file__).resolve().parent.parent
WEBSITE_DIR = ROOT_DIR / "website"
HTML_DIR = WEBSITE_DIR / "html"
ASSETS_DIR = ROOT_DIR / "assets"

routes_bp = Blueprint("routes", __name__)


@routes_bp.route("/", methods=["GET"])
def index_page():
    return send_from_directory(HTML_DIR, "index.html")


@routes_bp.route("/index.html", methods=["GET"])
def index_html():
    return send_from_directory(HTML_DIR, "index.html")


@routes_bp.route("/level-selector", methods=["GET"])
@routes_bp.route("/level-selector.html", methods=["GET"])
def level_selector_page():
    return send_from_directory(HTML_DIR, "level-selector.html")


@routes_bp.route("/game", methods=["GET"])
@routes_bp.route("/game.html", methods=["GET"])
def game_page():
    return send_from_directory(HTML_DIR, "game.html")


@routes_bp.route("/css/<path:filename>", methods=["GET"])
def serve_css(filename: str):
    return send_from_directory(WEBSITE_DIR / "css", filename)


@routes_bp.route("/js/<path:filename>", methods=["GET"])
def serve_js(filename: str):
    return send_from_directory(WEBSITE_DIR / "js", filename)


@routes_bp.route("/img/<path:filename>", methods=["GET"])
def serve_img(filename: str):
    return send_from_directory(WEBSITE_DIR / "img", filename)


@routes_bp.route("/data/<path:filename>", methods=["GET"])
def serve_data(filename: str):
    return send_from_directory(WEBSITE_DIR / "data", filename)


@routes_bp.route("/assets/<path:filename>", methods=["GET"])
def serve_assets(filename: str):
    return send_from_directory(ASSETS_DIR, filename)


@routes_bp.route("/landscape_iso.png", methods=["GET"])
def serve_root_map():
    return send_from_directory(ROOT_DIR, "landscape_iso.png")


@routes_bp.route("/landscape_iso_people.json", methods=["GET"])
def serve_root_people():
    return send_from_directory(ROOT_DIR, "landscape_iso_people.json")


@routes_bp.route("/generated/<path:filename>", methods=["GET"])
def serve_generated_map(filename: str):
    return send_from_directory(current_app.config["GENERATED_MAPS_DIR"], filename)


@routes_bp.route("/favicon.ico", methods=["GET"])
def favicon():
    logo = WEBSITE_DIR / "img" / "logo.svg"
    if logo.exists():
        return send_from_directory(WEBSITE_DIR / "img", "logo.svg")
    abort(404)
