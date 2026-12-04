"""API Router for Human-in-the-Loop (HITL) Review and Field Correction."""

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from src.models.validation import validate_iata_awb_number
from src.web.database import DatabaseManager
from src.web.routers.jobs import broadcaster

logger = logging.getLogger("review_router")

router = APIRouter(prefix="/jobs", tags=["review"])


class ValidateFieldRequest(BaseModel):
    field_name: str
    value: str


class ValidateFieldResponse(BaseModel):
    is_valid: bool
    error_message: str | None = None


class SubmitReviewRequest(BaseModel):
    injected_fields: dict[str, Any] = Field(default_factory=dict)
    action: str = Field(default="approve", description="'approve' or 'reject'")


@router.get("/{job_id}/review")
async def get_review_session(request: Request, job_id: str) -> dict[str, Any]:
    """Retrieve the unresolved review session for a job."""
    db: DatabaseManager = getattr(request.app.state, "db", None) or DatabaseManager()
    session = db.get_review_session(job_id)
    if not session:
        raise HTTPException(
            status_code=404, detail=f"No active review session found for job '{job_id}'"
        )
    return session


@router.post("/{job_id}/validate-field", response_model=ValidateFieldResponse)
async def validate_field(
    request: Request, job_id: str, payload: ValidateFieldRequest
) -> ValidateFieldResponse:
    """Validate a single waybill field inline using IATA rules or Pydantic models."""
    field_name = payload.field_name.strip()
    value = payload.value.strip()

    if field_name == "awb_number":
        is_valid, err_msg = validate_iata_awb_number(value)
        return ValidateFieldResponse(is_valid=is_valid, error_message=err_msg)

    if field_name == "airline_prefix":
        if len(value) == 3 and value.isdigit():
            return ValidateFieldResponse(is_valid=True)
        return ValidateFieldResponse(
            is_valid=False, error_message="Airline prefix must be exactly 3 digits."
        )

    # Required text fields
    if not value:
        return ValidateFieldResponse(
            is_valid=False,
            error_message=f"{field_name.replace('_', ' ').title()} cannot be empty.",
        )

    return ValidateFieldResponse(is_valid=True)


@router.post("/{job_id}/review")
async def submit_review(
    request: Request, job_id: str, payload: SubmitReviewRequest
) -> dict[str, Any]:
    """Apply operator review injection, finalize waybill record, and update job status."""
    db: DatabaseManager = getattr(request.app.state, "db", None) or DatabaseManager()
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    session = db.get_review_session(job_id)
    action = payload.action.lower().strip()

    if action == "reject":
        db.resolve_review_session(job_id)
        db.update_job_progress(
            job_id=job_id,
            stage="rejected",
            progress=100,
            status="rejected",
            error_message="Rejected by operator during review",
        )
        await broadcaster.broadcast(
            "job_progress",
            {
                "job_id": job_id,
                "stage": "rejected",
                "progress": 100,
                "status": "rejected",
                "message": "Waybill rejected by operator",
            },
        )
        return {"success": True, "job_id": job_id, "status": "rejected"}

    # Approve action
    fields = dict(session.get("fields", {})) if session else {}
    fields.update(payload.injected_fields)

    # Mark review session as resolved
    db.resolve_review_session(job_id)

    # Persist consolidated JSON artifact into output/
    output_dir = Path("./output")
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(job.get("filename", f"{job_id}.pdf")).stem
    output_path = output_dir / f"{stem}.json"

    # Assemble shipment record
    final_output = {
        "document_name": job.get("filename", f"{job_id}.pdf"),
        "total_pages": job.get("total_pages", 1),
        "awb_pages_count": job.get("awb_pages_count", 1),
        "waybills": [
            {
                "waybill_id": f"AWB-{fields.get('airline_prefix', '000')}-{fields.get('awb_number', '00000000')}",
                "waybill_type": "MAWB",
                "validation_status": "USER_INJECTED",
                "info_section": fields,
                "validation_issues": [],
            }
        ],
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2)

    db.update_job_progress(
        job_id=job_id,
        stage="completed",
        progress=100,
        status="completed",
        output_file_path=str(output_path),
        waybill_count=1,
    )

    await broadcaster.broadcast(
        "job_progress",
        {
            "job_id": job_id,
            "stage": "completed",
            "progress": 100,
            "status": "completed",
            "message": "Waybill approved and finalized by operator",
        },
    )

    return {
        "success": True,
        "job_id": job_id,
        "status": "completed",
        "output_file_path": str(output_path),
    }
