"""Shared pytest fixtures for isolated SQLite WAL database and FastAPI TestClient."""

from collections.abc import Iterator
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.main import create_app


@pytest.fixture()
def test_db_path(tmp_path: Path) -> str:
    """Provide a unique temporary SQLite database path per test."""
    return str(tmp_path / "test_tickets.db")


@pytest.fixture()
def app(test_db_path: str) -> FastAPI:
    """Create a fresh FastAPI application backed by an isolated SQLite WAL DB."""
    return create_app(db_path=test_db_path)


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient wired to the isolated test application."""
    with TestClient(app) as test_client:
        yield test_client
