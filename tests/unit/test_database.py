import os
import tempfile

import pytest

from src.web.database import DatabaseManager


@pytest.fixture
def temp_db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    db = DatabaseManager(db_path=db_path)
    db.init_db()
    yield db

    if os.path.exists(db_path):
        os.remove(db_path)
    wal_file = f"{db_path}-wal"
    if os.path.exists(wal_file):
        os.remove(wal_file)
    shm_file = f"{db_path}-shm"
    if os.path.exists(shm_file):
        os.remove(shm_file)


def test_init_db_wal_mode(temp_db):
    conn = temp_db._get_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode;")
    mode = cursor.fetchone()[0]
    conn.close()
    assert mode.lower() == "wal"


def test_create_and_get_job(temp_db):
    job = temp_db.create_job(
        job_id="test-job-1",
        filename="test.pdf",
        file_path="/output/uploads/test-job-1/test.pdf",
        file_size=1024,
        mime_type="application/pdf",
    )
    assert job["job_id"] == "test-job-1"
    assert job["status"] == "queued"
    assert job["progress_percentage"] == 0

    fetched = temp_db.get_job("test-job-1")
    assert fetched is not None
    assert fetched["filename"] == "test.pdf"
    assert fetched["status"] == "queued"


def test_update_job_progress_and_status(temp_db):
    temp_db.create_job(
        job_id="test-job-2",
        filename="doc2.pdf",
        file_path="/output/uploads/test-job-2/doc2.pdf",
        file_size=2048,
        mime_type="application/pdf",
    )
    temp_db.update_job_progress(
        job_id="test-job-2", stage="extraction", progress=50, status="processing"
    )
    fetched = temp_db.get_job("test-job-2")
    assert fetched["status"] == "processing"
    assert fetched["current_stage"] == "extraction"
    assert fetched["progress_percentage"] == 50


def test_list_jobs_and_filter(temp_db):
    temp_db.create_job("job-1", "doc1.pdf", "/p1", 100, "application/pdf")
    temp_db.create_job("job-2", "doc2.pdf", "/p2", 200, "application/pdf")
    temp_db.update_job_progress("job-2", "completed", 100, status="completed")

    all_jobs, total = temp_db.list_jobs()
    assert total == 2
    assert len(all_jobs) == 2

    completed_jobs, total_completed = temp_db.list_jobs(status="completed")
    assert total_completed == 1
    assert completed_jobs[0]["job_id"] == "job-2"


def test_archive_status_filtering_and_pagination(temp_db):
    # Create jobs with diverse statuses
    for i in range(15):
        jid = f"batch-job-{i}"
        temp_db.create_job(jid, f"file_{i}.pdf", f"/p/{i}", 1024, "application/pdf")
        if i % 3 == 0:
            temp_db.update_job_progress(jid, "review", 80, status="needs_review")
        elif i % 3 == 1:
            temp_db.update_job_progress(jid, "completed", 100, status="completed")
        else:
            temp_db.update_job_progress(jid, "rejected", 100, status="rejected")

    # Filter needs_review
    review_jobs, total_review = temp_db.list_jobs(status="needs_review")
    assert total_review == 5
    assert len(review_jobs) == 5
    assert all(j["status"] == "needs_review" for j in review_jobs)

    # Filter rejected
    rejected_jobs, total_rejected = temp_db.list_jobs(status="rejected")
    assert total_rejected == 5
    assert len(rejected_jobs) == 5
    assert all(j["status"] == "rejected" for j in rejected_jobs)

    # Test pagination: limit 4, offset 0 -> 4 items; offset 4 -> 4 items; offset 12 -> 3 items
    page_1, total = temp_db.list_jobs(limit=4, offset=0)
    assert total == 15
    assert len(page_1) == 4

    page_2, _ = temp_db.list_jobs(limit=4, offset=4)
    assert len(page_2) == 4
    assert page_1[0]["job_id"] != page_2[0]["job_id"]

    page_last, _ = temp_db.list_jobs(limit=4, offset=12)
    assert len(page_last) == 3


def test_page_classifications(temp_db):
    temp_db.create_job("job-page", "multi.pdf", "/p", 500, "application/pdf")
    temp_db.record_page_classification(
        job_id="job-page",
        page_number=1,
        is_awb=True,
        detected_sections_count=5,
        borderline_notice=None,
        page_image_url="/artifacts/job-page/page_1.png",
    )
    pages = temp_db.get_page_classifications("job-page")
    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert pages[0]["is_awb"] is True


def test_review_session_crud(temp_db):
    temp_db.create_job("job-review", "review.pdf", "/p", 300, "application/pdf")
    temp_db.save_review_session(
        session_id="sess-1",
        job_id="job-review",
        page_number=1,
        crop_image_url="/artifacts/job-review/crop.png",
        fields={"awb_number": "123-45678901"},
        missing_fields=[
            {
                "field_name": "shipper_name",
                "field_label": "Shipper Name",
                "reason": "Missing",
            }
        ],
        validation_issues=[{"field": "awb_number", "message": "Invalid check digit"}],
    )
    session = temp_db.get_review_session("job-review")
    assert session is not None
    assert session["fields"]["awb_number"] == "123-45678901"
    assert len(session["missing_fields"]) == 1
    assert session["is_resolved"] is False

    temp_db.resolve_review_session("job-review")
    session_after = temp_db.get_review_session("job-review")
    assert session_after is None
