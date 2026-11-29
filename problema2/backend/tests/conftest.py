"""Shared fixtures. Tests run against the real dataset, built from the archive when missing."""

import sqlite3
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import DB_PATH
from app.main import app
from scripts.build_db import ensure_database


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    ensure_database(DB_PATH)


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def raw() -> Iterator[sqlite3.Connection]:
    """Direct connection to the base tables, for cross-checking the API against raw SQL."""
    conn = sqlite3.connect(DB_PATH)
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def get(client: TestClient):
    """GET an API path and return the parsed JSON, failing on a non-200 response."""

    def fetch(path: str, **params) -> dict:
        response = client.get(f"/api{path}", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    return fetch
