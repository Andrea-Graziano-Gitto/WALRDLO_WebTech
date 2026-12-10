import sqlite3
import tempfile
import unittest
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
            json={"mode": "daily", "elapsed_seconds": 120, "seed": "daily-test"},
        )
        replay = self.client.post(
            "/api/game/complete",
            json={"mode": "daily", "elapsed_seconds": 45, "seed": "daily-test"},
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()["coins_awarded"], 10)
        self.assertTrue(first.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["coins_awarded"], 0)
        self.assertFalse(replay.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["total_coins"], 10)

        with sqlite3.connect(self.database) as conn:
            row = conn.execute(
                "SELECT best_time_seconds FROM daily_completions WHERE user_id = 1"
            ).fetchone()
        self.assertEqual(row[0], 120)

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
            json={"mode": "story", "level_id": 1, "elapsed_seconds": 90},
        )
        replay = self.client.post(
            "/api/game/complete",
            json={"mode": "story", "level_id": 1, "elapsed_seconds": 30},
        )

        self.assertEqual(first.get_json()["coins_awarded"], 5)
        self.assertTrue(first.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["coins_awarded"], 0)
        self.assertFalse(replay.get_json()["first_completion"])
        self.assertEqual(replay.get_json()["total_coins"], 5)

        with sqlite3.connect(self.database) as conn:
            row = conn.execute(
                """
                SELECT best_time_seconds
                FROM user_level_progress
                WHERE user_id = 1 AND level_id = 1
                """
            ).fetchone()
        self.assertEqual(row[0], 90)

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
