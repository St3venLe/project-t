"""Shared test fixtures for the Project T backend.

Uses an in-memory SQLite database so tests don't touch
the development database.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure the backend package is importable
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Force test configuration before any application code imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-change-me"
os.environ["AI_MOCK"] = "true"
os.environ["DEBUG"] = "false"

from fastapi.testclient import TestClient
from app.config import Settings, settings as app_settings
from app.main import app
from app.storage.db import connect as init_db


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Return a test Settings singleton."""
    return Settings()


@pytest.fixture
def client(test_settings: Settings, monkeypatch) -> TestClient:
    """Return a TestClient backed by an in-memory database.

    Seeds the database with the default demo user and workspace.
    """
    # Override the module-level settings used by route handlers
    monkeypatch.setattr("app.config.settings", test_settings)

    # Ensure the in-memory DB is initialised with tables and seed data
    db = init_db(test_settings.database_url)

    return TestClient(app)


@pytest.fixture
def auth_token(client: TestClient) -> str:
    """Log in as the demo user and return a valid JWT."""
    resp = client.post("/api/auth/login", json={"email": "ava@acme.studio", "password": "demo"})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    data = resp.json()
    assert data["success"], f"Login returned success=False: {data}"
    return data["token"]


@pytest.fixture
def auth_headers(auth_token: str) -> dict:
    """Bearer Authorization header with a valid token."""
    return {"Authorization": f"Bearer {auth_token}"}
