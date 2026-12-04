# Tasks: Production-Grade Local Web UI

**Feature Branch**: `003-production-web-ui`  
**Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)  
**Input**: Design artifacts from `specs/003-production-web-ui/` (`data-model.md`, `contracts/`, `research.md`, `quickstart.md`)  

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, dependency additions, and build configuration.

- [X] T001 Update `pyproject.toml` dependencies with `fastapi>=0.110.0`, `uvicorn>=0.28.0`, `sse-starlette>=2.0.0` and register console script entrypoint `awb-web = "src.web.launcher:main"` in `pyproject.toml`
- [X] T002 [P] Initialize React 18 / TypeScript single-page application in `frontend/` with Vite, Tailwind CSS, and configure `build.outDir: '../src/web/dist'` in `frontend/vite.config.ts`
- [X] T003 [P] Setup frontend TypeScript domain interfaces and component contracts mirroring backend models in `frontend/src/types/api.ts`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T004 Implement SQLite database manager with WAL mode in `src/web/database.py` creating tables `jobs` (columns: `job_id TEXT PRIMARY KEY`, `status TEXT CHECK(status IN ('queued', 'processing', 'needs_review', 'completed', 'rejected', 'failed'))`), `page_classifications`, and `review_sessions`
- [X] T005 [P] Unit tests for SQLite database manager covering CRUD operations, status filtering, and ACID transactions in `tests/unit/test_database.py`
- [X] T006 [P] Implement FastAPI application instance, CORS middleware, error handlers, and static file mounting (`/artifacts` -> `./output/`, `/` -> `src/web/dist/`) in `src/web/app.py`
- [X] T007 [P] Implement Server-Sent Events (SSE) streaming infrastructure on `GET /api/jobs/stream` in `src/web/routers/jobs.py`
- [X] T008 Implement asynchronous job queue and worker pool in `src/web/queue.py` with controlled local concurrency (1-2 workers) and configure LangGraph workflow in `src/graph/workflow.py` with persistent `SqliteSaver` checkpointer (`./output/checkpoints.db`) using `thread_id=job_id` for failure recovery
- [X] T009 [P] Implement contract tests for base HTTP REST routes and SSE streaming endpoints in `tests/contract/test_http_api.py`
- [X] T010 [P] Implement frontend API fetch client, SSE EventSource listener in `frontend/src/api/client.ts`, and application state store in `frontend/src/stores/appStore.ts`

**Checkpoint**: Foundation ready - User Story implementation can now proceed.

---

## Phase 3: User Story 1 - Document Ingestion and Real-Time Extraction Dashboard (Priority: P1) 🎯 MVP

**Goal**: Enable logistics operators to upload multi-page AWB documents (PDF/images), observe live extraction progress across triage, layout analysis, section cropping, AI transcription, and schema validation, and download the consolidated JSON output.

**Independent Test**: Drag and drop `sample.pdf` on the web interface, observe real-time progress bars update as triage and extraction execute, verify status transitions to `completed`, and download the generated `./output/sample.json` without CLI interaction.

### Tests for User Story 1
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T011 [P] [US1] Integration test for multi-file upload, background queue dispatch, and automated transcription completion in `tests/integration/test_job_queue.py`

### Implementation for User Story 1

- [X] T012 [US1] Implement document upload endpoint `POST /api/documents/upload` in `src/web/routers/documents.py` supporting `application/pdf`, `image/png`, `image/jpeg`, `image/tiff` up to 50MB per file and saving inputs to `./output/uploads/<job_id>/`
- [X] T013 [US1] Connect job queue worker in `src/web/queue.py` to LangGraph pipeline (`create_awb_graph().ainvoke()`), emitting stage progress events and recording page classifications in SQLite
- [X] T014 [P] [US1] Implement multi-file drag-and-drop file upload zone component with file format validation in `frontend/src/components/DropzoneUpload.tsx`
- [X] T015 [P] [US1] Implement active job queue and progress table component with animated progress bars and stage badges in `frontend/src/components/JobQueueTable.tsx`
- [X] T016 [US1] Implement file download endpoint `GET /api/jobs/{job_id}/download` serving the final consolidated JSON artifact in `src/web/routers/jobs.py`
- [X] T017 [US1] Integrate primary dashboard layout combining Dropzone, JobQueueTable, and JSON download actions in `frontend/src/App.tsx`

**Checkpoint**: User Story 1 is fully functional and testable independently as an MVP.

---

## Phase 4: User Story 2 - Visual Human-in-the-Loop (HITL) Review and Field Correction (Priority: P2)

