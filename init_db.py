import sqlite3
from contextlib import closing
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).with_name("planner.db")


def initialize_database(database_path: str | Path = DEFAULT_DB_PATH) -> None:
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(users)").fetchall()
        }
        column_details = {
            row[1]: row
            for row in connection.execute("PRAGMA table_info(users)").fetchall()
        }
        needs_optional_migration = (
            "mobile_number" in column_details
            and bool(column_details["mobile_number"][3])
        ) or (
            "date_of_birth" in column_details
            and bool(column_details["date_of_birth"][3])
        )
        if "users" in {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        } and ("city" in columns or "mobile_number" not in columns or needs_optional_migration):
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute("BEGIN")
            connection.execute(
                """
                CREATE TABLE users_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
                    email TEXT NOT NULL,
                    mobile_number TEXT
                        CHECK(mobile_number IS NULL OR length(mobile_number) <= 32),
                    date_of_birth DATE,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL
                )
                """
            )
            existing_columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(users)").fetchall()
            }
            mobile_expression = (
                "mobile_number" if "mobile_number" in existing_columns else "NULL"
            )
            dob_expression = (
                "date_of_birth" if "date_of_birth" in existing_columns else "NULL"
            )
            connection.execute(
                f"""
                INSERT INTO users_new (
                    id, name, email, mobile_number, date_of_birth,
                    password_salt, password_hash
                )
                SELECT
                    id, name, lower(email), {mobile_expression}, {dob_expression},
                    password_salt, password_hash
                FROM users
                """
            )
            connection.execute("DROP TABLE users")
            connection.execute("ALTER TABLE users_new RENAME TO users")
            connection.execute("COMMIT")
            connection.execute("PRAGMA foreign_keys = ON")

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
                email TEXT NOT NULL,
                mobile_number TEXT
                    CHECK(mobile_number IS NULL OR length(mobile_number) <= 32),
                date_of_birth DATE,
                password_salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email
                ON users(lower(email));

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
