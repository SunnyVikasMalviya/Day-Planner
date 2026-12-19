# Planner API

A minimal FastAPI service for managing users and their todos. User and todo
records are stored in memory, so data is cleared when the application stops.

Passwords are accepted at user creation and update, but only salted password
hashes are retained; password values are never included in API responses.

## Run

```bash
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

Open <http://127.0.0.1:8000/docs> for interactive API documentation.

## Endpoints

- `POST /users` — create a user; returns `201 Created`
- `GET /users` — list users
- `GET /users/{user_id}` — retrieve one user; returns `404` if it does not exist
- `PATCH /users/{user_id}` — update a user's supplied fields
- `DELETE /users/{user_id}` — delete a user and their todos
- `POST /users/{user_id}/todos` — add a todo for a user
- `GET /users/{user_id}/todos` — list a user's todos
- `PATCH /users/{user_id}/todos/{todo_id}` — update a todo owned by that user
- `DELETE /users/{user_id}/todos/{todo_id}` — delete a todo owned by that user

User creation requires a name, email, mobile number, date of birth, and password.
City is optional. User-scoped todo routes associate each todo with its user ID.
Authentication is not implemented, so a `user_id` in a route is not proof of
the caller's identity.

Example request:

```json
{
  "name": "Ada Lovelace",
  "email": "ada@example.com",
  "mobile_number": "+44123456789",
  "date_of_birth": "1815-12-10",
  "password": "replace-with-a-secure-password"
}
```