**Goal**: Flag waybills with missing mandatory fields or invalid check digits, display a side-by-side visual split viewer with high-resolution Pillow crop snippets and pan/zoom controls, and perform instant inline FastMCP validation before operator approval.

**Independent Test**: Upload an AWB document with an invalid check-digit or unreadable address, verify that the document transitions to `needs_review`, open the side-by-side split viewer, correct the field with live validation feedback (<300ms), and click "Approve & Save" to finalize the waybill into `./output/<doc>.json`.

### Tests for User Story 2
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T018 [P] [US2] Integration test for HITL pause, live field validation, and operator injection in `tests/integration/test_hitl_web_flow.py`

### Implementation for User Story 2

- [X] T019 [US2] Implement review session retrieval endpoint `GET /api/jobs/{job_id}/review` returning extracted fields, missing fields, validation issues, and crop image URLs in `src/web/routers/review.py`
- [X] T020 [US2] Implement live single-field validation endpoint `POST /api/jobs/{job_id}/validate-field` delegating to `MCPClientAdapter.validate_awb_section` in `src/web/routers/review.py`
- [X] T021 [US2] Implement review submission endpoint `POST /api/jobs/{job_id}/review` applying field injections via `apply_hitl_injection`, re-validating, and writing final JSON in `src/web/routers/review.py`
- [X] T022 [P] [US2] Implement document viewport component with mouse wheel zoom and pan controls displaying full page and Pillow crop snippet in `frontend/src/components/DocumentViewport.tsx`
- [X] T023 [P] [US2] Implement editable waybill review form with debounced (<200ms) live FastMCP validation and field-level error messages in `frontend/src/components/WaybillReviewForm.tsx`
- [X] T024 [US2] Implement side-by-side split review modal integrating DocumentViewport and WaybillReviewForm in `frontend/src/components/SplitReviewModal.tsx`

**Checkpoint**: User Stories 1 AND 2 operate together seamlessly.

---

## Phase 5: User Story 3 - Persistent Local Document Management and Extraction Archive (Priority: P3)

**Goal**: Provide a persistent local document archive allowing operators to view past extractions across browser refreshes and server reboots, filter jobs by status badges (`completed`, `needs_review`, `rejected`), inspect waybill fields, and re-download outputs.

**Independent Test**: Process multiple documents, restart the web application, refresh the browser, and verify that all historical jobs, waybill counts, and JSON downloads persist intact from `./output/jobs.db`.

### Tests for User Story 3
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T025 [P] [US3] Unit tests for job archive query filtering by status (`completed`, `needs_review`, `rejected`) and pagination in `tests/unit/test_database.py`

### Implementation for User Story 3

- [X] T026 [US3] Implement status filtering and pagination query support on `GET /api/jobs` (`?status=...&limit=...&offset=...`) in `src/web/routers/jobs.py`
- [X] T027 [P] [US3] Implement status filter tabs (All, Processing, Needs Review, Completed, Rejected) and search bar in `frontend/src/components/FilterTabs.tsx`
- [X] T028 [US3] Implement waybill inspection modal displaying extracted party and address components for completed documents in `frontend/src/components/WaybillDetailModal.tsx`
- [X] T029 [US3] Implement job retry endpoint `POST /api/jobs/{job_id}/retry` in `src/web/routers/jobs.py` resuming execution directly from the last LangGraph checkpoint without re-running triage or cropping
- [X] T030 [P] [US3] Implement "Retry from Checkpoint" action button and failure diagnostic display in `frontend/src/components/JobQueueTable.tsx`

**Checkpoint**: User Stories 1, 2, and 3 are fully functional.

---

## Phase 6: User Story 4 - Local Operational Diagnostics, FastMCP Supervision & Packaging (Priority: P4)

**Goal**: Deliver a single-command launch experience (`uv run awb-web`) that automatically supervises the FastMCP microservice on port 8001 as a managed child subprocess with clean SIGTERM teardown, and displays a real-time system health badge in the UI.

**Independent Test**: Execute `uv run awb-web`, verify that the FastMCP server auto-spawns, the system health badge indicates `connected`, and pressing `Ctrl+C` in the terminal terminates both processes cleanly without port conflicts.

### Tests for User Story 4
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T031 [P] [US4] Unit tests for FastMCP process supervisor healthcheck, child process spawning, and SIGTERM termination in `tests/unit/test_supervisor.py`

### Implementation for User Story 4

