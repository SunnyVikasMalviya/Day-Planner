import os
import secrets
from typing import Any

import httpx
import streamlit as st

DEMO_USER_EMAIL = "dayplanner-demo@example.com"
API_BASE_URL = os.environ.get("PLANNER_API_URL", "http://127.0.0.1:8000").rstrip("/")


class PlannerAPIError(Exception):
    pass


def _request_api(method: str, path: str, **kwargs: Any) -> Any:
    try:
        response = httpx.request(
            method,
            f"{API_BASE_URL}{path}",
            timeout=10.0,
            **kwargs,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        try:
            body = error.response.json()
            detail = (
                body.get("detail", error.response.text)
                if isinstance(body, dict)
                else body
            )
        except ValueError:
            detail = error.response.text
        raise PlannerAPIError(
            f"Planner API returned {error.response.status_code}: {detail}"
        ) from error
    except httpx.RequestError as error:
        raise PlannerAPIError(
            f"Could not connect to the Planner API at {API_BASE_URL}. "
            "Start the API and try again."
        ) from error

    if response.status_code == 204:
        return None
    return response.json()


def _get_or_create_demo_user_id() -> int:
    users = _request_api("GET", "/users")
    if not isinstance(users, list):
        raise PlannerAPIError("Planner API returned an invalid user list.")

    demo_user = next(
        (
            user
            for user in users
            if isinstance(user, dict) and user.get("email") == DEMO_USER_EMAIL
        ),
        None,
    )
    if demo_user is None:
        demo_user = _request_api(
            "POST",
            "/users",
            json={
                "name": "Demo User",
                "email": DEMO_USER_EMAIL,
                "mobile_number": "0000000000",
                "date_of_birth": "2000-01-01",
                "password": secrets.token_urlsafe(32),
            },
        )
    if not isinstance(demo_user, dict) or not isinstance(demo_user.get("id"), int):
        raise PlannerAPIError("Planner API returned an invalid demo user.")
    return demo_user["id"]


def _list_todos(user_id: int) -> list[tuple[int, str]]:
    todos = _request_api("GET", f"/users/{user_id}/todos")
    if not isinstance(todos, list):
        raise PlannerAPIError("Planner API returned an invalid task list.")

    result = []
    for todo in todos:
        if (
            not isinstance(todo, dict)
            or not isinstance(todo.get("id"), int)
            or not isinstance(todo.get("title"), str)
        ):
            raise PlannerAPIError("Planner API returned an invalid task.")
        result.append((todo["id"], todo["title"]))
    return result


def _add_todo(user_id: int, title: str) -> None:
    _request_api(
        "POST",
        f"/users/{user_id}/todos",
        json={"title": title},
    )


def main() -> None:
    st.set_page_config(page_title="Day Planner", page_icon="🗓️")
    try:
        user_id = _get_or_create_demo_user_id()
    except PlannerAPIError as error:
        st.error(str(error))
        st.stop()

    title_column, user_column = st.columns([10, 1])
    with title_column:
        st.markdown("### :material/calendar_month: Day-Planner")
    with user_column:
        with st.popover(" ", icon=":material/account_circle:", help="User menu"):
            st.markdown(":material/person: Profile")
            st.markdown(":material/logout: Logout")

    with st.form("add_todo", clear_on_submit=True):
        input_column, button_column = st.columns([8, 1])
        with input_column:
            title = st.text_input(
                "New task",
                placeholder="Add a task...",
                label_visibility="collapsed",
            )
        with button_column:
            submitted = st.form_submit_button(
                "+",
                help="Add task",
                type="primary",
                use_container_width=True,
            )

    if submitted:
        cleaned_title = title.strip()
        if cleaned_title:
            try:
                _add_todo(user_id, cleaned_title)
            except PlannerAPIError as error:
                st.error(str(error))
                st.stop()
        else:
            st.error("Enter a task title before adding it.")

    try:
        todos = _list_todos(user_id)
    except PlannerAPIError as error:
        st.error(str(error))
        st.stop()

    st.subheader("Tasks")
    if not todos:
        st.caption("Your tasks will appear here.")
    else:
        for todo_id, todo_title in todos:
            if st.button(todo_title, key=f"todo_{todo_id}", use_container_width=True):
                st.session_state["selected_todo_title"] = todo_title

    selected_title = st.session_state.get("selected_todo_title")
    if selected_title:
        st.info(selected_title)


if __name__ == "__main__":
    main()
