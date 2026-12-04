"""Jobs router handling job queries, SSE streaming, downloads, and retry actions.

Adheres to Constitution Principle I (Clean Architecture) and Principle V (Observability).
"""

import asyncio
import json
import os
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

router = APIRouter(prefix="/jobs", tags=["Jobs"])


class EventBroadcaster:
    """Thread-safe event broadcaster pushing progress updates to SSE clients."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self) -> AsyncGenerator[ServerSentEvent, None]:
        """Subscribe a new client to the SSE event stream."""
        queue: asyncio.Queue = asyncio.Queue()
        async with self._lock:
            self._subscribers.add(queue)

        # Send initial connected heartbeat
        initial_event = ServerSentEvent(
            event="connected",
            data=json.dumps({"message": "Connected to AWB Extractor event stream"}),
        )
        yield initial_event

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=2.0)
                    yield event
                except TimeoutError:
                    yield ServerSentEvent(comment="keep-alive")
        finally:
            async with self._lock:
                self._subscribers.discard(queue)

    async def broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        """Broadcast an event to all active subscriber queues."""
        event = ServerSentEvent(event=event_type, data=json.dumps(data))
        async with self._lock:
            for queue in list(self._subscribers):
                try:
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    pass


# Singleton broadcaster instance
broadcaster = EventBroadcaster()


@router.get("/stream")
async def stream_job_events(request: Request) -> EventSourceResponse:
    """SSE endpoint streaming real-time stage transitions to browser clients."""
    return EventSourceResponse(broadcaster.subscribe(), ping=0)


@router.get("")
async def list_jobs(
    request: Request,
    status: str | None = Query(
        None,
        description="Filter by status (queued, processing, needs_review, completed, rejected, failed)",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Retrieve a paginated list of all current and historical document jobs."""
    db = getattr(request.app.state, "db", None)
    if not db:
        raise HTTPException(status_code=500, detail="Database manager not initialized")

    jobs, total = db.list_jobs(status=status, limit=limit, offset=offset)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "jobs": jobs,
    }


@router.get("/{job_id}")
async def get_job_detail(request: Request, job_id: str) -> dict[str, Any]:
    """Retrieve detailed status and page classifications for a specific job."""
    db = getattr(request.app.state, "db", None)
    if not db:
        raise HTTPException(status_code=500, detail="Database manager not initialized")

    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    pages = db.get_page_classifications(job_id)
    job["pages"] = pages
    return job


@router.get("/{job_id}/download")
async def download_job_artifact(request: Request, job_id: str) -> FileResponse:
    """Serve the final consolidated JSON output artifact for a completed job."""
    db = getattr(request.app.state, "db", None)
    if not db:
        raise HTTPException(status_code=500, detail="Database manager not initialized")

    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    output_path = job.get("output_file_path")
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(
            status_code=404,
            detail=f"Output artifact for job {job_id} not found or not yet generated",
        )

    filename = Path(output_path).name
    return FileResponse(
        path=output_path,
        media_type="application/json",
        filename=filename,
    )


@router.post("/{job_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_job(request: Request, job_id: str) -> dict[str, Any]:
    """Resume a failed or interrupted document job from its saved checkpoint."""
    db = getattr(request.app.state, "db", None)
    queue = getattr(request.app.state, "queue", None)
    if not db:
        raise HTTPException(status_code=500, detail="Database manager not initialized")

    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if job["status"] == "processing":
        raise HTTPException(
            status_code=409, detail=f"Job {job_id} is already actively processing"
        )

    # Reset status to queued and clear error message
    db.update_job_progress(
        job_id=job_id,
        stage=job.get("current_stage", "extraction"),
        progress=job.get("progress_percentage", 0),
        status="queued",
        error_message="",
    )

    if queue:
        await queue.enqueue_job_id(job_id)

    # Broadcast status change
    await broadcaster.broadcast(
        "job_progress",
        {
            "job_id": job_id,
            "filename": job["filename"],
            "status": "queued",
            "stage": job.get("current_stage", "extraction"),
            "progress": job.get("progress_percentage", 0),
            "message": "Enqueued for retry from checkpoint",
        },
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "current_stage": job.get("current_stage", "extraction"),
        "message": "Job re-enqueued for checkpoint resumption",
        "resumed_from_checkpoint": True,
    }
