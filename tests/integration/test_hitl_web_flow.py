import pytest
from fastapi.testclient import TestClient

from src.web.app import create_app
from src.web.database import DatabaseManager


@pytest.fixture
def hitl_client(tmp_path):
    db_path = str(tmp_path / "hitl_test.db")
    db = DatabaseManager(db_path=db_path)
    db.init_db()

    app = create_app(db=db)
    with TestClient(app) as client:
        client.app.state.db = db
        yield client, db


def test_get_review_session_not_found(hitl_client):
    client, _ = hitl_client
    response = client.get("/api/jobs/non-existent/review")
    assert response.status_code == 404


def test_get_review_session_success(hitl_client):
    client, db = hitl_client
    db.create_job(
        job_id="job-hitl-1",
        filename="problematic.pdf",
        file_path="/output/uploads/job-hitl-1/problematic.pdf",
        file_size=2048,
        mime_type="application/pdf",
    )
    db.update_job_progress(
        job_id="job-hitl-1",
        stage="review",
        progress=90,
        status="needs_review",
    )
    db.save_review_session(
        session_id="sess-hitl-1",
        job_id="job-hitl-1",
        page_number=1,
        crop_image_url="/artifacts/job-hitl-1/crops/header.png",
        fields={
            "airline_prefix": "020",
            "awb_number": "12345675",
            "shipper_name": "",
            "shipper_address": "123 Cargo Way",
            "shipper_country": "DE",
            "consignee_name": "Global Freight",
            "consignee_address": "456 Terminal Rd",
            "consignee_country": "US",
        },
        missing_fields=[
            {
                "field_name": "shipper_name",
                "field_label": "Shipper Name",
                "reason": "Missing mandatory field",
            }
        ],
        validation_issues=[
            {"field": "shipper_name", "message": "Shipper Name cannot be blank"}
        ],
    )

    response = client.get("/api/jobs/job-hitl-1/review")
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "job-hitl-1"
    assert data["fields"]["airline_prefix"] == "020"
    assert len(data["missing_fields"]) == 1
    assert data["missing_fields"][0]["field_name"] == "shipper_name"


def test_validate_field_awb_check_digit(hitl_client):
    client, _ = hitl_client
    # 020-12345675 is valid Modulo-7 check digit: 1234567 % 7 = 5
    response = client.post(
        "/api/jobs/test-job/validate-field",
        json={"field_name": "awb_number", "value": "12345675"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True

    # 12345676 is invalid (check digit 6 != 5)
    invalid_resp = client.post(
        "/api/jobs/test-job/validate-field",
        json={"field_name": "awb_number", "value": "12345676"},
    )
    assert invalid_resp.status_code == 200
    invalid_data = invalid_resp.json()
    assert invalid_data["is_valid"] is False
    assert "check digit" in invalid_data.get("error_message", "").lower()


def test_submit_review_approval(hitl_client, tmp_path):
    client, db = hitl_client
    db.create_job(
        job_id="job-hitl-approve",
        filename="review_sample.pdf",
        file_path="/output/uploads/job-hitl-approve/review_sample.pdf",
        file_size=2048,
        mime_type="application/pdf",
    )
    db.update_job_progress(
        job_id="job-hitl-approve",
        stage="review",
        progress=90,
        status="needs_review",
    )
    db.save_review_session(
        session_id="sess-approve",
        job_id="job-hitl-approve",
        page_number=1,
        crop_image_url="/artifacts/job-hitl-approve/crop.png",
        fields={
            "airline_prefix": "020",
            "awb_number": "12345675",
            "shipper_name": "",
            "shipper_address": "123 Cargo Way",
            "shipper_country": "DE",
            "consignee_name": "Global Freight",
            "consignee_address": "456 Terminal Rd",
            "consignee_country": "US",
        },
        missing_fields=[
            {
                "field_name": "shipper_name",
                "field_label": "Shipper Name",
                "reason": "Missing",
            }
        ],
        validation_issues=[{"field": "shipper_name", "message": "Missing"}],
    )

    # Operator injects shipper_name and approves
    payload = {
        "injected_fields": {"shipper_name": "Lufthansa Cargo AG"},
        "action": "approve",
    }
    response = client.post("/api/jobs/job-hitl-approve/review", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["job_id"] == "job-hitl-approve"

    # Confirm database job status updated to completed
    updated_job = db.get_job("job-hitl-approve")
    assert updated_job["status"] == "completed"
    assert updated_job["progress_percentage"] == 100
    assert updated_job["output_file_path"] is not None

    # Confirm review session is marked resolved
    session = db.get_review_session("job-hitl-approve")
    assert session is None  # unresolved session is None
