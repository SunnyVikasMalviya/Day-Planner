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
elsewhere. The app opens on the login page. After login, the header includes a
calendar icon, the Day-Planner name, and a user menu with Profile and Logout
entries. Enter a task in the top field and select the plus button to add it;
selecting a task displays its title in an alert. The alert is cleared when you
log out or sign in to another account.

## Endpoints

- `POST /users` — create a user; returns `201 Created`
- `POST /login` — authenticate by email and password
- `GET /users` — list users
- `GET /users/{user_id}` — retrieve one user; returns `404` if it does not exist
- `PATCH /users/{user_id}` — update a user's supplied fields
- `DELETE /users/{user_id}` — delete a user and their todos
- `POST /users/{user_id}/todos` — add a todo for a user
- `GET /users/{user_id}/todos` — list a user's todos
- `PATCH /users/{user_id}/todos/{todo_id}` — update a todo owned by that user,
  including valid status transitions
- `DELETE /users/{user_id}/todos/{todo_id}` — mark a todo owned by that user
  as deleted

User creation requires a name, email, and password. Mobile number and date of
birth are optional. User update requests may include any subset of the user
fields; setting mobile number or date of birth to `null` clears it.

Todo creation requires a `title`; `description` is optional. New todos start in
`NEW`. Todo updates accept any subset of `title`, `description`, and
`status`; status changes follow `NEW > IN_PROGRESS > DONE`. Any state can be
changed to `DELETED`, and deleted todos can only be restored to `NEW`. Deleting
a todo through its endpoint marks it `DELETED` rather than removing it; deleted
todos remain in the list. Each todo includes `new_at`, `in_progress_at`,
`done_at`, and `deleted_at` timestamps, which are updated whenever it enters
the corresponding state. The `completed` response field remains as a
compatibility field derived from status. Deleting a user still deletes their
todos from the database.

The dashboard displays a status capsule and provides controls to advance,
delete, or restore each todo. Completed todos retain a disabled completion
indicator; deleted todos are greyed out and can be restored.

User-scoped todo routes associate each todo with its user ID. The Streamlit app
stores the authenticated user in session state; API todo routes remain scoped
by the user ID passed in each route.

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
