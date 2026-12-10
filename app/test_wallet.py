import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class WalletApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "walrdlo.sqlite"
        self.app = create_app(
            {
                "DATABASE": str(self.database_path),
                "SECRET_KEY": "test-secret-key",
                "TESTING": True,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temporary_directory.cleanup()

    def register_user(self):
        return self.client.post(
            "/api/auth/register",
            json={"username": "player", "password": "secure1"},
        )

    def set_coins(self, coins):
        with sqlite3.connect(str(self.database_path)) as database:
            database.execute("UPDATE users SET coins = ?", (coins,))

    def test_help_requires_authentication(self):
        response = self.client.post("/api/profile/help")
        self.assertEqual(response.status_code, 401)

    def test_user_response_contains_database_balance(self):
        response = self.register_user()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["user"]["coins"], 0)

    def test_help_spends_twenty_coins(self):
        self.register_user()
        self.set_coins(25)

        response = self.client.post("/api/profile/help")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"message": "You have used 20 coins for help", "coins": 5},
        )

    def test_help_blocks_rewards_for_the_started_game(self):
        self.register_user()
        self.set_coins(100)
        self.client.post("/api/game/start", json={"mode": "daily", "seed": "test-seed"})
        self.client.post("/api/profile/help")

        response = self.client.post(
            "/api/game/complete",
            json={"mode": "daily", "seed": "test-seed", "elapsed_seconds": 60},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "first_completion": False,
                "coins_awarded": 0,
                "total_coins": 80,
                "rewards_blocked": True,
            },
        )
        with sqlite3.connect(str(self.database_path)) as database:
            completion_count = database.execute(
                "SELECT COUNT(*) FROM daily_completions"
            ).fetchone()[0]
        self.assertEqual(completion_count, 0)

    def test_help_rejects_insufficient_balance_without_charging(self):
        self.register_user()
        self.set_coins(19)

        response = self.client.post("/api/profile/help")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(),
            {
                "error": "You don't have enough coins for help",
                "coins": 19,
            },
        )

    def test_test_coin_grant_is_disabled_by_default(self):
        self.register_user()

        response = self.client.post("/api/profile/test-coins")

        self.assertEqual(response.status_code, 404)

    def test_test_coin_grant_requires_authentication(self):
        self.app.config["ENABLE_TEST_COIN_GRANT"] = True

        response = self.client.post("/api/profile/test-coins")

        self.assertEqual(response.status_code, 401)

    def test_test_coin_grant_adds_one_hundred_coins_when_enabled(self):
        self.register_user()
        self.app.config["ENABLE_TEST_COIN_GRANT"] = True

        enabled_response = self.client.get("/api/profile/test-coins")
        grant_response = self.client.post("/api/profile/test-coins")

        self.assertEqual(enabled_response.status_code, 200)
        self.assertEqual(enabled_response.get_json(), {"enabled": True})
        self.assertEqual(grant_response.status_code, 200)
        self.assertEqual(
            grant_response.get_json(),
            {"message": "100 test coins added.", "coins": 100},
        )


if __name__ == "__main__":
    unittest.main()
