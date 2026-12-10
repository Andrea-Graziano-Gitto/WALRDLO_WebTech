import sqlite3
from pathlib import Path
from typing import Any, Optional

from flask import current_app, g


ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT_DIR / "schema.sql"


def get_db_path() -> Path:
    configured = current_app.config.get("DATABASE")
    if configured:
        return Path(configured)
    instance_dir = ROOT_DIR / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)
    return instance_dir / "walrdlo.sqlite"


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = get_db_path()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(_error: Optional[BaseException] = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        user_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "email" in user_columns:
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.execute("BEGIN;")
            conn.execute(
                """
                CREATE TABLE users_without_email (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    coins INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                INSERT INTO users_without_email (id, username, password_hash, coins, created_at)
                SELECT id, username, password_hash, coins, created_at
                FROM users
                """
            )
            conn.execute("DROP TABLE users;")
            conn.execute("ALTER TABLE users_without_email RENAME TO users;")
            conn.commit()
            conn.execute("PRAGMA foreign_keys = ON;")
        conn.commit()


def create_user(username: str, password_hash: str) -> int:
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO users (username, password_hash, coins) VALUES (?, ?, 0)",
        (username, password_hash),
    )
    user_id = cursor.lastrowid

    # New accounts start with Level 1 available and Levels 2-10 locked.
    levels = conn.execute("SELECT id, number FROM levels ORDER BY number ASC").fetchall()
    for lvl in levels:
        status = "available" if lvl["number"] == 1 else "locked"
        conn.execute(
            "INSERT INTO user_level_progress (user_id, level_id, status) VALUES (?, ?, ?)",
            (user_id, lvl["id"], status),
        )

    conn.commit()
    return int(user_id)


def delete_user(user_id: int) -> bool:
    conn = get_db()
    cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    return cursor.rowcount > 0


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    conn = get_db()
    row = conn.execute(
        "SELECT id, username, coins, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_user_for_login(identifier: str) -> Optional[dict[str, Any]]:
    conn = get_db()
    row = conn.execute(
        "SELECT id, username, password_hash, coins FROM users WHERE username = ?",
        (identifier,),
    ).fetchone()
    return dict(row) if row else None


def get_levels_for_user(user_id: Optional[int]) -> list[dict[str, Any]]:
    conn = get_db()
    if user_id is None:
        rows = conn.execute(
            """
            SELECT id, number, name, size_label, crowd_label, reward_coins,
                   preview_image, scene_image, scene_json
            FROM levels
            ORDER BY number ASC
            """
        ).fetchall()
        return [
            {
                "id": r["id"],
                "number": r["number"],
                "name": r["name"],
                "size": r["size_label"],
                "crowd": r["crowd_label"],
                "reward": f"+{r['reward_coins']} coins",
                "reward_coins": r["reward_coins"],
                "status": "available" if r["number"] == 1 else "locked",
                "best_time_seconds": None,
                "image": r["preview_image"],
            }
            for r in rows
        ]

    rows = conn.execute(
        """
        SELECT l.id, l.number, l.name, l.size_label, l.crowd_label, l.reward_coins,
               l.preview_image, l.scene_image, l.scene_json,
               COALESCE(p.status, CASE WHEN l.number = 1 THEN 'available' ELSE 'locked' END) AS status,
               p.best_time_seconds
        FROM levels l
        LEFT JOIN user_level_progress p
          ON p.level_id = l.id AND p.user_id = ?
        ORDER BY l.number ASC
        """,
        (user_id,),
    ).fetchall()

    return [
        {
            "id": r["id"],
            "number": r["number"],
            "name": r["name"],
            "size": r["size_label"],
            "crowd": r["crowd_label"],
            "reward": f"+{r['reward_coins']} coins",
            "reward_coins": r["reward_coins"],
            "status": r["status"],
            "best_time_seconds": r["best_time_seconds"],
            "image": r["preview_image"],
        }
        for r in rows
    ]


def get_level_by_id(level_id: int) -> Optional[dict[str, Any]]:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM levels WHERE id = ?",
        (level_id,),
    ).fetchone()
    return dict(row) if row else None


