"""Integration tests for core API endpoints."""
from __future__ import annotations


class TestHealth:
    def test_health_returns_200(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


class TestDashboard:
    def test_dashboard_stats_authenticated(self, client, auth_headers):
        resp = client.get("/api/dashboard/stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "stats" in data

    def test_dashboard_stats_unauthenticated(self, client):
        resp = client.get("/api/dashboard/stats")
        assert resp.status_code == 401

    def test_dashboard_insights_authenticated(self, client, auth_headers):
        resp = client.get("/api/dashboard/insights", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "engagement_trend" in data


class TestInbox:
    def test_inbox_list_authenticated(self, client, auth_headers):
        resp = client.get("/api/inbox", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) > 0  # seeded data

    def test_inbox_unauthenticated(self, client):
        resp = client.get("/api/inbox")
        assert resp.status_code == 401


class TestPosts:
    def test_list_posts(self, client, auth_headers):
        resp = client.get("/api/posts", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_schedule_post(self, client, auth_headers):
        resp = client.post(
            "/api/posts/schedule",
            json={
                "caption": "Test scheduled post",
                "platforms": ["facebook"],
                "scheduled_at": "2026-12-25T10:00:00",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("success") is True

    def test_publish_post(self, client, auth_headers):
        resp = client.post(
            "/api/posts/publish",
            json={
                "caption": "Test publish now",
                "platforms": ["instagram"],
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("success") is True


class TestComposer:
    def test_generate_caption(self, client, auth_headers):
        resp = client.post(
            "/api/composer/generate",
            json={"context": "fashion"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "caption" in data

    def test_suggest_hashtags(self, client, auth_headers):
        resp = client.post(
            "/api/composer/hashtags",
            json={"text": "Summer collection launch"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "hashtags" in data

    def test_rewrite_tone(self, client, auth_headers):
        resp = client.post(
            "/api/composer/rewrite",
            json={"text": "Check out our new product", "tone": "Professional"},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "text" in data or "caption" in data


class TestSettings:
    def test_get_settings(self, client, auth_headers):
        resp = client.get("/api/settings", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "workspace_name" in data
