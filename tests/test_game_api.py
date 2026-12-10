import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from app import create_app


class GeneratedSceneTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(root / "test.sqlite"),
                "GENERATED_MAPS_DIR": str(root / "generated"),
            }
        )
        self.client = self.app.test_client()
        generator_patch = patch(
            "app.game_api.subprocess.run",
            side_effect=self.write_generated_scene,
        )
        self.run_generator = generator_patch.start()
        self.addCleanup(generator_patch.stop)
        self.addCleanup(self.temp_dir.cleanup)

    @staticmethod
    def write_generated_scene(command, **_kwargs):
        seed_mode = command[command.index("--seed-mode") + 1]
        image_path = Path(command[command.index("--output-path") + 1])
        people_path = Path(
            command[command.index("--coordinates-output-path") + 1]
        )
        image_path.write_bytes(b"generated image")
        seed = (
            datetime.now(timezone.utc).date().isoformat()
            if seed_mode == "daily"
            else "random-test-seed"
        )
        people_path.write_text(
            json.dumps({"seed": seed, "people": [{"character": "g1"}]}),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(command, 0)

    def test_daily_map_uses_daily_seed_and_is_reused(self):
        first_response = self.client.get("/api/game/scene?mode=daily")
        second_response = self.client.get("/api/game/scene?mode=daily")

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        first_scene = first_response.get_json()
        second_scene = second_response.get_json()
        self.assertEqual(first_scene["seed"], datetime.now(timezone.utc).date().isoformat())
        self.assertEqual(first_scene["image_url"], second_scene["image_url"])
        self.assertEqual(self.run_generator.call_count, 1)
        self.assertEqual(
            self.run_generator.call_args.args[0][
                self.run_generator.call_args.args[0].index("--seed-mode") + 1
            ],
            "daily",
        )

        image_response = self.client.get(first_scene["image_url"])
        self.assertEqual(image_response.data, b"generated image")

    def test_infinite_mode_generates_a_new_random_map_each_request(self):
        first_response = self.client.get("/api/game/scene?mode=infinite")
        second_response = self.client.get("/api/game/scene?mode=infinite")

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.assertNotEqual(
            first_response.get_json()["image_url"],
            second_response.get_json()["image_url"],
        )
        self.assertEqual(self.run_generator.call_count, 2)
        for call in self.run_generator.call_args_list:
            command = call.args[0]
            self.assertEqual(command[command.index("--seed-mode") + 1], "random")


if __name__ == "__main__":
    unittest.main()
