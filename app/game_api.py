import json
import subprocess
import sys
import threading
import uuid
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, session

from app.auth import login_required
from app.database import (
    ROOT_DIR,
    complete_daily,
    complete_infinite,
    complete_story_level,
    get_daily_leaderboard,
    get_daily_status,
    get_db,
    get_level_by_id,
    get_levels_for_user,
    get_user_by_id,
)


game_api_bp = Blueprint("game_api", __name__, url_prefix="/api")
MAP_GENERATOR_PATH = ROOT_DIR / "python" / "map_generator.py"
_daily_scene_lock = threading.Lock()
HELP_COST = 20


def _test_coin_grant_enabled() -> bool:
    return current_app.debug or current_app.config.get("ENABLE_TEST_COIN_GRANT", False)


def _load_json_file(relative_path: str) -> dict:
    target = ROOT_DIR / relative_path.lstrip("/")
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


def _generate_scene(mode: str, daily_date: str) -> tuple[str, dict]:
    generated_dir = Path(current_app.config["GENERATED_MAPS_DIR"])
    generated_dir.mkdir(parents=True, exist_ok=True)

    if mode == "daily":
        stem = f"daily-{daily_date}"
        seed_mode = "daily"
    else:
        stem = f"infinite-{uuid.uuid4().hex}"
        seed_mode = "random"

    image_name = f"{stem}.png"
    image_path = generated_dir / image_name
    people_path = generated_dir / f"{stem}_people.json"

    generation_guard = _daily_scene_lock if mode == "daily" else nullcontext()
    with generation_guard:
        if mode != "daily" or not (image_path.is_file() and people_path.is_file()):
            command = [
                sys.executable,
                str(MAP_GENERATOR_PATH),
                "--seed-mode",
                seed_mode,
                "--output-path",
                str(image_path),
                "--coordinates-output-path",
                str(people_path),
            ]
            try:
                subprocess.run(
                    command,
                    cwd=ROOT_DIR,
                    check=True,
                    capture_output=True,
                    text=True,
                )
            except subprocess.CalledProcessError as exc:
                current_app.logger.error("Map generation failed: %s", exc.stderr)
                raise

        scene_data = json.loads(people_path.read_text(encoding="utf-8"))

    return image_name, scene_data


@game_api_bp.route("/levels", methods=["GET"])
def list_levels():
    user_id = session.get("user_id")
    levels = get_levels_for_user(int(user_id) if user_id is not None else None)
    return jsonify({"levels": levels}), 200


@game_api_bp.route("/leaderboard/daily", methods=["GET"])
def daily_leaderboard():
    today_str = datetime.now(timezone.utc).date().isoformat()
    entries = get_daily_leaderboard(today_str)
    return jsonify({"date": today_str, "entries": entries}), 200


@game_api_bp.route("/mode/<string:mode>", methods=["POST"])
def select_mode(mode: str):
    if mode not in {"daily", "infinite", "story"}:
        return jsonify({"error": "Invalid game mode."}), 400

    route = "/level-selector" if mode == "story" else f"/game?mode={mode}"
    return jsonify({"mode": mode, "route": route, "message": f"{mode.capitalize()} mode ready."}), 200


@game_api_bp.route("/game/scene", methods=["GET"])
def get_scene():
    mode = request.args.get("mode", "daily")
    level_id = request.args.get("level", type=int)
    user_id = session.get("user_id")

    if mode not in {"daily", "infinite", "story"}:
        return jsonify({"error": "Invalid game mode."}), 400

    if mode == "story" or level_id is not None:
        target_id = level_id or 1
        level = get_level_by_id(target_id)
        if not level:
            return jsonify({"error": "Level not found."}), 404

        scene_data = _load_json_file(level["scene_json"])
        return jsonify({
            "mode": "story",
            "level_id": level["id"],
            "title": f"WALRDLO — Level {level['number']}",
            "seed": scene_data.get("seed", f"LVL-{level['number']:02d}"),
            "image_url": level["scene_image"],
            "people": scene_data.get("people", []),
        }), 200

    today_str = datetime.now(timezone.utc).date().isoformat()
    daily_info = get_daily_status(int(user_id), today_str) if user_id is not None else None
    try:
        image_name, scene_data = _generate_scene(mode, today_str)
    except subprocess.CalledProcessError:
        return jsonify({"error": "Map generation failed."}), 500

    return jsonify({
        "mode": mode,
        "title": f"WALRDLO — {mode.capitalize()}",
        "seed": scene_data["seed"],
        "image_url": f"/generated/{image_name}",
        "people": scene_data.get("people", []),
        "daily_completed": daily_info is not None,
        "daily_best_time": daily_info["best_time_seconds"] if daily_info else None,
    }), 200


