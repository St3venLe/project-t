"""Tests for authentication: login, register, me, logout, refresh."""
from __future__ import annotations

import pytest


class TestLogin:
    def test_login_with_valid_credentials(self, client):
        """Login with the seeded demo user should succeed."""
        resp = client.post(
            "/api/auth/login",
            json={"email": "ava@acme.studio", "password": "demo"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data.get("token")

    def test_login_with_wrong_password(self, client):
        """Wrong password returns success=False."""
        resp = client.post(
            "/api/auth/login",
            json={"email": "ava@acme.studio", "password": "wrong"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
        assert "error" in data or data.get("error")

    def test_login_with_nonexistent_user(self, client):
        """Non-existent user returns success=False."""
        resp = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "demo"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False

    def test_login_sets_auth_cookie(self, client):
        """Login should set an httpOnly auth_token cookie."""
        resp = client.post(
            "/api/auth/login",
            json={"email": "ava@acme.studio", "password": "demo"},
        )
        # TestClient captures cookies
        assert "auth_token" in resp.cookies


class TestRegister:
    def test_register_new_user(self, client):
        """Registering a new user should succeed and return a token."""
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Test User",
                "email": "test@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data.get("token")

    def test_register_duplicate_email(self, client):
        """Registering with an existing email should fail with 409."""
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Test User 2",
                "email": "ava@acme.studio",  # already exists
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        assert resp.status_code == 409

    def test_register_password_mismatch(self, client):
        """Password mismatch should fail with 400."""
        resp = client.post(
            "/api/auth/register",
            json={
                "name": "Test User",
                "email": "unique@example.com",
                "password": "password123",
                "confirm_password": "different",
            },
        )
        assert resp.status_code == 400


class TestMe:
    def test_me_with_valid_token(self, client, auth_headers):
        """GET /me with valid token returns user profile."""
        resp = client.get("/api/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("user")
        assert data["user"]["name"] == "Ava Lin"

    def test_me_without_token(self, client):
        """GET /me without token returns 401."""
        resp = client.get("/api/auth/me")
        assert resp.status_code == 401

    def test_me_with_invalid_token(self, client):
        """GET /me with invalid token returns 401."""
        resp = client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 401


class TestLogout:
    def test_logout(self, client):
        """Logout should return success."""
        resp = client.post("/api/auth/logout")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
