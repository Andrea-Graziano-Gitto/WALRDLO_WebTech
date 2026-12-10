import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app import create_app


class ProgressRewardTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "test.sqlite"
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(self.database),
                "GENERATED_MAPS_DIR": str(Path(self.temp_dir.name) / "generated"),
            }
        )
        self.client = self.app.test_client()
        self.client.post(
            "/api/auth/register",
            json={"username": "player", "password": "secure-password"},
        )
        self.addCleanup(self.temp_dir.cleanup)

    def test_daily_awards_ten_coins_and_keeps_first_completion_time(self):
        first = self.client.post(
            "/api/game/complete",
            json={
                "mode": "daily",
                "elapsed_seconds": 120,
                "elapsed_centiseconds": 12045,
                "seed": "daily-test",
            },
        )
        replay = self.client.post(
            "/api/game/complete",
            json={
                "mode": "daily",
                "elapsed_seconds": 45,
                "elapsed_centiseconds": 4500,
                "seed": "daily-test",
            },
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()["coins_awarded"], 10)
        self.assertTrue(first.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["coins_awarded"], 0)
        self.assertFalse(replay.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["total_coins"], 10)

        with sqlite3.connect(self.database) as conn:
            row = conn.execute(
                """
                SELECT best_time_seconds, best_time_centiseconds
                FROM daily_completions
                WHERE user_id = 1
                """
            ).fetchone()
        self.assertEqual(row, (120, 12045))

    def test_daily_leaderboard_uses_saved_times_in_ascending_order(self):
        daily_date = datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.database) as conn:
            conn.executemany(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                [("zebra", "hash"), ("alpha", "hash")],
            )
            users = {
                username: user_id
                for user_id, username in conn.execute(
                    "SELECT id, username FROM users"
                )
            }
            conn.executemany(
                """
                INSERT INTO daily_completions (
                    user_id, daily_date, seed, best_time_seconds,
                    best_time_centiseconds, coins_awarded
                )
                VALUES (?, ?, 'daily-test', ?, ?, 10)
                """,
                [
                    (users["player"], daily_date, 42, 4200),
                    (users["zebra"], daily_date, 18, 1855),
                    (users["alpha"], daily_date, 18, 1845),
                ],
            )

        response = self.client.get("/api/leaderboard/daily")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["date"], daily_date)
        self.assertEqual(
            payload["entries"],
            [
                {"username": "alpha", "time_centiseconds": 1845},
                {"username": "zebra", "time_centiseconds": 1855},
                {"username": "player", "time_centiseconds": 4200},
            ],
        )

    def test_story_replay_keeps_first_completion_time_and_reward(self):
        with sqlite3.connect(self.database) as conn:
            conn.execute(
                """
                INSERT INTO levels (
                    id, number, name, size_label, crowd_label, reward_coins,
                    preview_image, scene_image, scene_json
                )
                VALUES (1, 1, 'Test Level', 'Small', 'Low', 5, '', '', '')
                """
            )

        first = self.client.post(
            "/api/game/complete",
            json={
                "mode": "story",
                "level_id": 1,
                "elapsed_seconds": 90,
                "elapsed_centiseconds": 9055,
            },
        )
        replay = self.client.post(
            "/api/game/complete",
            json={
                "mode": "story",
                "level_id": 1,
                "elapsed_seconds": 30,
                "elapsed_centiseconds": 3050,
            },
        )

        self.assertEqual(first.get_json()["coins_awarded"], 5)
        self.assertTrue(first.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["coins_awarded"], 0)
        self.assertFalse(replay.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["total_coins"], 5)

        with sqlite3.connect(self.database) as conn:
            row = conn.execute(
                """
                SELECT best_time_seconds, best_time_centiseconds
                FROM user_level_progress
                WHERE user_id = 1 AND level_id = 1
                """
            ).fetchone()
        self.assertEqual(row, (90, 9055))

        levels = self.client.get("/api/levels").get_json()["levels"]
        self.assertEqual(levels[0]["best_time_centiseconds"], 9055)

    def test_endless_completion_awards_two_coins(self):
        first = self.client.post(
            "/api/game/complete",
            json={"mode": "infinite", "elapsed_seconds": 60},
        )
        second = self.client.post(
            "/api/game/complete",
            json={"mode": "infinite", "elapsed_seconds": 75},
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()["coins_awarded"], 2)
        self.assertEqual(second.get_json()["coins_awarded"], 2)
        self.assertEqual(second.get_json()["total_coins"], 4)


if __name__ == "__main__":
    unittest.main()
