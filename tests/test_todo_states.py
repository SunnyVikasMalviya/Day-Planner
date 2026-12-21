import importlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import init_db

_test_database_directory = tempfile.TemporaryDirectory()
_test_database_path = Path(_test_database_directory.name) / "planner.db"
with patch.object(init_db, "DEFAULT_DB_PATH", _test_database_path):
    main = importlib.import_module("main")


class TodoStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.database_directory.name) / "planner.db"
        self.default_db_path_patch = patch.object(
            main, "DEFAULT_DB_PATH", self.database_path
        )
        self.default_db_path_patch.start()
        init_db.initialize_database(self.database_path)
        self.client = TestClient(main.app)
        response = self.client.post(
            "/users",
            json={
                "name": "Todo Tester",
                "email": "todo-tester@example.com",
                "password": "test-password",
            },
        )
        self.assertEqual(response.status_code, 201)
        self.user_id = response.json()["id"]

    def tearDown(self) -> None:
        self.default_db_path_patch.stop()
        self.database_directory.cleanup()

    def test_todo_state_path_delete_restore_and_timestamp_updates(self) -> None:
        response = self.client.post(
            f"/users/{self.user_id}/todos",
            json={"title": "Track my progress"},
        )
        self.assertEqual(response.status_code, 201)
        todo = response.json()
        todo_id = todo["id"]
        initial_new_at = todo["new_at"]
        self.assertEqual(todo["status"], "NEW")
        self.assertFalse(todo["completed"])

        invalid_transition = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "DONE"},
        )
        self.assertEqual(invalid_transition.status_code, 409)

        todo = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "IN_PROGRESS"},
        ).json()
        first_in_progress_at = todo["in_progress_at"]
        todo = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "DONE"},
        ).json()
        first_done_at = todo["done_at"]
        self.assertEqual(todo["status"], "DONE")
        self.assertTrue(todo["completed"])

        self.assertEqual(
            self.client.delete(
                f"/users/{self.user_id}/todos/{todo_id}"
            ).status_code,
            204,
        )
        deleted_todo = self.client.get(
            f"/users/{self.user_id}/todos"
        ).json()[0]
        self.assertEqual(deleted_todo["status"], "DELETED")
        self.assertIsNotNone(deleted_todo["deleted_at"])
        self.assertEqual(deleted_todo["done_at"], first_done_at)
        invalid_restore = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "IN_PROGRESS"},
        )
        self.assertEqual(invalid_restore.status_code, 409)

        todo = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "NEW"},
        ).json()
        self.assertEqual(todo["status"], "NEW")
        self.assertNotEqual(todo["new_at"], initial_new_at)

        todo = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "IN_PROGRESS"},
        ).json()
        self.assertNotEqual(todo["in_progress_at"], first_in_progress_at)
        todo = self.client.patch(
            f"/users/{self.user_id}/todos/{todo_id}",
            json={"status": "DONE"},
        ).json()
        self.assertNotEqual(todo["done_at"], first_done_at)

    def test_existing_completed_todos_are_migrated(self) -> None:
        legacy_path = Path(self.database_directory.name) / "legacy.db"
        with sqlite3.connect(legacy_path) as connection:
            connection.executescript(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    mobile_number TEXT,
                    date_of_birth DATE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL
                );
                CREATE TABLE todos (
                    id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id),
                    title TEXT NOT NULL,
                    description TEXT,
                    completed INTEGER NOT NULL DEFAULT 0
                );
                INSERT INTO users VALUES (1, 'Tester', 'tester@example.com',
                    NULL, NULL, X'01', X'02');
                INSERT INTO todos VALUES (1, 1, 'Finished', NULL, 1);
                INSERT INTO todos VALUES (2, 1, 'Unfinished', NULL, 0);
                """
            )

        init_db.initialize_database(legacy_path)
        with sqlite3.connect(legacy_path) as connection:
            todos = connection.execute(
                "SELECT status, new_at, done_at FROM todos ORDER BY id"
            ).fetchall()
        self.assertEqual(todos[0][0], "DONE")
        self.assertIsNotNone(todos[0][1])
        self.assertIsNotNone(todos[0][2])
        self.assertEqual(todos[1][0], "NEW")
        self.assertIsNotNone(todos[1][1])
        self.assertIsNone(todos[1][2])


if __name__ == "__main__":
    unittest.main()
