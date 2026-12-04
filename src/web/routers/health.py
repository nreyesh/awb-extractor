"""System diagnostics and operational healthcheck API router."""

import os
from pathlib import Path

import httpx
from fastapi import APIRouter, Request
from pydantic import BaseModel

from src.config.settings import settings

router = APIRouter(prefix="/health", tags=["Health"])


class SystemHealthResponse(BaseModel):
    web_server_status: str
    fastmcp_status: str
    fastmcp_url: str
    fastmcp_pid: int | None = None
    gemini_api_configured: bool
    output_dir_writable: bool
    active_workers: int
    queued_jobs_count: int


@router.get("", response_model=SystemHealthResponse)
async def get_system_health(request: Request) -> SystemHealthResponse:
    """Return live system operational diagnostics and microservice connectivity."""
    db = getattr(request.app.state, "db", None)
    queue = getattr(request.app.state, "queue", None)
    supervisor = getattr(request.app.state, "supervisor", None)

    # 1. FastMCP status
    fastmcp_url = settings.fastmcp_url
    fastmcp_pid = supervisor.pid if supervisor else None
    fastmcp_status = "disconnected"

    try:
        async with httpx.AsyncClient(timeout=1.0) as client:
            resp = await client.get(settings.fastmcp_health_url)
            if resp.status_code in (
                200,
                400,
                404,
                405,
                406,
            ):  # Any HTTP response indicates server listening
                fastmcp_status = "connected"
    except Exception:
        fastmcp_status = "disconnected"

    # 2. Gemini API configuration check
    gemini_key = os.environ.get("GEMINI_API_KEY") or getattr(
        settings, "GEMINI_API_KEY", None
    )
    gemini_configured = bool(gemini_key and len(gemini_key) > 5)

    # 3. Output directory writable check
    output_dir = Path("./output")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_writable = os.access(output_dir, os.W_OK)

    # 4. Queue / Worker stats
    queued_count = 0
    active_workers = 1
    if db:
        _, count = db.list_jobs(status="queued")
        queued_count = count
    if queue and hasattr(queue, "max_concurrency"):
        active_workers = queue.max_concurrency

    return SystemHealthResponse(
        web_server_status="healthy",
        fastmcp_status=fastmcp_status,
        fastmcp_url=fastmcp_url,
        fastmcp_pid=fastmcp_pid,
        gemini_api_configured=gemini_configured,
        output_dir_writable=output_writable,
        active_workers=active_workers,
        queued_jobs_count=queued_count,
    )
