# Technical Research & Architecture Decisions: Production-Grade Local Web UI

**Feature Branch**: `003-production-web-ui`  
**Date**: 2026-09-29  
**Status**: Completed  

---

## 1. Web Framework & Single-Port Packaging

### Decision
FastAPI (Python 3.12+ ASGI) as the core backend, serving both the REST/SSE APIs and the pre-bundled React (TypeScript) Single-Page Application (SPA) on a single local port (`http://127.0.0.1:8000`).

### Rationale
* **Zero Runtime Node.js Dependency**: The React frontend is compiled during development/packaging into static distribution files located at `src/web/dist/`. FastAPI serves these files directly via `StaticFiles(directory="src/web/dist", html=True)`. The end user only needs Python and `uv`.
* **Single Command Execution**: A single entry point (`uv run awb-web`) starts the entire application, eliminating the friction of managing separate frontend and backend servers.
* **Async Native**: FastAPI is natively asynchronous, integrating cleanly with Python's `asyncio`, the LangGraph orchestration engine, and asynchronous event streaming.

### Alternatives Considered
* **Pure HTMX + Jinja2 Templates**: Evaluated for avoiding Node.js entirely. Rejected because building an enterprise-grade document viewer with smooth pan, zoom, split-screen synchronization, and live debounced validation in HTMX requires extensive custom JavaScript anyway, with less type safety and higher maintenance than React + TypeScript.
* **Streamlit**: Evaluated for quick prototyping. Rejected because Streamlit's execution model (re-running the entire Python script on every user interaction) is fundamentally incompatible with asynchronous background queues, real-time event streaming, and custom side-by-side document viewport controls.
* **Separate Port Architecture (FastAPI on 8000 + Node on 3000)**: Standard for web SaaS, but rejected for a local desktop product because it requires users to run Node.js and manage multiple open ports and terminal windows.

---

## 2. Local State Persistence & Concurrency Queue

### Decision
Python standard library `sqlite3` in Write-Ahead Logging (WAL) mode storing metadata in `./output/jobs.db`, managed via an asynchronous in-memory `asyncio.Queue` worker pool with controlled local concurrency (default: 1-2 active documents).

### Rationale
* **Zero External Services**: Eliminates external dependencies such as PostgreSQL, Redis, or Docker. SQLite is built into Python, requires zero installation, and is embedded directly on the local filesystem.
* **Crash Resilience & Durability**: WAL mode provides ACID compliance and fast concurrent reads. If the machine loses power or the browser tab closes, document state (`queued`, `processing`, `needs_review`, `completed`, `failed`) and extracted data remain completely intact on disk.
* **Controlled Concurrency**: Multi-page PDF classification runs YOLO layout models, and extraction runs Gemini LLM inference. Unconstrained concurrency would overwhelm local workstation CPU/GPU and trigger API rate limits. A worker pool processing 1-2 jobs concurrently while holding remaining submissions in `queued` state ensures stability.

### Alternatives Considered
* **Celery + Redis**: Standard enterprise queue, but adds heavy operational overhead and requires a running Redis daemon, which violates the local-first simplicity mandate.
* **Pure In-Memory Dict Queue**: Fast to implement, but all job history, active progress, and review states would vanish on browser reload or process restart.
* **File-only JSON State Snapshots**: Harder to query, lack atomic locking across concurrent workers, and risk race conditions when multiple jobs update status.

---

## 3. Real-Time UI Synchronization & Progress Streaming

### Decision
Server-Sent Events (SSE) via FastAPI's `StreamingResponse` (using the standard `text/event-stream` protocol) on `GET /api/jobs/stream`.

### Rationale
* **Unidirectional Fit**: The server needs to push real-time stage transitions (`triage`, `layout_analysis`, `cropping`, `gemini_extraction`, `validation`) and progress percentages to the browser. SSE is specifically designed for unidirectional server-to-client streaming.
* **Built-in Browser Resilience**: Standard HTML5 `EventSource` in modern browsers features automatic reconnection, backoff, and event IDs out of the box.
* **Simpler & More Robust than WebSockets**: Unlike WebSockets, SSE operates over standard HTTP, has lower connection overhead, requires no custom heartbeat/ping-pong protocol, and integrates cleanly with ASGI middleware. All user-driven actions (file upload, field injection, approval) remain clean, idempotent REST `POST` requests.

