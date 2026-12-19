import hashlib
import secrets
from datetime import date
from itertools import count

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

app = FastAPI(title="Planner")

_user_ids = count(1)
_users: dict[int, "User"] = {}
_user_password_hashes: dict[int, tuple[bytes, bytes]] = {}
_todo_ids = count(1)
_todos: dict[int, dict[int, "Todo"]] = {}


def _hash_password(password: str) -> tuple[bytes, bytes]:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, 310_000
    )
    return salt, password_hash


class UserCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    city: str | None = Field(default=None, max_length=100)
    mobile_number: str = Field(min_length=1, max_length=32)
    date_of_birth: date
    password: str = Field(min_length=8)


class UserUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    city: str | None = Field(default=None, max_length=100)
    mobile_number: str | None = Field(default=None, min_length=1, max_length=32)
    date_of_birth: date | None = None
    password: str | None = Field(default=None, min_length=8)


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    city: str | None = None
    mobile_number: str
    date_of_birth: date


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
    user_id = next(_user_ids)
    user_fields = user_data.model_dump(exclude={"password"})
    user = User(id=user_id, **user_fields)
    _users[user.id] = user
    _user_password_hashes[user.id] = _hash_password(user_data.password)
    _todos[user.id] = {}
    return user


@app.get("/users", response_model=list[User])
def list_users() -> list[User]:
    return list(_users.values())


@app.get("/users/{user_id}", response_model=User)
def get_user(user_id: int) -> User:
    user = _users.get(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@app.patch("/users/{user_id}", response_model=User)
def update_user(user_id: int, user_data: UserUpdate) -> User:
    user = _users.get(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    updates = user_data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields to update",
        )
    for field in ("name", "email", "mobile_number", "date_of_birth", "password"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null",
            )

    password = updates.pop("password", None)
    if password is not None:
        _user_password_hashes[user_id] = _hash_password(password)
    updated_user = user.model_copy(update=updates)
    _users[user_id] = updated_user
    return updated_user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int) -> Response:
    if user_id not in _users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    del _users[user_id]
    del _user_password_hashes[user_id]
    del _todos[user_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/users/{user_id}/todos",
    response_model=Todo,
    status_code=status.HTTP_201_CREATED,
)
def create_todo(user_id: int, todo_data: TodoCreate) -> Todo:
    if user_id not in _users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    todo = Todo(
        id=next(_todo_ids),
        user_id=user_id,
        **todo_data.model_dump(),
    )
    _todos[user_id][todo.id] = todo
    return todo


@app.get("/users/{user_id}/todos", response_model=list[Todo])
def list_todos(user_id: int) -> list[Todo]:
    if user_id not in _users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return list(_todos[user_id].values())


@app.patch("/users/{user_id}/todos/{todo_id}", response_model=Todo)
def update_todo(user_id: int, todo_id: int, todo_data: TodoUpdate) -> Todo:
    if user_id not in _users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    todo = _todos[user_id].get(todo_id)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Todo not found")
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
    updated_todo = todo.model_copy(update=updates)
    _todos[user_id][todo_id] = updated_todo
    return updated_todo


@app.delete(
    "/users/{user_id}/todos/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_todo(user_id: int, todo_id: int) -> Response:
    if user_id not in _users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if todo_id not in _todos[user_id]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Todo not found")
    del _todos[user_id][todo_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)
