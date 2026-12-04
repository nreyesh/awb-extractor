import json

import pytest
from fastapi.testclient import TestClient

from src.web.app import create_app
from src.web.database import DatabaseManager
from src.web.queue import JobQueueManager


@pytest.fixture
def integration_app(tmp_path):
    db_path = str(tmp_path / "integration_jobs.db")
    db = DatabaseManager(db_path=db_path)
    db.init_db()

    checkpointer_path = str(tmp_path / "integration_checkpoints.db")
    queue = JobQueueManager(db=db, max_workers=1, checkpointer_path=checkpointer_path)

    app = create_app(db=db, queue=queue)
    with TestClient(app) as client:
        client.app.state.db = db
        client.app.state.queue = queue
        yield client, db, queue


def test_upload_unsupported_file_rejected(integration_app):
    client, _, _ = integration_app
    files = [
        ("files", ("malicious.exe", b"binarycontent", "application/x-msdownload")),
    ]
    response = client.post("/api/documents/upload", files=files)
    assert response.status_code == 400
    assert "Unsupported file format" in response.json().get("detail", "")


def test_upload_single_valid_pdf(integration_app):
    client, db, _ = integration_app
    pdf_bytes = b"%PDF-1.4 sample content"
    files = [
        ("files", ("frankfurt_sample.pdf", pdf_bytes, "application/pdf")),
    ]
    response = client.post("/api/documents/upload", files=files)
    assert response.status_code == 202
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    job = data[0]
    assert job["filename"] == "frankfurt_sample.pdf"
    assert job["status"] == "queued"
    assert job["progress_percentage"] == 0

    # Verify job persisted in DB
    db_job = db.get_job(job["job_id"])
    assert db_job is not None
    assert db_job["filename"] == "frankfurt_sample.pdf"
    assert db_job["status"] == "queued"


def test_upload_batch_multiple_files(integration_app):
    client, _, _ = integration_app
    files = [
        ("files", ("awb_1.pdf", b"%PDF-1.4 file 1", "application/pdf")),
        ("files", ("awb_2.png", b"\x89PNG\r\n\x1a\n file 2", "image/png")),
    ]
    response = client.post("/api/documents/upload", files=files)
    assert response.status_code == 202
    data = response.json()
    assert len(data) == 2
    assert {d["filename"] for d in data} == {"awb_1.pdf", "awb_2.png"}


def test_download_completed_job_artifact(integration_app, tmp_path):
    client, db, _ = integration_app
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "frankfurt.json"
    json_path.write_text(
        json.dumps({"airline_prefix": "020", "awb_number": "12345675"})
    )

    db.create_job(
        job_id="job-download-test",
        filename="frankfurt.pdf",
        file_path=str(json_path),
        file_size=100,
        mime_type="application/pdf",
    )
    db.update_job_progress(
        job_id="job-download-test",
        stage="completed",
        progress=100,
        status="completed",
        output_file_path=str(json_path),
    )

    response = client.get("/api/jobs/job-download-test/download")
    assert response.status_code == 200
    assert response.headers.get("content-type") == "application/json"
    downloaded_data = response.json()
    assert downloaded_data["airline_prefix"] == "020"


@pytest.mark.asyncio
async def test_get_async_sqlite_checkpointer(tmp_path):
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    from src.graph.workflow import get_async_sqlite_checkpointer

    db_path = str(tmp_path / "checkpointer_test.db")
    saver = await get_async_sqlite_checkpointer(db_path)
    try:
        assert isinstance(saver, AsyncSqliteSaver)
        config = {"configurable": {"thread_id": "thread-1"}}
        t = await saver.aget_tuple(config)
        assert t is None
    finally:
        await saver.conn.close()


@pytest.mark.asyncio
async def test_job_queue_async_checkpointer_processing(tmp_path):
    from unittest.mock import MagicMock, patch

    db_path = str(tmp_path / "async_jobs.db")
    db = DatabaseManager(db_path=db_path)
    db.init_db()

    checkpointer_path = str(tmp_path / "async_checkpoints.db")
    queue = JobQueueManager(db=db, max_workers=1, checkpointer_path=checkpointer_path)

    sample_doc = tmp_path / "sample.pdf"
    sample_doc.write_bytes(b"%PDF-1.4 sample")

    db.create_job(
        job_id="test-job-async-1",
        filename="sample.pdf",
        file_path=str(sample_doc),
        file_size=len(sample_doc.read_bytes()),
        mime_type="application/pdf",
    )

    mock_graph = MagicMock()

    async def mock_astream(initial_input, config=None):
        yield {"triage": {"is_rejected": False}}
        yield {"persist": {"is_completed": True}}

    async def mock_aget_state(config):
        state = MagicMock()
        state.values = {
            "page_classifications": [
                {"page_number": 1, "is_awb": True, "detected_sections_count": 5}
            ],
            "output_file_path": str(tmp_path / "output.json"),
            "waybills": [{"airline_prefix": "020", "awb_number": "12345675"}],
        }
        return state

    mock_graph.astream = mock_astream
    mock_graph.aget_state = mock_aget_state

    with patch("src.web.queue.create_awb_graph", return_value=mock_graph):
        await queue._process_job("test-job-async-1")

    job = db.get_job("test-job-async-1")
    assert job["status"] == "completed"
    assert job["progress_percentage"] == 100

    await queue.stop()