@game_api_bp.route("/game/start", methods=["POST"])
def start_game():
    payload = request.get_json(silent=True) or {}
    session["walrdlo_active_game_help_used"] = False
    return jsonify({"started": True, "mode": payload.get("mode", "daily")}), 200


@game_api_bp.route("/game/complete", methods=["POST"])
@login_required
def complete_game():
    payload = request.get_json(silent=True) or {}
    mode = payload.get("mode", "daily")
    elapsed_seconds = payload.get("elapsed_seconds")
    user_id = int(session["user_id"])

    if not isinstance(elapsed_seconds, int) or elapsed_seconds < 0:
        return jsonify({"error": "elapsed_seconds must be a non-negative integer."}), 400

    elapsed_centiseconds = payload.get("elapsed_centiseconds")
    if elapsed_centiseconds is None:
        elapsed_centiseconds = elapsed_seconds * 100
    elif (
        not isinstance(elapsed_centiseconds, int)
        or elapsed_centiseconds < 0
        or elapsed_centiseconds // 100 != elapsed_seconds
    ):
        return jsonify({
            "error": "elapsed_centiseconds must match elapsed_seconds.",
        }), 400

    if session.pop("walrdlo_active_game_help_used", False):
        user = get_user_by_id(user_id)
        if user is None:
            session.clear()
            return jsonify({"error": "Authentication required."}), 401
        return jsonify({
            "first_completion": False,
            "coins_awarded": 0,
            "total_coins": user["coins"],
            "rewards_blocked": True,
        }), 200

    if mode == "story":
        level_id = payload.get("level_id")
        if not isinstance(level_id, int):
            return jsonify({"error": "level_id is required for story mode."}), 400
        try:
            result = complete_story_level(
                user_id,
                level_id,
                elapsed_seconds,
                elapsed_centiseconds=elapsed_centiseconds,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        return jsonify(result), 200

    if mode == "daily":
        today_str = datetime.now(timezone.utc).date().isoformat()
        seed = str(payload.get("seed") or today_str)
        result = complete_daily(
            user_id,
            today_str,
            seed,
            elapsed_seconds,
            elapsed_centiseconds=elapsed_centiseconds,
        )
        return jsonify(result), 200

    if mode in {"infinite", "endless"}:
        return jsonify(complete_infinite(user_id)), 200

    return jsonify({"first_completion": False, "coins_awarded": 0}), 200


@game_api_bp.route("/profile/help", methods=["POST"])
@login_required
def use_help():
    user_id = int(session["user_id"])
    database = get_db()
    result = database.execute(
        """
        UPDATE users
        SET coins = coins - ?
        WHERE id = ? AND coins >= ?
        """,
        (HELP_COST, user_id, HELP_COST),
    )

    if result.rowcount != 1:
        database.rollback()
        user = get_user_by_id(user_id)
        if user is None:
            session.clear()
            return jsonify({"error": "Authentication required."}), 401
        return jsonify({
            "error": "You need 20 coins for help",
            "coins": user["coins"],
        }), 409

    database.commit()
    session["walrdlo_active_game_help_used"] = True
    user = get_user_by_id(user_id)
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    return jsonify({
        "message": f"You have used {HELP_COST} coins for help",
        "coins": user["coins"],
    }), 200


@game_api_bp.route("/profile/test-coins", methods=["GET", "POST"])
@login_required
def test_coin_grant():
    if not _test_coin_grant_enabled():
        return jsonify({"error": "Test coin grants are disabled."}), 404

    if request.method == "GET":
        return jsonify({"enabled": True}), 200

    user_id = int(session["user_id"])
    database = get_db()
    result = database.execute(
        "UPDATE users SET coins = coins + ? WHERE id = ?",
        (100, user_id),
    )
    if result.rowcount != 1:
        database.rollback()
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    database.commit()
    user = get_user_by_id(user_id)
    if user is None:
        session.clear()
        return jsonify({"error": "Authentication required."}), 401

    return jsonify({"message": "100 test coins added.", "coins": user["coins"]}), 200