### Alternatives Considered
* **WebSockets**: Overkill for a dashboard where client interactions are standard REST calls and only server-to-client streaming is needed.
* **Client Polling (`GET /api/jobs` every 1s)**: Introduces unnecessary CPU churn, database lock contention, and noticeable UI latency jitter.

---

## 4. FastMCP Microservice Lifecycle & Process Supervision

### Decision
Supervised child subprocess managed automatically by the FastAPI web launcher's `lifespan` context manager, with healthcheck probing and graceful `SIGTERM` teardown.

### Rationale
* **Preserves Constitution Principle III**: The FastMCP server remains a completely decoupled HTTP microservice running on port 8001 over the standard Model Context Protocol (`streamable-http`). Domain tools and orchestration remain separated.
* **Zero-Friction Desktop Experience**: The web launcher (`src/web/launcher.py`) pings `http://127.0.0.1:8001/mcp`. If inactive, it spawns `python -m src.server.mcp_server` as a background child process and monitors its PID.
* **Graceful Lifecycle**: When the user presses `Ctrl+C` in the terminal, the supervisor terminates the child process cleanly, preventing zombie processes or port 8001 conflicts.
* **Developer Override**: If a developer launches the MCP server manually in another terminal with custom debugging flags, the launcher detects it is already healthy and attaches without error.

### Alternatives Considered
* **Manual Multi-Terminal Workflow**: Requiring the user to open two terminals is error-prone and unpolished for a production-grade local tool.
* **In-Process Tool Bypassing**: Importing tool functions directly into FastAPI violates Constitution Principle III and destroys the microservice boundary.

---

## 5. Document & Snippet Viewer (HITL Review Architecture)

### Decision
A synchronized 50/50 split-screen layout. The left pane provides an interactive image viewer with zoom and pan controls displaying both the rendered document page and the high-resolution Pillow crop snippet (`./output/<doc>/info_crop.png`). The right pane provides a structured editable form with live inline validation feedback.

### Rationale
* **Ergonomics & Accuracy**: Operators can read blurred or dense waybill text without leaving the browser, cross-referencing the cropped snippet on the left while typing on the right.
* **Leverages Existing Assets**: The backend already generates local page PNGs and Pillow cropped snippets. Serving these as static artifacts via FastAPI (`/artifacts/<doc_id>/...`) requires no redundant image processing.
* **Fast Validation Loop**: Real-time validation checks run against the existing FastMCP validation tool, ensuring instant field-level feedback (<300ms) before the operator clicks "Approve & Save".

### Alternatives Considered
* **Full-Canvas Bounding Box Overlays**: Our YOLO model only outputs bounding boxes for macro-sections (`info`, `issuer`, `routing`), not individual text fields. Drawing interactive token-level bounding boxes would require OCR coordinate alignment, introducing high complexity and potential coordinate drift.
* **Form-Only Modal**: Forces operators to switch to external PDF readers, failing modern usability standards.

---

## 6. Real-Time Interactive Field Validation (DRY Enforcement)

### Decision
FastAPI exposes a dedicated validation endpoint `POST /api/jobs/{id}/validate-field` that reuses the backend `MCPClientAdapter.validate_awb_section` tool.

### Rationale
* **Strict DRY Compliance (Constitution Principle I & II)**: Domain validation rules (modulus-7 AWB check-digit, 3-digit airline prefix format, address completeness) have a single source of truth in `src/server/tools/validator.py`.
* **Zero Rule Duplication**: Field validation logic is never re-implemented in TypeScript/JavaScript. The web form simply debounces the user's keystrokes (200ms) and calls the endpoint, receiving the exact same validation issues that LangGraph uses during automated extraction.

---

## Summary of Architectural Commitments

| Component | Choice | Local Protocol / Path |
|---|---|---|
| **Web Server** | FastAPI (Python 3.12+) | `http://127.0.0.1:8000` |
| **Frontend UI** | React + TypeScript + Tailwind CSS | Compiled to `src/web/dist/` |
| **Real-time Updates** | Server-Sent Events (SSE) | `GET /api/jobs/stream` |
| **Database** | SQLite3 (WAL mode) | `./output/jobs.db` |
| **Microservice** | FastMCP (`streamable-http`) | `http://127.0.0.1:8001/mcp` |
| **Microservice Manager**| Process Supervisor in FastAPI lifespan | Managed child process (PID tracked) |
| **Document Artifacts**| Local Filesystem Mount | `/artifacts/...` -> `./output/` |
| **Command Entrypoint** | Console script via uv | `uv run awb-web` |
