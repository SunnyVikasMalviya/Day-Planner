import os
from datetime import date
from typing import Any

import httpx
import streamlit as st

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


def _navigate(page: str) -> None:
    st.session_state["page"] = page
    st.rerun()


def _signup_page() -> None:
    st.title("Create an account")

    with st.form("signup_form"):
        name = st.text_input("Name")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        mobile_number = st.text_input("Mobile number (optional)")
        include_dob = st.checkbox("Add date of birth")
        dob = (
            st.date_input(
                "Date of birth",
                min_value=date(1900, 1, 1),
                max_value=date.today(),
            )
            if include_dob
            else None
        )
        submitted = st.form_submit_button("Create account", type="primary")

    if submitted:
        if not name.strip():
            st.error("Name is required.")
        elif not email.strip():
            st.error("Email is required.")
        elif not password:
            st.error("Password is required.")
        else:
            try:
                _request_api(
                    "POST",
                    "/users",
                    json={
                        "name": name.strip(),
                        "email": email.strip(),
                        "password": password,
                        "mobile_number": mobile_number.strip() or None,
                        "date_of_birth": dob.isoformat() if dob else None,
                    },
                )
            except PlannerAPIError as error:
                st.error(str(error))
            else:
                st.success("Account created successfully.")
                _navigate("login")

    st.caption("Already have an account?")
    if st.button("Go to login"):
        _navigate("login")


def _login_page() -> None:
    st.title("Login")

    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", type="primary")

    if submitted:
        if not email.strip() or not password:
            st.error("Email and password are required.")
        else:
            try:
                user = _request_api(
                    "POST",
                    "/login",
                    json={"email": email.strip(), "password": password},
                )
            except PlannerAPIError as error:
                st.error(str(error))
            else:
                if not isinstance(user, dict) or not isinstance(user.get("id"), int):
                    st.error("The login response was invalid.")
                else:
                    st.session_state.pop("selected_todo_title", None)
                    st.session_state["user"] = user
                    _navigate("dashboard")

    st.caption("Don't have an account?")
    if st.button("Sign up"):
        _navigate("signup")


def _logout_page() -> None:
    st.session_state.pop("user", None)
    st.session_state.pop("selected_todo_title", None)
    st.title("See you soon")
    if st.button("Login", type="primary"):
        _navigate("login")


def _dashboard_page() -> None:
    user = st.session_state.get("user")
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        _navigate("login")
        return

    user_id = user["id"]

    title_column, user_column = st.columns([10, 1])
    with title_column:
        st.markdown("### :material/calendar_month: Day-Planner")
    with user_column:
        with st.popover(" ", icon=":material/account_circle:", help="User menu"):
            st.markdown(":material/person: Profile")
            if st.button(":material/logout: Logout", use_container_width=True):
                _navigate("logout")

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


def main() -> None:
    st.set_page_config(page_title="Day Planner", page_icon="🗓️")
    if "page" not in st.session_state:
        st.session_state["page"] = "login"

    page = st.session_state["page"]
    if page == "signup":
        _signup_page()
    elif page == "logout":
        _logout_page()
    elif page == "dashboard":
        _dashboard_page()
    else:
        _login_page()


if __name__ == "__main__":
    main()