- [X] T032 [US4] Implement FastMCP supervisor class (`MCPProcessSupervisor`) checking `http://127.0.0.1:8001/mcp`, validating port 8000/8001 availability with actionable diagnostics, spawning `python -m src.server.mcp_server` child process if offline, and handling SIGTERM teardown in `src/web/launcher.py`
- [X] T033 [US4] Implement system diagnostic health endpoint `GET /api/health` returning FastMCP connectivity, PID, Gemini configuration, and storage status in `src/web/routers/health.py`
- [X] T034 [P] [US4] Implement system health badge and diagnostic popup modal showing live microservice status in `frontend/src/components/SystemHealthBadge.tsx`
- [X] T035 [US4] Implement FastAPI lifespan context manager coordinating FastMCP supervisor, SQLite WAL initialization, and worker pool shutdown in `src/web/launcher.py`

**Checkpoint**: All 4 user stories are functional with automated microservice lifecycle coordination.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Build packaging, documentation, and end-to-end quickstart validation.

- [X] T036 [P] Implement frontend production build script in `frontend/package.json` compiling static assets directly into `src/web/dist/`
- [X] T037 [P] Update project documentation and operational guides in `docs/` and `README.md` reflecting the new Web UI interface and `uv run awb-web` command
- [X] T038 Execute complete quickstart validation scenarios (clean upload, HITL review, non-AWB rejection, checkpoint recovery, and process teardown) per `specs/003-production-web-ui/quickstart.md`

---


## Dependencies & Execution Order

### Phase Dependencies

```
[Phase 1: Setup] ──► [Phase 2: Foundational] ──┬──► [Phase 3: User Story 1 (MVP)]
                                               ├──► [Phase 4: User Story 2 (HITL)]
                                               ├──► [Phase 5: User Story 3 (Archive)]
                                               └──► [Phase 6: User Story 4 (Supervision)]
                                                                │
                                                                ▼
                                                    [Phase 7: Polish & Validation]
```

* **Setup (Phase 1)**: Can start immediately.
* **Foundational (Phase 2)**: Depends on Setup completion — **BLOCKS all user stories**.
* **User Stories (Phases 3–6)**: Depend on Foundational completion.
  * User Story 1 (MVP) can be delivered and validated first.
  * User Story 2 builds on Story 1 by adding the HITL review interface.
  * User Story 3 adds archive filtering and inspection.
  * User Story 4 wraps the entire system in the supervised single-command launcher.
* **Polish (Phase 7)**: Executed after user stories to package static assets and run quickstart verification.

---

## Parallel Execution Examples

### Parallel Foundational Tasks (Phase 2)
```bash
# Launch database and API scaffolding in parallel:
Task: "T005 [P] Unit tests for SQLite database manager in tests/unit/test_database.py"
Task: "T006 [P] Implement FastAPI application shell in src/web/app.py"
Task: "T007 [P] Implement SSE streaming infrastructure in src/web/routers/jobs.py"
Task: "T010 [P] Implement frontend API fetch client in frontend/src/api/client.ts"
```

### Parallel User Story 1 Tasks (Phase 3)
```bash
# Launch frontend and backend components in parallel:
Task: "T011 [P] [US1] Integration test for multi-file upload in tests/integration/test_job_queue.py"
Task: "T014 [P] [US1] Implement DropzoneUpload component in frontend/src/components/DropzoneUpload.tsx"
Task: "T015 [P] [US1] Implement JobQueueTable component in frontend/src/components/JobQueueTable.tsx"
```

### Parallel User Story 2 Tasks (Phase 4)
```bash
# Launch UI components and integration tests in parallel:
Task: "T018 [P] [US2] Integration test for HITL pause in tests/integration/test_hitl_web_flow.py"
Task: "T022 [P] [US2] Implement DocumentViewport in frontend/src/components/DocumentViewport.tsx"
Task: "T023 [P] [US2] Implement WaybillReviewForm in frontend/src/components/WaybillReviewForm.tsx"
```

---

## Implementation Strategy

### MVP Scope (User Story 1 Only)
1. Complete **Phase 1: Setup** (dependencies and frontend tooling).
2. Complete **Phase 2: Foundational** (SQLite persistence, FastAPI shell, job queue).
3. Complete **Phase 3: User Story 1**.
4. **VALIDATE MVP**: Operators can drag-and-drop AWB PDFs, watch real-time extraction progress bars via SSE, and download the resulting JSON file.

### Incremental Delivery Order
1. **MVP**: User Story 1 delivers the core browser-based ingestion and transcription flow.
2. **Increment 2**: User Story 2 adds the Side-by-Side Split Viewer for Human-in-the-Loop review and live FastMCP field validation.
3. **Increment 3**: User Story 3 adds the historical document repository, status filtering, and inspection views.
4. **Increment 4**: User Story 4 packages the single-command supervisor launcher (`uv run awb-web`) and health diagnostics.
5. **Final**: Phase 7 compiles production assets and validates against `quickstart.md`.
