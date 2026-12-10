import functools
import sqlite3

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from app.database import create_user, delete_user, get_user_by_id, get_user_for_login


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get("user_id") is None:
            return jsonify({"error": "Authentication required."}), 401
        return view(*args, **kwargs)

    return wrapped_view


@auth_bp.route("/register", methods=["POST"])
def register():
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))

    if not username or len(password) < 6:
        return jsonify({"error": "Username and password (min 6 chars) are required."}), 400

    password_hash = generate_password_hash(password)
    try:
        user_id = create_user(username, password_hash)
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists."}), 409

    session["user_id"] = user_id
    user = get_user_by_id(user_id)
    return jsonify({"user": user, "message": "Account created."}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    payload = request.get_json(silent=True) or {}
    identifier = str(payload.get("identifier", "")).strip()
    password = str(payload.get("password", ""))

    if not identifier or not password:
        return jsonify({"error": "Identifier and password are required."}), 400

    user = get_user_for_login(identifier)
    account_created = False

    if user is None:
        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters to create an account."}), 400

        try:
            user_id = create_user(identifier, generate_password_hash(password))
        except sqlite3.IntegrityError:
            user = get_user_for_login(identifier)
            if user is None:
                raise
        else:
            user = get_user_for_login(identifier)
            account_created = True

    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Incorrect password."}), 401

    session["user_id"] = user["id"]
    return jsonify({
        "user": {
            "id": user["id"],
            "username": user["username"],
            "coins": user["coins"],
        },
        "message": "Account created." if account_created else "Logged in.",
    }), 201 if account_created else 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out."}), 200


@auth_bp.route("/account", methods=["DELETE"])
@login_required
def delete_account():
    user_id = int(session["user_id"])
    if not delete_user(user_id):
        session.clear()
        return jsonify({"error": "Account not found."}), 404

    session.clear()
    return jsonify({"message": "Account deleted."}), 200


@auth_bp.route("/me", methods=["GET"])
def me():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"user": None}), 200

    user = get_user_by_id(int(user_id))
    if user is None:
        session.clear()
        return jsonify({"user": None}), 200

    return jsonify({"user": user}), 200
