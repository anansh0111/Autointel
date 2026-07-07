"""
Thin wrapper around the AutoIntel Motors backend API. Centralizes the base URL,
auth header injection, and error handling so pages don't repeat requests boilerplate.
"""
import os
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


def _headers():
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def login(username: str, password: str) -> bool:
    try:
        resp = requests.post(
            f"{API_BASE_URL}/api/auth/login",
            data={"username": username, "password": password},
            timeout=10,
        )
        if resp.status_code == 200:
            body = resp.json()
            st.session_state["access_token"] = body["access_token"]
            st.session_state["role"] = body["role"]
            st.session_state["username"] = username
            return True
        return False
    except requests.exceptions.ConnectionError:
        st.error(f"Cannot reach the API at {API_BASE_URL}. Is the backend running?")
        return False


def is_authenticated() -> bool:
    return "access_token" in st.session_state


def logout():
    for key in ["access_token", "role", "username"]:
        st.session_state.pop(key, None)


def get(path: str, params: dict | None = None):
    try:
        resp = requests.get(f"{API_BASE_URL}{path}", headers=_headers(), params=params, timeout=30)
        if resp.status_code == 401:
            logout()
            st.warning("Session expired — please log in again.")
            st.stop()
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error(f"Cannot reach the API at {API_BASE_URL}. Is the backend running?")
        st.stop()
    except requests.exceptions.HTTPError as e:
        st.error(f"API error on {path}: {e}")
        st.stop()
