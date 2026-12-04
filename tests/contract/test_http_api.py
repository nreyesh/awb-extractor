import json

import pytest
from fastapi.testclient import TestClient

from src.web.app import create_app
from src.web.database import DatabaseManager
from src.web.routers.jobs import broadcaster


@pytest.fixture
def client(tmp_path):
    db_path = str(tmp_path / "test_jobs.db")
    db = DatabaseManager(db_path=db_path)
    db.init_db()
    app = create_app(db=db)
    with TestClient(app) as test_client:
        test_client.app.state.db = db
        yield test_client


def test_get_jobs_empty(client):
    response = client.get("/api/jobs")
    assert response.status_code == 200
    data = response.json()
    assert "jobs" in data
    assert "total" in data
    assert data["total"] == 0
    assert data["jobs"] == []


def test_get_job_not_found(client):
    response = client.get("/api/jobs/non-existent-id")
    assert response.status_code == 404


def test_get_job_detail(client):
    db: DatabaseManager = client.app.state.db
    db.create_job(
        job_id="test-job-123",
        filename="frankfurt.pdf",
        file_path="/output/uploads/test-job-123/frankfurt.pdf",
        file_size=5000,
        mime_type="application/pdf",
    )
    db.record_page_classification(
        job_id="test-job-123",
        page_number=1,
        is_awb=True,
        detected_sections_count=5,
        borderline_notice=None,
        page_image_url="/artifacts/frankfurt/page_1.png",
    )

    response = client.get("/api/jobs/test-job-123")
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "test-job-123"
    assert data["filename"] == "frankfurt.pdf"
    assert len(data["pages"]) == 1
    assert data["pages"][0]["is_awb"] is True


def test_sse_route_registration(client):
    assert str(client.app.url_path_for("stream_job_events")) == "/api/jobs/stream"


def test_root_serves_spa_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")


def test_sse_broadcaster_event_stream():
    import asyncio

    async def _test():
        gen = broadcaster.subscribe()
        first_event = await gen.__anext__()
        assert first_event.event == "connected"
        data = json.loads(first_event.data)
        assert "Connected" in data.get("message", "")
        await gen.aclose()

    asyncio.run(_test())


def test_get_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["web_server_status"] == "healthy"
    assert "fastmcp_status" in data
    assert "output_dir_writable" in data
    assert data["output_dir_writable"] is True
