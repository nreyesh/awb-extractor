# Data Model Specification: Production-Grade Local Web UI

**Feature Branch**: `003-production-web-ui`  
**Date**: 2026-09-29  
**Status**: Completed  

---

## 1. Domain Entities & Schemas

### 1.1 DocumentJob
Represents an individual document submitted for processing within the local asynchronous job queue.

```python
class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    NEEDS_REVIEW = "needs_review"  # Paused for Human-in-the-Loop review
    COMPLETED = "completed"        # Validated and output JSON persisted
    REJECTED = "rejected"          # Classified as Non-AWB (< 5 sections)
    FAILED = "failed"              # Unhandled system or model error

class JobStage(str, Enum):
    UPLOAD = "upload"
    TRIAGE = "triage"
    CROPPING = "cropping"
    EXTRACTION = "extraction"
    VALIDATION = "validation"
    ASSEMBLY = "assembly"
    REVIEW = "review"
    PERSISTENCE = "persistence"
    COMPLETED = "completed"
```

#### Fields & Attributes
| Field | Type | Required | Description |
|---|---|---|---|
| `job_id` | `str` (UUIDv4) | Yes | Unique identifier for the job |
| `filename` | `str` | Yes | Original name of the uploaded document |
| `file_path` | `str` | Yes | Local absolute path to the uploaded file in `./output/uploads/<job_id>/` |
| `file_size` | `int` | Yes | Size of the uploaded file in bytes |
| `mime_type` | `str` | Yes | MIME type (`application/pdf`, `image/png`, etc.) |
| `status` | `JobStatus` | Yes | Current lifecycle status of the job |
| `current_stage` | `JobStage` | Yes | Active pipeline execution stage |
| `progress_percentage`| `int` | Yes | Value from 0 to 100 representing completion |
| `total_pages` | `int` | Yes | Total pages detected in the document (default 0) |
| `awb_pages_count` | `int` | Yes | Number of pages confirmed as Air Waybills |
| `waybill_count` | `int` | Yes | Number of successfully transcribed Master AWBs |
| `output_file_path`| `str | None` | No | Path to final generated JSON: `./output/<doc>.json` |
| `error_message` | `str | None` | No | Diagnostic explanation if status is `failed` or `rejected` |
| `created_at` | `datetime` (UTC) | Yes | Timestamp of initial upload |
| `updated_at` | `datetime` (UTC) | Yes | Timestamp of most recent state update |

---

### 1.2 PageClassificationEntity
Stores layout analysis outcomes for each individual page of an uploaded document.

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | `int` | Yes | Auto-incrementing primary key |
| `job_id` | `str` | Yes | Foreign key referencing `DocumentJob.job_id` |
| `page_number` | `int` | Yes | 1-based index of the page |
| `is_awb` | `bool` | Yes | True if page contains >= 5 sections with >= 85% confidence |
| `detected_sections_count` | `int` | Yes | Total sections recognized by YOLO model |
| `borderline_notice` | `str | None` | No | Warning if confidence was marginal (e.g. 70-84%) |
| `sections_json` | `str` | Yes | Serialized JSON containing bounding boxes and confidences |
| `page_image_path` | `str` | Yes | Local relative URL to rendered page PNG for UI viewing |

---

### 1.3 WaybillReviewSession (HITL Entity)
Captures the state of a waybill that has paused execution awaiting operator intervention.

| Field | Type | Required | Description |
|---|---|---|---|
| `session_id` | `str` (UUIDv4) | Yes | Unique review session identifier |
| `job_id` | `str` | Yes | Foreign key referencing `DocumentJob.job_id` |
| `waybill_id` | `str` | Yes | Canonical AWB ID (e.g., `AWB-001-12345675`) |
| `source_page_number` | `int` | Yes | Page index from which this waybill was extracted |
| `crop_image_url` | `str` | Yes | Static relative URL to high-res Pillow crop snippet |
| `page_image_url` | `str` | Yes | Static relative URL to full document page |
| `extracted_fields` | `dict` | Yes | Raw extracted fields matching `InfoSection` schema |
| `missing_mandatory_fields`| `list[dict]` | Yes | List of missing field descriptors and reasons |
| `validation_issues` | `list[dict]` | Yes | Schema validation violations (from FastMCP validator) |
| `injected_values` | `dict` | Yes | Operator-provided field values (empty on creation) |
| `is_resolved` | `bool` | Yes | False while waiting for review; True once approved |
| `decision` | `str | None` | No | `"approved"`, `"skipped"`, or `"rejected"` |
| `reviewed_at` | `datetime | None`| No | Timestamp when operator submitted the review |

---

### 1.4 SystemHealthReport
Diagnostic entity representing the operational readiness of the local system.

