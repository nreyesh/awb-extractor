"""SQLite persistence manager for jobs, page classifications, and review sessions.

Adheres to Constitution Principle I (OOP & DRY) and Principle V (Local Data Boundary).
Operates in Write-Ahead Logging (WAL) mode for local concurrent access.
"""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class DatabaseManager:
    """Manages SQLite persistence with WAL mode for jobs and review sessions."""

    def __init__(self, db_path: str = "./output/jobs.db") -> None:
        self.db_path = db_path
        # Ensure parent directory exists
        parent = Path(self.db_path).parent
        parent.mkdir(parents=True, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        """Create and configure a SQLite connection with WAL mode and foreign keys."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.execute("PRAGMA synchronous = NORMAL;")
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.close()
        return conn

    def init_db(self) -> None:
        """Initialize database schema with tables and indexes."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                mime_type TEXT NOT NULL,
                status TEXT CHECK(status IN ('queued', 'processing', 'needs_review', 'completed', 'rejected', 'failed')) DEFAULT 'queued',
                current_stage TEXT NOT NULL DEFAULT 'upload',
                progress_percentage INTEGER NOT NULL DEFAULT 0,
                total_pages INTEGER NOT NULL DEFAULT 0,
                awb_pages_count INTEGER NOT NULL DEFAULT 0,
                waybill_count INTEGER NOT NULL DEFAULT 0,
                output_file_path TEXT,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC);
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS page_classifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                is_awb BOOLEAN NOT NULL,
                detected_sections_count INTEGER NOT NULL,
                borderline_notice TEXT,
                page_image_url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(job_id, page_number)
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS review_sessions (
                session_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                crop_image_url TEXT NOT NULL,
                fields_json TEXT NOT NULL,
                missing_fields_json TEXT NOT NULL,
                validation_issues_json TEXT NOT NULL,
                is_resolved BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_review_job ON review_sessions(job_id, is_resolved);
        """)

        conn.commit()
        conn.close()

    def create_job(
        self,
        job_id: str,
        filename: str,
        file_path: str,
        file_size: int,
        mime_type: str,
    ) -> dict[str, Any]:
        """Create a new job record with queued status."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now(UTC).isoformat()
        cursor.execute(
            """
            INSERT INTO jobs (
                job_id, filename, file_path, file_size, mime_type,
                status, current_stage, progress_percentage,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'queued', 'upload', 0, ?, ?)
            """,
            (job_id, filename, file_path, file_size, mime_type, now, now),
        )
        conn.commit()
        conn.close()
        job = self.get_job(job_id)
        if not job:
            raise RuntimeError(f"Failed to retrieve created job {job_id}")
        return job

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        """Retrieve a job by its job_id."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    def list_jobs(
        self,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Retrieve a paginated list of jobs, optionally filtered by status."""
        conn = self._get_connection()
        cursor = conn.cursor()

        if status and status.lower() != "all":
            cursor.execute(
                "SELECT COUNT(*) FROM jobs WHERE status = ?", (status.lower(),)
            )
            total = cursor.fetchone()[0]
            cursor.execute(
                """
                SELECT * FROM jobs
                WHERE status = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (status.lower(), limit, offset),
            )
        else:
            cursor.execute("SELECT COUNT(*) FROM jobs")
            total = cursor.fetchone()[0]
            cursor.execute(
                """
                SELECT * FROM jobs
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )

        rows = cursor.fetchall()
        conn.close()
        return [dict(r) for r in rows], total

    def update_job_progress(
        self,
        job_id: str,
        stage: str,
        progress: int,
        status: str | None = None,
        message: str | None = None,
        total_pages: int | None = None,
        awb_pages_count: int | None = None,
        waybill_count: int | None = None,
        output_file_path: str | None = None,
        error_message: str | None = None,
    ) -> None:
        """Update job stage, progress percentage, and optional attributes."""
        conn = self._get_connection()
        cursor = conn.cursor()
        now = datetime.now(UTC).isoformat()

        updates = ["current_stage = ?", "progress_percentage = ?", "updated_at = ?"]
        params: list[Any] = [stage, progress, now]

        if status:
            updates.append("status = ?")
            params.append(status)
        if total_pages is not None:
            updates.append("total_pages = ?")
            params.append(total_pages)
        if awb_pages_count is not None:
            updates.append("awb_pages_count = ?")
            params.append(awb_pages_count)
        if waybill_count is not None:
            updates.append("waybill_count = ?")
            params.append(waybill_count)
        if output_file_path is not None:
            updates.append("output_file_path = ?")
            params.append(output_file_path)
        if error_message is not None:
            updates.append("error_message = ?")
            params.append(error_message)

        params.append(job_id)
        sql = f"UPDATE jobs SET {', '.join(updates)} WHERE job_id = ?"
        cursor.execute(sql, params)
        conn.commit()
        conn.close()

    def record_page_classification(
        self,
        job_id: str,
        page_number: int,
        is_awb: bool,
        detected_sections_count: int,
        borderline_notice: str | None,
        page_image_url: str,
    ) -> None:
        """Record page layout triage classification."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO page_classifications (
                job_id, page_number, is_awb, detected_sections_count,
                borderline_notice, page_image_url
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id, page_number) DO UPDATE SET
                is_awb = excluded.is_awb,
                detected_sections_count = excluded.detected_sections_count,
                borderline_notice = excluded.borderline_notice,
                page_image_url = excluded.page_image_url
            """,
            (
                job_id,
                page_number,
                1 if is_awb else 0,
                detected_sections_count,
                borderline_notice,
                page_image_url,
            ),
        )
        conn.commit()
        conn.close()

    def get_page_classifications(self, job_id: str) -> list[dict[str, Any]]:
        """Retrieve all page classification records for a job."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT page_number, is_awb, detected_sections_count,
                   borderline_notice, page_image_url
            FROM page_classifications
            WHERE job_id = ?
            ORDER BY page_number ASC
            """,
            (job_id,),
        )
        rows = cursor.fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            d["is_awb"] = bool(d["is_awb"])
            results.append(d)
        return results

    def save_review_session(
        self,
        session_id: str,
        job_id: str,
        page_number: int,
        crop_image_url: str,
        fields: dict[str, Any],
        missing_fields: list[dict[str, Any]],
        validation_issues: list[dict[str, Any]],
    ) -> None:
        """Save or replace an active HITL review session."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO review_sessions (
                session_id, job_id, page_number, crop_image_url,
                fields_json, missing_fields_json, validation_issues_json, is_resolved
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                session_id,
                job_id,
                page_number,
                crop_image_url,
                json.dumps(fields),
                json.dumps(missing_fields),
                json.dumps(validation_issues),
            ),
        )
        conn.commit()
        conn.close()

    def get_review_session(self, job_id: str) -> dict[str, Any] | None:
        """Retrieve an unresolved review session for a job."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM review_sessions
            WHERE job_id = ? AND is_resolved = 0
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (job_id,),
        )
        row = cursor.fetchone()
        conn.close()
        if not row:
            return None
        d = dict(row)
        d["fields"] = json.loads(d["fields_json"])
        d["missing_fields"] = json.loads(d["missing_fields_json"])
        d["validation_issues"] = json.loads(d["validation_issues_json"])
        d["is_resolved"] = bool(d["is_resolved"])
        return d

    def resolve_review_session(self, job_id: str) -> None:
        """Mark all review sessions for a job as resolved."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE review_sessions SET is_resolved = 1 WHERE job_id = ?",
            (job_id,),
        )
        conn.commit()
        conn.close()