def complete_story_level(user_id: int, level_id: int, elapsed_seconds: int) -> dict[str, Any]:
    conn = get_db()
    level = get_level_by_id(level_id)
    if not level:
        raise ValueError("Level not found")

    progress = conn.execute(
        "SELECT status, best_time_seconds FROM user_level_progress WHERE user_id = ? AND level_id = ?",
        (user_id, level_id),
    ).fetchone()

    first_completion = progress is None or progress["status"] != "completed"
    coins_awarded = int(level["reward_coins"]) if first_completion else 0

    if progress is None:
        conn.execute(
            """
            INSERT INTO user_level_progress (user_id, level_id, status, best_time_seconds, completed_at)
            VALUES (?, ?, 'completed', ?, datetime('now'))
            """,
            (user_id, level_id, elapsed_seconds),
        )
    elif progress["status"] != "completed":
        conn.execute(
            """
            UPDATE user_level_progress
            SET status = 'completed',
                best_time_seconds = ?,
                completed_at = COALESCE(completed_at, datetime('now'))
            WHERE user_id = ? AND level_id = ?
            """,
            (elapsed_seconds, user_id, level_id),
        )

    if coins_awarded > 0:
        conn.execute(
            "UPDATE users SET coins = coins + ? WHERE id = ?",
            (coins_awarded, user_id),
        )

    # Unlock next level if it exists and is currently locked.
    next_level = conn.execute(
        "SELECT id FROM levels WHERE number = ?",
        (level["number"] + 1,),
    ).fetchone()
    if next_level:
        next_progress = conn.execute(
            "SELECT status FROM user_level_progress WHERE user_id = ? AND level_id = ?",
            (user_id, next_level["id"]),
        ).fetchone()
        if next_progress is None:
            conn.execute(
                "INSERT INTO user_level_progress (user_id, level_id, status) VALUES (?, ?, 'available')",
                (user_id, next_level["id"]),
            )
        elif next_progress["status"] == "locked":
            conn.execute(
                "UPDATE user_level_progress SET status = 'available' WHERE user_id = ? AND level_id = ?",
                (user_id, next_level["id"]),
            )

    conn.commit()
    user = get_user_by_id(user_id)
    return {
        "first_completion": first_completion,
        "coins_awarded": coins_awarded,
        "total_coins": user["coins"] if user else 0,
    }


def get_daily_status(user_id: int, daily_date: str) -> Optional[dict[str, Any]]:
    conn = get_db()
    row = conn.execute(
        "SELECT daily_date, seed, best_time_seconds, coins_awarded, completed_at FROM daily_completions WHERE user_id = ? AND daily_date = ?",
        (user_id, daily_date),
    ).fetchone()
    return dict(row) if row else None


def complete_daily(
    user_id: int,
    daily_date: str,
    seed: str,
    elapsed_seconds: int,
    reward_coins: int = 10,
) -> dict[str, Any]:
    conn = get_db()
    existing = get_daily_status(user_id, daily_date)
    first_completion = existing is None
    coins_awarded = reward_coins if first_completion else 0

    if existing is None:
        conn.execute(
            """
            INSERT INTO daily_completions (user_id, daily_date, seed, best_time_seconds, coins_awarded)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, daily_date, seed, elapsed_seconds, coins_awarded),
        )
        conn.execute(
            "UPDATE users SET coins = coins + ? WHERE id = ?",
            (coins_awarded, user_id),
        )

    conn.commit()
    user = get_user_by_id(user_id)
    return {
        "first_completion": first_completion,
        "coins_awarded": coins_awarded,
        "total_coins": user["coins"] if user else 0,
    }


def complete_infinite(user_id: int) -> dict[str, Any]:
    conn = get_db()
    conn.execute(
        "UPDATE users SET coins = coins + ? WHERE id = ?",
        (2, user_id),
    )
    conn.commit()
    user = get_user_by_id(user_id)
    return {
        "coins_awarded": 2,
        "total_coins": user["coins"] if user else 0,
    }