| Field | Type | Required | Description |
|---|---|---|---|
| `web_server_status` | `str` | Yes | Always `"healthy"` if web server is serving |
| `fastmcp_status` | `str` | Yes | `"connected"`, `"spawning"`, or `"disconnected"` |
| `fastmcp_url` | `str` | Yes | Configured FastMCP HTTP URL (`http://127.0.0.1:8001/mcp`) |
| `fastmcp_pid` | `int | None` | No | Process ID of supervised background FastMCP child process |
| `gemini_api_configured` | `bool` | Yes | True if `GEMINI_API_KEY` is present in local environment |
| `output_dir_writable` | `bool` | Yes | True if `./output/` filesystem directory has write permissions |
| `active_workers` | `int` | Yes | Number of active background worker tasks |
| `queued_jobs_count` | `int` | Yes | Number of documents currently waiting in queue |

---

## 2. State Machine & Lifecycle Transitions

```
                    ┌─────────────────────────┐
                    │       [ UPLOAD ]        │
                    └────────────┬────────────┘
                                 │
                                 ▼
                    ┌─────────────────────────┐
                    │        [ QUEUED ]       │
                    └────────────┬────────────┘
                                 │ Worker picks up job
                                 ▼
                    ┌─────────────────────────┐
                    │      [ PROCESSING ]     │
                    │  (Triage -> YOLO -> LLM)│
                    └──────┬───────────┬──────┘
                           │           │
           Not an AWB      │           │ Missing mandatory field /
         (< 5 sections)    │           │ Check-digit failure
                           ▼           ▼
             ┌─────────────────┐   ┌─────────────────────────┐
             │  [ REJECTED ]   │   │     [ NEEDS REVIEW ]    │
             └─────────────────┘   │  (Paused for operator)  │
                                   └───────────┬─────────────┘
                                               │
                                 Operator      │ Operator
                                 corrects &    │ skips/rejects
                                 approves      ▼
                                       ┌─────────────────┐
                                       │  [ REJECTED /   │
                                       │   SKIPPED ]     │
                                       └─────────────────┘
                                               │
                                               ▼
                                   ┌─────────────────────────┐
                                   │      [ COMPLETED ]      │
                                   │ (Saved to ./output/*.json│
                                   └─────────────────────────┘
```

### Transition Invariants
1. **Queued → Processing**: Only occurs when an `asyncio.Queue` worker acquires a slot within the controlled concurrency limit (max 1-2 active documents).
2. **Processing → Needs Review**: Occurs when LangGraph hits `assemble_node` and finds `missing_mandatory_fields` or unresolved validation errors. The worker saves the snapshot to `jobs.db` and releases the thread.
3. **Needs Review → Completed**: Occurs only after all mandatory fields pass FastMCP schema validation through `POST /api/jobs/{id}/review`.
4. **Processing → Rejected**: Occurs if `triage_node` finds no pages with >= 5 detected sections at >= 85% confidence.

---

## 3. SQLite Storage Schema (`./output/jobs.db`)

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('queued', 'processing', 'needs_review', 'completed', 'rejected', 'failed')),
    current_stage TEXT NOT NULL,
    progress_percentage INTEGER NOT NULL DEFAULT 0,
    total_pages INTEGER NOT NULL DEFAULT 0,
    awb_pages_count INTEGER NOT NULL DEFAULT 0,
    waybill_count INTEGER NOT NULL DEFAULT 0,
    output_file_path TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS page_classifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    is_awb INTEGER NOT NULL,
    detected_sections_count INTEGER NOT NULL,
    borderline_notice TEXT,
    sections_json TEXT NOT NULL,
    page_image_path TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_sessions (
    session_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
    waybill_id TEXT NOT NULL,
    source_page_number INTEGER NOT NULL,
    crop_image_url TEXT NOT NULL,
    page_image_url TEXT NOT NULL,
    extracted_fields TEXT NOT NULL,       -- JSON blob of InfoSection
    missing_mandatory_fields TEXT NOT NULL,-- JSON array
    validation_issues TEXT NOT NULL,      -- JSON array
    injected_values TEXT NOT NULL,        -- JSON blob
    is_resolved INTEGER NOT NULL DEFAULT 0,
    decision TEXT,
    reviewed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_reviews_job_id ON review_sessions(job_id);
```

---

### 3.1 LangGraph Checkpoint Storage (`./output/checkpoints.db`)

LangGraph persists state transitions automatically via `SqliteSaver` in `./output/checkpoints.db`:
* **Primary Key / Thread ID**: `thread_id = job_id` (UUIDv4).
* **Checkpoint Tables**: Managed automatically by `langgraph.checkpoint.sqlite.SqliteSaver` (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`).
* **Node Granularity**: Checkpoints are written at the boundary of each completed node (`triage`, `crop`, `extract`, `validate`, `assemble`).
* **Failure State**: When an unhandled exception or network timeout occurs, the last successful node checkpoint remains durable, allowing `POST /api/jobs/{job_id}/retry` to resume immediately without repeating completed stages.
