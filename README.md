# Planner API

A minimal FastAPI service for managing users and their todos. User and todo
records are stored in the SQLite database `planner.db`, located next to the
Python files. The app creates the database tables automatically when it starts.

Passwords are accepted at user creation and update, but only salted password
hashes are retained; password values are never included in API responses.

## Run

```bash
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

To initialize the database manually, run:

```bash
python init_db.py
```

The initializer is safe to run more than once.

Open <http://127.0.0.1:8000/docs> for interactive API documentation.

## Streamlit dashboard

Start the API as described above, then run the dashboard in another terminal:

```bash
streamlit run streamlit_app.py
```

The dashboard uses the FastAPI service for all user and task operations. The
API URL defaults to `http://127.0.0.1:8000`; set `PLANNER_API_URL` if it runs
elsewhere. Until sign-in is implemented, it creates and uses a `Demo User`
account for dashboard tasks. The header includes a calendar icon, the
Day-Planner name, and a user menu with Profile and Logout entries; these menu
entries are display-only because sign-in is not implemented. Enter a task in
the top field and select the plus button to add it; selecting a task displays
its title in an alert.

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
City is optional. Passwords must be at least 8 characters. User update requests
may include any subset of the user fields; an omitted city is unchanged, and
setting it to `null` clears it.

Todo creation requires a `title`; `description` is optional and `completed`
defaults to `false`. Todo updates accept any subset of `title`, `description`,
and `completed`. Deleting a user also deletes their todos from the database.

User-scoped todo routes associate each todo with its user ID. Authentication is
not implemented, so a `user_id` in a route is not proof of the caller's
identity.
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

Example todo request:

```json
{
  "title": "Review project plan",
  "description": "Check the milestones for next week"
}
```
