# Implementation Plan: Production-Grade Local Web UI

**Branch**: `003-production-web-ui` | **Date**: 2026-09-29 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-production-web-ui/spec.md`

---

## Summary

Transition the Air Waybill (AWB) transcription system from an interactive CLI REPL (`chat.py`) to a local, production-grade Web UI platform. The technical architecture provides a single-command desktop experience (`uv run awb-web`) where a FastAPI backend supervises the FastMCP microservice on port 8001, manages an asynchronous job queue with controlled local concurrency backed by embedded SQLite (`./output/jobs.db`), streams real-time stage progression via Server-Sent Events (SSE), and serves a pre-bundled modern React/TypeScript Single-Page Application on `http://127.0.0.1:8000`. Operators perform Human-in-the-Loop (HITL) review in a side-by-side split viewer featuring high-resolution Pillow crop inspection and live FastMCP field validation.

---

## Technical Context

**Language/Version**: Python 3.12+ (managed exclusively via `uv`), TypeScript 5.0+ (React 18, Vite, Tailwind CSS)

**Primary Dependencies**: `fastapi>=0.110.0`, `uvicorn>=0.28.0`, `sse-starlette>=2.0.0`, `langgraph>=0.2.0`, `fastmcp>=0.1.0`, `langchain-mcp-adapters>=0.0.1`, `langchain-google-genai>=2.0.0`, `pillow>=10.0.0`, `pydantic>=2.0.0`, `pdf2image>=1.17.0`, `pypdf>=4.0.0`

**Storage**: SQLite3 in Write-Ahead Logging (WAL) mode (`./output/jobs.db`), LangGraph SQLite checkpointer (`./output/checkpoints.db`) for node-level failure recovery and HITL resumption, local filesystem directory structure for document artifacts and crops (`./output/<document_name>/`)

**Testing**: `pytest`, `pytest-asyncio`, `httpx` (FastAPI TestClient & SSE testing), `mypy`, `ruff`

**Target Platform**: Local developer/logistics workstation (Linux, macOS, Windows) bound strictly to `127.0.0.1`

**Project Type**: Local Web Application & Supervised Microservice (Unified Single-Port Serving)

**Performance Goals**:
* Document upload to queue dispatch: < 5 seconds
* Real-time SSE stage transition propagation: < 500 milliseconds
* Live inline field validation feedback: < 300 milliseconds
* Application cold start (including FastMCP supervisor boot): < 3 seconds

**Constraints**:
* **Zero External Infrastructure**: No PostgreSQL, Redis, or Docker required; embedded SQLite and local filesystem storage only.
* **Local-First Boundary**: Raw PDFs, rendered images, cropped snippets, and JSON outputs stay strictly on the local filesystem.
* **Zero Node.js Runtime for Operators**: React SPA is pre-compiled into static assets (`src/web/dist/`) and served directly by FastAPI.
* **Controlled Concurrency**: Maximum 1-2 active documents in parallel extraction to prevent local CPU/GPU thrashing and API rate-limiting.

**Scale/Scope**: Single workstation operator, batch uploads up to 50 documents, documents up to 50MB and 50+ pages.

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Compliance Status | Analysis & Verification |
|---|---|---|
| **I. Pythonic OOP & DRY Foundation** | **PASS** | Cohesive class-based architecture (`JobQueueManager`, `MCPProcessSupervisor`, `DatabaseManager`). Unified Pydantic schemas in `src/models/`. Live UI validation reuses the exact same Python FastMCP tool without code duplication in JavaScript. |
| **II. Strict Schema Validation & Self-Correction** | **PASS** | IATA domain rules and Pydantic validation remain the central authority for all data ingestion and HITL corrections. Real-time form validations in the browser call FastMCP directly. |
| **III. Decoupled Microservice & Tooling (FastMCP-First)** | **PASS** | FastMCP server remains a fully decoupled HTTP microservice running on port 8001 over `streamable-http`. The web launcher supervises its lifecycle as a child process without altering microservice protocols. |
| **IV. Deterministic Fan-Out/Fan-In & HITL Transparency** | **PASS** | LangGraph orchestration executes layout triage and cropping. When missing fields are detected at assembly fan-in, the state pauses cleanly and surfaces the cropped snippet in the web split viewer for operator resolution. |
| **V. Observability & Minimal Log Pollution** | **PASS** | Clean HTTP API and SSE events replace verbose terminal prints. LangSmith tracing remains intact for LLM calls. TDD enforced with deterministic unit and contract tests. |
| **Technology Stack & Security Constraints** | **PASS** | Python 3.12+, uv lockfile sync, `.env` secret isolation, localhost binding (`127.0.0.1`), local `./output/` data boundary. |
| **Development Workflow & Quality Gates** | **PASS** | Full type annotations (`mypy`), strict formatting (`ruff`), unit and contract testing gates before merge. |

