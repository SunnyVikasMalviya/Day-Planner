import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).with_name("planner.db")


def initialize_database(database_path: str | Path = DEFAULT_DB_PATH) -> None:
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
                email TEXT NOT NULL,
                city TEXT CHECK(city IS NULL OR length(city) <= 100),
                mobile_number TEXT NOT NULL
                    CHECK(length(mobile_number) BETWEEN 1 AND 32),
                date_of_birth DATE NOT NULL,
                password_salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );

            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL
                    REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0
                    CHECK(completed IN (0, 1))
            );

            CREATE INDEX IF NOT EXISTS idx_todos_user_id
                ON todos(user_id);
            """
        )


if __name__ == "__main__":
    initialize_database()
    print(f"Initialized SQLite database at {DEFAULT_DB_PATH}")
