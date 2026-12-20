import hashlib
import hmac
import secrets
import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from datetime import date

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from init_db import DEFAULT_DB_PATH, initialize_database

initialize_database(DEFAULT_DB_PATH)
app = FastAPI(title="Planner")


def _hash_password(password: str) -> tuple[bytes, bytes]:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, 310_000
    )
    return salt, password_hash


@contextmanager
def _database_connection() -> Generator[sqlite3.Connection, None, None]:
    with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection


def _get_user(connection: sqlite3.Connection, user_id: int) -> "User":
    row = connection.execute(
        "SELECT id, name, email, mobile_number, date_of_birth "
        "FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return User.model_validate(dict(row))


def _verify_password(
    password: str, password_salt: bytes, password_hash: bytes
) -> bool:
    candidate_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), password_salt, 310_000
    )
    return hmac.compare_digest(candidate_hash, password_hash)


def _get_todo(connection: sqlite3.Connection, user_id: int, todo_id: int) -> "Todo":
    row = connection.execute(
        "SELECT id, user_id, title, description, completed "
        "FROM todos WHERE user_id = ? AND id = ?",
        (user_id, todo_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Todo not found",
        )
    return Todo.model_validate(dict(row))


class UserCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    mobile_number: str | None = Field(default=None, max_length=32)
    date_of_birth: date | None = None
    password: str = Field(min_length=1)


class UserUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    mobile_number: str | None = Field(default=None, min_length=1, max_length=32)
    date_of_birth: date | None = None
    password: str | None = Field(default=None, min_length=1)


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    mobile_number: str | None = None
    date_of_birth: date | None = None


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1)


class TodoCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: str | None = None


class TodoUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    completed: bool | None = None


class Todo(BaseModel):
    id: int
    user_id: int
    title: str
    description: str | None = None
    completed: bool = False


@app.post("/users", response_model=User, status_code=status.HTTP_201_CREATED)
def create_user(user_data: UserCreate) -> User:
    salt, password_hash = _hash_password(user_data.password)
    with _database_connection() as connection:
        try:
            cursor = connection.execute(
                """
                INSERT INTO users (
                    name, email, mobile_number, date_of_birth,
                    password_salt, password_hash
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_data.name,
                    str(user_data.email).lower(),
                    user_data.mobile_number,
                    (
                        user_data.date_of_birth.isoformat()
                        if user_data.date_of_birth is not None
                        else None
                    ),
                    salt,
                    password_hash,
                ),
            )
        except sqlite3.IntegrityError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            ) from error
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return the new user ID")
        return _get_user(connection, cursor.lastrowid)


@app.post("/login", response_model=User)
def login(login_data: LoginRequest) -> User:
    with _database_connection() as connection:
        row = connection.execute(
            """
            SELECT id, name, email, mobile_number, date_of_birth,
                   password_salt, password_hash
            FROM users
            WHERE lower(email) = lower(?)
            """,
            (str(login_data.email).lower(),),
        ).fetchone()
        if row is None or not _verify_password(
            login_data.password, row["password_salt"], row["password_hash"]
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password. Please sign up if you do not have an account.",
            )
        return _get_user(connection, row["id"])


@app.get("/users", response_model=list[User])
def list_users() -> list[User]:
    with _database_connection() as connection:
        rows = connection.execute(
            "SELECT id, name, email, mobile_number, date_of_birth "
            "FROM users ORDER BY id"
        ).fetchall()
        return [User.model_validate(dict(row)) for row in rows]


@app.get("/users/{user_id}", response_model=User)
def get_user(user_id: int) -> User:
    with _database_connection() as connection:
        return _get_user(connection, user_id)


@app.patch("/users/{user_id}", response_model=User)
def update_user(user_id: int, user_data: UserUpdate) -> User:
    with _database_connection() as connection:
        _get_user(connection, user_id)
        updates = user_data.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No fields to update",
            )
        for field in ("name", "email", "password"):
            if field in updates and updates[field] is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{field} cannot be null",
                )

        password = updates.pop("password", None)
        if "email" in updates:
            updates["email"] = str(updates["email"]).lower()
        if "date_of_birth" in updates:
            updates["date_of_birth"] = (
                updates["date_of_birth"].isoformat()
                if updates["date_of_birth"] is not None
                else None
            )
        if password is not None:
            salt, password_hash = _hash_password(password)
            updates["password_salt"] = salt
            updates["password_hash"] = password_hash
        assignments = ", ".join(f"{field} = ?" for field in updates)
        connection.execute(
            f"UPDATE users SET {assignments} WHERE id = ?",
            (*updates.values(), user_id),
        )
        return _get_user(connection, user_id)


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int) -> Response:
    with _database_connection() as connection:
        cursor = connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/users/{user_id}/todos",
    response_model=Todo,
    status_code=status.HTTP_201_CREATED,
)
def create_todo(user_id: int, todo_data: TodoCreate) -> Todo:
    with _database_connection() as connection:
        _get_user(connection, user_id)
        cursor = connection.execute(
            "INSERT INTO todos (user_id, title, description) VALUES (?, ?, ?)",
            (user_id, todo_data.title, todo_data.description),
        )
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return the new todo ID")
        return _get_todo(connection, user_id, cursor.lastrowid)


@app.get("/users/{user_id}/todos", response_model=list[Todo])
def list_todos(user_id: int) -> list[Todo]:
    with _database_connection() as connection:
        _get_user(connection, user_id)
        rows = connection.execute(
            "SELECT id, user_id, title, description, completed "
            "FROM todos WHERE user_id = ? ORDER BY id",
            (user_id,),
        ).fetchall()
        return [Todo.model_validate(dict(row)) for row in rows]


@app.patch("/users/{user_id}/todos/{todo_id}", response_model=Todo)
def update_todo(user_id: int, todo_id: int, todo_data: TodoUpdate) -> Todo:
    with _database_connection() as connection:
        _get_user(connection, user_id)
        _get_todo(connection, user_id, todo_id)
        updates = todo_data.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No fields to update",
            )
        for field in ("title", "completed"):
            if field in updates and updates[field] is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"{field} cannot be null",
                )
        if "completed" in updates:
            updates["completed"] = int(updates["completed"])
        assignments = ", ".join(f"{field} = ?" for field in updates)
        connection.execute(
            f"UPDATE todos SET {assignments} WHERE user_id = ? AND id = ?",
            (*updates.values(), user_id, todo_id),
        )
        return _get_todo(connection, user_id, todo_id)


@app.delete(
    "/users/{user_id}/todos/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_todo(user_id: int, todo_id: int) -> Response:
    with _database_connection() as connection:
        _get_user(connection, user_id)
        cursor = connection.execute(
            "DELETE FROM todos WHERE user_id = ? AND id = ?",
            (user_id, todo_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Todo not found",
            )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
