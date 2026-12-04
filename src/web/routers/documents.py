"""Document upload and ingestion router.

Adheres to Constitution Principle I (Clean Architecture) and Principle V (Local Data Boundary).
Saves all uploads strictly under `./output/uploads/<job_id>/`.
"""

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Request, UploadFile, status

from src.web.routers.jobs import broadcaster

router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
}
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50MB


@router.post("/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
) -> list[dict[str, Any]]:
    """Upload one or more PDF or image files to initiate batch transcription."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files uploaded",
        )

    db = getattr(request.app.state, "db", None)
    queue = getattr(request.app.state, "queue", None)
    if not db:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database manager not initialized",
        )

    # Pre-validate all uploaded files before persisting
    for file in files:
        filename = file.filename or "unknown"
        ext = Path(filename).suffix.lower()
        if (
            ext not in ALLOWED_EXTENSIONS
            and file.content_type not in ALLOWED_MIME_TYPES
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}' for file '{filename}'. Supported formats: PDF, PNG, JPG, JPEG, TIFF.",
            )

    job_summaries: list[dict[str, Any]] = []

    for file in files:
        filename = file.filename or f"upload_{uuid.uuid4().hex[:8]}"
        content = await file.read()
        file_size = len(content)

        if file_size > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File '{filename}' exceeds maximum allowable size of 50MB ({file_size} bytes).",
            )

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Uploaded file '{filename}' is empty.",
            )

        job_id = str(uuid.uuid4())
        upload_dir = Path("./output/uploads") / job_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_dest = upload_dir / filename

        with open(file_dest, "wb") as f:
            f.write(content)

        mime_type = file.content_type or "application/octet-stream"

        # Persist job record in SQLite
        job = db.create_job(
            job_id=job_id,
            filename=filename,
            file_path=str(file_dest.resolve()),
            file_size=file_size,
            mime_type=mime_type,
        )

        # Enqueue for background worker
        if queue:
            await queue.enqueue_job_id(job_id)

        # Broadcast initial queued event via SSE
        await broadcaster.broadcast(
            "job_progress",
            {
                "job_id": job_id,
                "filename": filename,
                "status": "queued",
                "stage": "upload",
                "progress": 0,
                "message": "File received and enqueued for transcription",
            },
        )

        job_summaries.append(
            {
                "job_id": job["job_id"],
                "filename": job["filename"],
                "file_size": job["file_size"],
                "status": job["status"],
                "current_stage": job["current_stage"],
                "progress_percentage": job["progress_percentage"],
                "created_at": job["created_at"],
            }
        )

    return job_summaries
