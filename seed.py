import sqlite3
from pathlib import Path

from app.database import ROOT_DIR, init_db


LEVELS_SEED = [
    (1, 1, "Quiet Harbor", "Size 15x15", "Crowd Low", 5),
    (2, 2, "Sunny Square", "Size 15x15", "Crowd Low", 5),
    (3, 3, "Market Street", "Size 15x15", "Crowd Medium", 5),
    (4, 4, "Old Station", "Size 15x15", "Crowd Medium", 5),
    (5, 5, "Canal District", "Size 15x15", "Crowd Medium", 5),
    (6, 6, "Central Park", "Size 20x20", "Crowd High", 10),
    (7, 7, "Friendly City", "Size 20x20", "Crowd High", 10),
    (8, 8, "Neon Crossing", "Size 20x20", "Crowd High", 10),
    (9, 9, "Grand Terminal", "Size 25x25", "Crowd Extreme", 15),
    (10, 10, "Skyline Plaza", "Size 25x25", "Crowd Extreme", 20),
]


def seed_database() -> None:
    db_path = ROOT_DIR / "instance" / "walrdlo.sqlite"
    init_db(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        for lvl_id, number, name, size_label, crowd_label, reward in LEVELS_SEED:
            conn.execute(
                """
                INSERT INTO levels (
                    id, number, name, size_label, crowd_label, reward_coins,
                    preview_image, scene_image, scene_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    number = excluded.number,
                    name = excluded.name,
                    size_label = excluded.size_label,
                    crowd_label = excluded.crowd_label,
                    reward_coins = excluded.reward_coins,
                    preview_image = excluded.preview_image,
                    scene_image = excluded.scene_image,
                    scene_json = excluded.scene_json
                """,
                (
                    lvl_id,
                    number,
                    name,
                    size_label,
                    crowd_label,
                    reward,
                    f"/assets/levels/{lvl_id}_x0.2.png",
                    f"/assets/levels/{lvl_id}.png",
                    f"/assets/levels/{lvl_id}.json",
                ),
            )
        conn.commit()
    print(f"Database initialized and seeded at {db_path}")


if __name__ == "__main__":
    seed_database()
