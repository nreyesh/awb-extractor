"""Asynchronous Job Queue and Controlled Concurrency Worker Pool.

Orchestrates background document transcription through the LangGraph pipeline,
streams real-time stage progress via SSE, persists graph checkpoints for fault tolerance,
and handles Human-in-the-Loop review pausing.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from src.graph.workflow import create_awb_graph, get_async_sqlite_checkpointer
from src.web.database import DatabaseManager
from src.web.routers.jobs import broadcaster

logger = logging.getLogger("job_queue")


class JobQueueManager:
    """Manages asynchronous document processing with bounded concurrency (1-2 workers)."""

    def __init__(
        self,
        db: DatabaseManager,
        max_workers: int = 1,
        checkpointer_path: str = "./output/checkpoints.db",
        checkpointer: AsyncSqliteSaver | None = None,
    ) -> None:
        self.db = db
        self.max_workers = max_workers
        self.checkpointer_path = checkpointer_path
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_tasks: list[asyncio.Task] = []
        self._running = False
        self._checkpointer: AsyncSqliteSaver | None = checkpointer

    async def _ensure_checkpointer(self) -> AsyncSqliteSaver:
        """Lazily initialize or return the AsyncSqliteSaver checkpointer instance."""
        if self._checkpointer is None:
            self._checkpointer = await get_async_sqlite_checkpointer(
                self.checkpointer_path
            )
        return self._checkpointer

    async def start(self) -> None:
        """Start the background worker pool."""
        if self._running:
            return
        await self._ensure_checkpointer()
        self._running = True
        for i in range(self.max_workers):
            task = asyncio.create_task(self._worker_loop(i), name=f"awb-worker-{i}")
            self._worker_tasks.append(task)
        logger.info("JobQueueManager started with %d workers", self.max_workers)

    async def stop(self) -> None:
        """Cancel and terminate all active worker tasks."""
        self._running = False
        for task in self._worker_tasks:
            task.cancel()
        if self._worker_tasks:
            await asyncio.gather(*self._worker_tasks, return_exceptions=True)
        self._worker_tasks.clear()
        if self._checkpointer is not None and hasattr(self._checkpointer, "conn"):
            try:
                await self._checkpointer.conn.close()
            except Exception:
                pass
            self._checkpointer = None
        logger.info("JobQueueManager stopped")

    async def enqueue_job_id(self, job_id: str) -> None:
        """Enqueue a job ID for background processing."""
        await self._queue.put(job_id)
        logger.info("Enqueued job: %s (queue size: %d)", job_id, self._queue.qsize())

    def get_stats(self) -> dict[str, Any]:
        """Return real-time queue diagnostic statistics."""
        return {
            "active_workers": len([t for t in self._worker_tasks if not t.done()]),
            "queued_jobs_count": self._queue.qsize(),
            "max_workers": self.max_workers,
        }

    async def _worker_loop(self, worker_id: int) -> None:
        """Continuous worker execution loop."""
        logger.info("Worker %d listening for jobs", worker_id)
        while self._running:
            try:
                job_id = await self._queue.get()
            except asyncio.CancelledError:
                break

            try:
                await self._process_job(job_id)
            except Exception:
                logger.exception("Unexpected error processing job %s", job_id)
            finally:
                self._queue.task_done()

    async def _process_job(self, job_id: str) -> None:
        """Process an individual document job with checkpointer recovery and stage updates."""
        job = self.db.get_job(job_id)
        if not job:
            logger.error("Job %s not found in database", job_id)
            return

        # Check if already completed or active
        if job["status"] in ("completed", "rejected"):
            logger.info(
                "Job %s already in terminal state %s, skipping", job_id, job["status"]
            )
            return

        logger.info("Starting processing for job %s (%s)", job_id, job["filename"])

        # Update initial processing state
        self.db.update_job_progress(
            job_id=job_id,
            stage="triage",
            progress=15,
            status="processing",
        )
        await broadcaster.broadcast(
            "job_progress",
            {
                "job_id": job_id,
                "filename": job["filename"],
                "status": "processing",
                "stage": "triage",
                "progress": 15,
                "message": "Initiating layout triage and page classification",
            },
        )

        checkpointer = await self._ensure_checkpointer()
        graph = create_awb_graph(checkpointer=checkpointer)
        config = cast(RunnableConfig, {"configurable": {"thread_id": job_id}})

        # Retry loop for transient failures (up to 2 retries)
        max_retries = 2
        attempt = 0
        last_error: Exception | None = None

        while attempt <= max_retries:
            try:
                # Check if checkpoint exists
                checkpoint_tuple = await checkpointer.aget_tuple(config)
                is_resuming = (
                    checkpoint_tuple is not None
                    and checkpoint_tuple.checkpoint is not None
                )

                if is_resuming:
                    logger.info("Resuming job %s from checkpoint node", job_id)
                    initial_input = None
                else:
                    initial_input = {
                        "document_path": job["file_path"],
                        "document_name": job["filename"],
                        "thread_id": job_id,
                    }

                # Stream graph node execution
                async for event in graph.astream(initial_input, config=config):
                    node_name = (
                        next(iter(event.keys()))
                        if isinstance(event, dict) and event
                        else "unknown"
                    )

                    # Map node transitions to progress percentages
                    stage_map = {
                        "triage": ("triage", 30),
                        "crop": ("cropping", 50),
                        "extract": ("extraction", 70),
                        "validate": ("validation", 85),
                        "assemble": ("assembly", 95),
                        "persist": ("persistence", 100),
                    }
                    if node_name in stage_map:
                        stage, prog = stage_map[node_name]
                        self.db.update_job_progress(
                            job_id=job_id, stage=stage, progress=prog
                        )
                        await broadcaster.broadcast(
                            "job_progress",
                            {
                                "job_id": job_id,
                                "filename": job["filename"],
                                "status": "processing",
                                "stage": stage,
                                "progress": prog,
                            },
                        )

                # Fetch final state from checkpoint
                final_state = (await graph.aget_state(config)).values

                # Record page classifications if available
                page_results = final_state.get("page_classifications", [])
                awb_count = 0
                for p in page_results:
                    if isinstance(p, dict):
                        is_awb = p.get("is_awb", False)
                        if is_awb:
                            awb_count += 1
                        self.db.record_page_classification(
                            job_id=job_id,
                            page_number=p.get("page_number", 1),
                            is_awb=is_awb,
                            detected_sections_count=p.get("detected_sections_count", 0),
                            borderline_notice=p.get("borderline_notice"),
                            page_image_url=p.get("page_image_url", ""),
                        )

                # Check for Non-AWB rejection
                if final_state.get("is_rejected") or (page_results and awb_count == 0):
                    self.db.update_job_progress(
                        job_id=job_id,
                        stage="completed",
                        progress=100,
                        status="rejected",
                        total_pages=len(page_results),
                        awb_pages_count=0,
                        error_message="Document classified as Non-AWB (< 5 required sections detected).",
                    )
                    await broadcaster.broadcast(
                        "job_progress",
                        {
                            "job_id": job_id,
                            "filename": job["filename"],
                            "status": "rejected",
                            "stage": "completed",
                            "progress": 100,
                            "message": "Rejected: No valid Air Waybill layouts discovered",
                        },
                    )
                    return

                # Check for Human-in-the-Loop review pause
                if final_state.get("awaiting_hitl") or final_state.get("needs_review"):
                    missing = final_state.get("missing_fields", [])
                    issues = final_state.get("validation_issues", [])
                    fields = final_state.get("transcribed_fields", {})
                    crop_url = final_state.get("crop_image_url", "")

                    self.db.save_review_session(
                        session_id=f"sess-{job_id}",
                        job_id=job_id,
                        page_number=final_state.get("current_page", 1),
                        crop_image_url=crop_url,
                        fields=fields,
                        missing_fields=missing,
                        validation_issues=issues,
                    )
                    self.db.update_job_progress(
                        job_id=job_id,
                        stage="review",
                        progress=90,
                        status="needs_review",
                    )
                    await broadcaster.broadcast(
                        "job_progress",
                        {
                            "job_id": job_id,
                            "filename": job["filename"],
                            "status": "needs_review",
                            "stage": "review",
                            "progress": 90,
                            "message": "Human-in-the-Loop review required for unvalidated fields",
                        },
                    )
                    return

                # Successful completion
                output_file = (
                    final_state.get("output_file_path")
                    or f"./output/{Path(job['filename']).stem}.json"
                )
                waybill_count = len(final_state.get("waybills", [])) or 1
                self.db.update_job_progress(
                    job_id=job_id,
                    stage="completed",
                    progress=100,
                    status="completed",
                    total_pages=len(page_results) or 1,
                    awb_pages_count=awb_count or 1,
                    waybill_count=waybill_count,
                    output_file_path=output_file,
                )
                await broadcaster.broadcast(
                    "job_progress",
                    {
                        "job_id": job_id,
                        "filename": job["filename"],
                        "status": "completed",
                        "stage": "completed",
                        "progress": 100,
                        "total_pages": len(page_results) or 1,
                        "awb_pages_count": awb_count or 1,
                        "waybill_count": waybill_count,
                        "output_file_path": output_file,
                        "message": "Transcription complete and validated",
                    },
                )
                logger.info("Job %s completed successfully", job_id)
                return

            except Exception as exc:
                last_error = exc
                attempt += 1
                logger.warning(
                    "Job %s attempt %d/%d failed with error: %s",
                    job_id,
                    attempt,
                    max_retries + 1,
                    exc,
                )
                if attempt <= max_retries:
                    # Exponential backoff before retry from checkpoint
                    await asyncio.sleep(2**attempt)

        # Retries exhausted -> mark as failed
        err_msg = str(last_error) if last_error else "Unknown execution error"
        self.db.update_job_progress(
            job_id=job_id,
            stage=job.get("current_stage", "extraction"),
            progress=job.get("progress_percentage", 50),
            status="failed",
            error_message=err_msg,
        )
        await broadcaster.broadcast(
            "job_progress",
            {
                "job_id": job_id,
                "filename": job["filename"],
                "status": "failed",
                "stage": job.get("current_stage", "extraction"),
                "progress": job.get("progress_percentage", 50),
                "error_message": err_msg,
                "message": f"Processing failed: {err_msg}",
            },
        )
        logger.error("Job %s permanently failed: %s", job_id, err_msg)
