"""Unit and integration tests for Phase 1 backend."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database.session import SessionLocal, init_db
from app.database.models import PublishingSetting, AutomationState


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as test_client:
        yield test_client


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "InstaFlow"


def test_dashboard_stats(client):
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_videos" in data
    assert "published_videos" in data
    assert "pending_videos" in data
    assert "failed_videos" in data
    assert "automation_status" in data
    assert data["daily_publishing_limit"] == 2
    assert data["first_post_time"] == "12:00"
    assert data["second_post_time"] == "19:00"


def test_settings_endpoints(client):
    # GET settings
    get_res = client.get("/api/settings")
    assert get_res.status_code == 200
    assert get_res.json()["timezone"] == "Asia/Kolkata"

    # PATCH settings
    patch_res = client.patch("/api/settings", json={"daily_limit": 3})
    assert patch_res.status_code == 200
    assert patch_res.json()["settings"]["daily_limit"] == 3

    # Reset back to 2
    client.patch("/api/settings", json={"daily_limit": 2})


def test_queue_endpoints(client):
    response = client.get("/api/queue")
    assert response.status_code == 200
    data = response.json()
    assert "queue" in data
    assert "automation" in data