---

## Project Structure

### Documentation (this feature)

```text
specs/003-production-web-ui/
├── spec.md              # Feature specification
├── plan.md              # This implementation plan
├── research.md          # Technical research & architectural decisions
├── data-model.md        # Domain entities, schemas, and state transitions
├── quickstart.md        # End-to-end validation guide
├── contracts/           # API & UI contracts
│   ├── http-api.md      # REST & SSE endpoints specification
│   └── ui-state-contract.md # TypeScript interfaces & component hierarchy
└── checklists/
    └── requirements.md  # Specification quality validation checklist
```

### Source Code (repository root)

```text
src/
├── config/                 # Pydantic Settings & environment variables
│   └── settings.py
├── graph/                  # LangGraph workflow, nodes, edges, state
│   ├── state.py
│   ├── nodes.py
│   ├── edges.py
│   └── workflow.py
├── models/                 # Pydantic schemas
│   ├── document.py
│   ├── enums.py
│   ├── validation.py
│   └── waybill.py
├── server/                 # FastMCP microservice (Port 8001)
│   ├── tools/
│   │   ├── classifier.py   # YOLO layout detection
│   │   └── validator.py    # IATA schema validation
│   └── mcp_server.py
├── services/               # Internal agent services
│   ├── cropper.py          # Pillow local image cropper
│   ├── pdf_renderer.py     # PDF to image renderer
│   └── mcp_client.py       # MCP HTTP client adapter
└── web/                    # Local Web Application (Port 8000)
    ├── app.py              # FastAPI server definition & static file mounting
    ├── launcher.py         # Entrypoint (awb-web) & FastMCP process supervisor
    ├── queue.py            # Async job queue & controlled concurrency worker
    ├── database.py         # SQLite persistence manager (jobs.db)
    ├── routers/
    │   ├── documents.py    # Upload & file ingestion
    │   ├── jobs.py         # Job status, SSE stream, and artifact retrieval
    │   ├── review.py       # HITL review session & live field validation
    │   └── health.py       # System health & diagnostic reporting
    └── dist/               # Pre-compiled static frontend bundle (HTML, JS, CSS)

frontend/                   # React + TypeScript source (Development Only)
├── src/
│   ├── components/         # SplitViewer, JobQueueTable, Dropzone, HealthBadge
│   ├── stores/             # Zustand app state
│   ├── api/                # Fetch client & SSE EventSource listener
│   ├── types/              # TypeScript domain types (mirrors contracts)
│   └── App.tsx
├── package.json
└── vite.config.ts          # Configured to emit build to ../src/web/dist/

tests/
├── contract/               # API & FastMCP tool contract tests
│   ├── test_http_api.py
│   └── test_mcp_contracts.py
├── integration/            # End-to-end web & queue integration tests
│   ├── test_job_queue.py
│   └── test_hitl_web_flow.py
└── unit/                   # Unit tests
    ├── test_database.py
    └── test_supervisor.py
```

**Structure Decision**: A modular, decoupled architecture where backend web capabilities reside cleanly under `src/web/` alongside existing `graph/`, `services/`, and `server/` packages. The frontend development source lives under `/frontend` and builds directly into `src/web/dist/`, ensuring zero extra dependencies at runtime while preserving clean separation.

---

## Complexity Tracking

> **Constitution Check has passed with 0 violations. No special justifications required.**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| *None* | N/A | N/A |
