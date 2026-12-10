import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from werkzeug.security import generate_password_hash


class AuthenticationTests(unittest.TestCase):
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
        self.addCleanup(self.temp_dir.cleanup)

    def test_registration_and_login_use_username_and_password(self):
        registration = self.client.post(
            "/api/auth/register",
            json={"username": "player", "password": "secure-password"},
        )

        self.assertEqual(registration.status_code, 201)
        self.assertEqual(registration.get_json()["user"]["username"], "player")
        self.assertNotIn("email", registration.get_json()["user"])
        self.assertEqual(self.client.get("/api/auth/me").get_json()["user"]["username"], "player")

        self.client.post("/api/auth/logout")
        login = self.client.post(
            "/api/auth/login",
            json={"identifier": "player", "password": "secure-password"},
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.get_json()["user"]["username"], "player")
        self.assertNotIn("email", login.get_json()["user"])

    def test_login_creates_missing_account_and_rejects_wrong_existing_password(self):
        creation = self.client.post(
            "/api/auth/login",
            json={"identifier": "new-player", "password": "secure-password"},
        )

        self.assertEqual(creation.status_code, 201)
        self.assertEqual(creation.get_json()["message"], "Account created.")
        self.assertEqual(creation.get_json()["user"]["username"], "new-player")

        self.client.post("/api/auth/logout")
        wrong_password = self.client.post(
            "/api/auth/login",
            json={"identifier": "new-player", "password": "wrong-password"},
        )
        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(wrong_password.get_json()["error"], "Incorrect password.")

    def test_delete_account_removes_progress_and_ends_session(self):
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
            conn.execute(
                """
                INSERT INTO user_level_progress (user_id, level_id, status)
                VALUES (1, 1, 'completed')
                """
            )
            conn.execute(
                """
                INSERT INTO daily_completions (
                    user_id, daily_date, seed, best_time_seconds, coins_awarded
                )
                VALUES (1, '2026-12-09', 'daily-test', 120, 10)
                """
            )

        response = self.client.delete("/api/auth/account")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.client.get("/api/auth/me").get_json()["user"])
        with sqlite3.connect(self.database) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM user_level_progress").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM daily_completions").fetchone()[0], 0)

    def test_existing_database_migration_removes_email_and_preserves_accounts(self):
        legacy_database = Path(self.temp_dir.name) / "legacy.sqlite"
        with sqlite3.connect(legacy_database) as conn:
            conn.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    coins INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, coins)
                VALUES (?, ?, ?, ?)
                """,
                ("returning-player", "player@example.test", generate_password_hash("password1"), 15),
            )

        legacy_app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(legacy_database),
                "GENERATED_MAPS_DIR": str(Path(self.temp_dir.name) / "generated"),
            }
        )
        legacy_client = legacy_app.test_client()
        login = legacy_client.post(
            "/api/auth/login",
            json={"identifier": "returning-player", "password": "password1"},
        )

        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.get_json()["user"]["coins"], 15)
        with sqlite3.connect(legacy_database) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
            self.assertNotIn("email", columns)
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
