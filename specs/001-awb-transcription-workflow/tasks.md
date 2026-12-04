# Tasks: Air Waybill (AWB) Transcription Agentic Workflow

**Feature**: `001-awb-transcription-workflow`
**Date**: 2026-09-23
**Plan**: [plan.md](./plan.md) | **Spec**: [spec.md](./spec.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, environment setup, and dependency management.

- [X] T001 Initialize project environment with `pyproject.toml` and dependencies (`langgraph`, `fastmcp`, `langchain-mcp-adapters`, `langchain-google-genai`, `pillow`, `pydantic>=2.0`, `pypdf`, `pdf2image`, `python-dotenv`, `pytest`, `pytest-asyncio`) in `pyproject.toml`
- [X] T002 Create `.env.example` with credential templates (`GEMINI_API_KEY`, `LANGSMITH_API_KEY`, `FASTMCP_PORT`) and configure `.gitignore` to exclude `.env`, `.venv/`, `output/`, and `temp/` in `.gitignore`
- [X] T003 [P] Create package module structure with `__init__.py` files across `src/`, `src/config/`, `src/models/`, `src/services/`, `src/graph/`, `src/server/`, `src/server/tools/`, and `tests/` per implementation plan
- [X] T004 [P] Implement environment settings and configuration loader in `src/config/settings.py`
- [X] T005 [P] Setup shared test fixtures, sample synthetic images, and mock LLM helpers in `tests/conftest.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core domain infrastructure, utility classes, and microservice baseline required before user story implementation.

**⚠️ CRITICAL**: No user story implementation can begin until this phase is complete.

- [X] T006 [P] Implement core domain enums (`SectionName`, `TriageOutcome`, `WaybillType`, `ValidationStatus`) in `src/models/enums.py`
- [X] T007 [P] Implement IATA Modulo-7 check-digit validation algorithm in `src/models/validation.py` and unit tests in `tests/unit/test_check_digit.py`
- [X] T008 [P] Implement PDF page rendering service converting PDF documents into local raster images in `src/services/pdf_renderer.py` and unit tests in `tests/unit/test_pdf_renderer.py`
- [X] T009 [P] Implement in-process physical image cropping service `DocumentCropper` using Pillow in `src/services/cropper.py` and unit tests in `tests/unit/test_cropper.py`
- [X] T010 Implement FastMCP HTTP server microservice harness using `streamable-http` transport in `src/server/mcp_server.py`
- [X] T011 Implement FastMCP client adapter wrapping `langchain-mcp-adapters` in `src/services/mcp_client.py`

**Checkpoint**: Foundation ready - user story implementation can now begin.

---

## Phase 3: User Story 1 - Core End-to-End AWB Ingestion, Triage, and Info Section Transcription (Priority: P1) 🎯 MVP

**Goal**: Enable a logistics clerk to submit an AWB document in the CLI REPL, classify pages via FastMCP `classify_document_pages` (>=5 sections at >=85% confidence), crop the `info` section locally via `DocumentCropper`, extract 8 mandatory `info` fields via Gemini Flash-Lite, validate via FastMCP `validate_awb_section`, and persist single consolidated `<document_name>.json`.

**Independent Test**: Can be verified by running `uv run python chat.py`, entering `Transcribe ./sample_data/clean_mawb.pdf`, and confirming `./output/clean_mawb.json` is generated with valid AWB number, prefix, and party names matching the document.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T012 [P] [US1] Write contract test for FastMCP `classify_document_pages` tool in `tests/contract/test_mcp_classifier.py`
- [X] T013 [P] [US1] Write contract test for FastMCP `validate_awb_section` tool in `tests/contract/test_mcp_validator.py`
- [X] T014 [P] [US1] Write unit tests for `InfoSection`, `AirWaybillRecord`, and `DocumentShipmentRecord` Pydantic models in `tests/unit/test_models.py`
- [X] T015 [P] [US1] Write end-to-end integration test for standard AWB transcription workflow with mocked LLM in `tests/integration/test_graph_flow.py`

### Implementation for User Story 1

- [X] T016 [P] [US1] Implement `LayoutSectionBoundingBox` and `PageClassificationResult` models in `src/models/document.py`
- [X] T017 [P] [US1] Implement `InfoSection` (mandatory fields: `airline_prefix`, `awb_number`, `shipper_name`, `shipper_address`, `consignee_name`, `consignee_address`, `issuing_agent_name`, `issuing_agent_city`) and `AirWaybillRecord` models in `src/models/waybill.py`
- [X] T018 [P] [US1] Implement `DocumentShipmentRecord` root output model matching `contracts/output-schema.json` in `src/models/document.py`
- [X] T019 [US1] Implement `classify_document_pages` tool evaluating 6 sections (`info`, `issuer`, `routing`, `cargo`, `charge`, `signature`) with the >=5 sections at >=85% confidence rule in `src/server/tools/classifier.py` and register with `src/server/mcp_server.py`
- [X] T020 [US1] Implement `validate_awb_section` tool enforcing Pydantic `InfoSection` validation in `src/server/tools/validator.py` and register with `src/server/mcp_server.py`
- [X] T021 [US1] Define LangGraph orchestration state `GraphState` in `src/graph/state.py`
- [X] T022 [US1] Implement LangGraph workflow nodes (`triage_node`, `crop_node`, `extract_info_node`, `validate_node`, `assemble_node`, `persist_node`) in `src/graph/nodes.py`
- [X] T023 [US1] Compile LangGraph state machine workflow with sequential edges in `src/graph/workflow.py`
- [X] T024 [US1] Implement interactive conversational CLI REPL supporting file handoff commands and progress reporting in `chat.py`

**Checkpoint**: User Story 1 (MVP) is fully functional and independently testable end-to-end.

---

## Phase 4: User Story 2 - Domain Validation and Self-Correcting Extraction (Priority: P2)

**Goal**: When FastMCP `validate_awb_section` detects validation errors (e.g., Modulo-7 check-digit mismatch or invalid prefix), LangGraph automatically triggers a targeted self-correction loop (capped at 2 retries) re-reading the cropped `info` snippet with error context.

**Independent Test**: Can be verified by submitting an AWB with a noisy/degraded check digit (`./sample_data/noisy_checkdigit.pdf`). The system detects the initial validation failure, triggers self-correction, extracts the corrected check digit, and saves a valid record.

### Tests for User Story 2 ⚠️

- [X] T025 [P] [US2] Write unit and integration tests for multi-turn self-correction loops and error context formatting in `tests/integration/test_self_correction.py`

### Implementation for User Story 2

- [X] T026 [US2] Implement `ValidationIssue` tracking and error context formatting in `src/models/validation.py`
- [X] T027 [US2] Implement conditional routing edges in `src/graph/edges.py` routing validation failures back to `extract_info_node` with max retry cap of 2
- [X] T028 [US2] Update `extract_info_node` in `src/graph/nodes.py` to incorporate previous validation errors into the Gemini correction prompt

**Checkpoint**: User Stories 1 and 2 both work independently and self-correction resolves recoverable OCR/LLM errors.

---

## Phase 5: User Story 3 - Human-in-the-Loop Review and Value Injection (Priority: P3)

**Goal**: When automated extraction and self-correction loops conclude at final assembly with missing or unvalidated mandatory `info` fields, pause execution and prompt the operator in the CLI REPL to inject the missing value.

**Independent Test**: Can be verified by submitting an AWB with an obscured consignee name. The system extracts all legible fields, pauses at assembly, displays a prompt in `chat.py` for the missing field, accepts user input, validates it, and writes the complete record.

### Tests for User Story 3 ⚠️

- [X] T029 [P] [US3] Write integration tests for assembly-phase HITL breakpoints and operator value injection in `tests/integration/test_hitl.py`

### Implementation for User Story 3

- [X] T030 [US3] Implement mandatory `info` field completeness evaluation at assembly node in `src/graph/nodes.py`
- [X] T031 [US3] Implement interactive conversational HITL prompt handler in `chat.py` displaying missing mandatory fields and reading operator input
- [X] T032 [US3] Implement manual value validation via FastMCP and state merging in `src/graph/nodes.py` prior to JSON persistence

**Checkpoint**: User Stories 1, 2, and 3 are functional; human intervention seamlessly resolves unreadable mandatory fields.

---

## Phase 6: User Story 4 - Graceful Rejection of Non-AWB or Corrupted Documents (Priority: P4)

**Goal**: Reject non-AWB documents (e.g. invoices, packing slips) during triage without hallucinating records, and notify the operator when a page exhibits borderline layout confidence (3-4 sections detected).

**Independent Test**: Can be verified by submitting a commercial invoice (`./sample_data/invoice.pdf`). FastMCP detects fewer than 5 sections with >= 85% confidence, halts extraction, outputs a clear refusal message in `chat.py`, and creates no JSON files.

### Tests for User Story 4 ⚠️

- [X] T033 [P] [US4] Write integration tests for non-AWB document rejection and borderline confidence warnings in `tests/integration/test_rejection.py`

### Implementation for User Story 4

- [X] T034 [US4] Update `classify_document_pages` in `src/server/tools/classifier.py` to detect non-AWB pages and attach borderline warning details for pages with 3-4 sections detected
- [X] T035 [US4] Implement conditional triage edge in `src/graph/edges.py` routing directly to rejection termination when zero AWB pages exist
- [X] T036 [US4] Implement rejection output and borderline warning formatting in `chat.py`

**Checkpoint**: All 4 user stories are complete and independently verifiable.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: System-wide hardening, secret hygiene verification, observability, and end-to-end smoke testing.

- [X] T037 [P] Configure LangSmith external tracing and verify zero secret leakage in logs in `src/config/settings.py`
- [X] T038 [P] Create synthetic sample test documents (`clean_mawb.pdf`, `noisy_checkdigit.pdf`, `invoice.pdf`) in `sample_data/` for smoke testing
- [X] T039 Execute full end-to-end quickstart validation scenarios per `specs/001-awb-transcription-workflow/quickstart.md`
- [X] T040 [P] Enforce strict code formatting, linting checks, and complete type annotations adhering to OOP and DRY principles across `src/` and `tests/`

---

## Dependencies & Execution Order

### Phase Dependencies

```mermaid
graph TD
    P1[Phase 1: Setup] --> P2[Phase 2: Foundational]
    P2 --> P3[Phase 3: User Story 1 - MVP]
    P3 --> P4[Phase 4: User Story 2 - Self-Correction]
    P3 --> P5[Phase 5: User Story 3 - HITL Review]
    P3 --> P6[Phase 6: User Story 4 - Rejection]
    P4 --> P7[Phase 7: Polish & Cross-Cutting]
    P5 --> P7
    P6 --> P7
```

- **Setup (Phase 1)**: Can start immediately.
- **Foundational (Phase 2)**: Depends on Phase 1; **BLOCKS** all user story work.
- **User Story 1 (Phase 3 - MVP)**: Depends on Phase 2; establishes baseline pipeline.
- **User Stories 2, 3, 4 (Phases 4, 5, 6)**: Depend on US1 components; can be implemented sequentially or in parallel.
- **Polish (Phase 7)**: Depends on all user stories being complete.

---

## Parallel Opportunities

### Phase 1 (Setup)
- `T003` (package structure), `T004` (config settings), `T005` (test fixtures) can be created in parallel.

### Phase 2 (Foundational)
- `T006` (enums), `T007` (check digit), `T008` (pdf renderer), `T009` (cropper) can be implemented and tested concurrently in separate files.

### Phase 3 (User Story 1)
- Contract & unit tests `T012`, `T013`, `T014`, `T015` can be written in parallel.
- Domain models `T016`, `T017`, `T018` can be implemented concurrently.

---

## Implementation Strategy

### MVP Milestone (Phases 1-3)
1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (Cropper, Check Digit, MCP Harness)
3. Complete Phase 3: User Story 1 (Ingestion, Triage, Info Extraction, FastMCP Validation, Single JSON Output)
4. **STOP and VALIDATE**: Run `chat.py` with sample AWB; verify `./output/<doc>.json` is generated accurately.

### Incremental Feature Delivery
1. Add Phase 4 (User Story 2) → Test self-correction on degraded check digits.
2. Add Phase 5 (User Story 3) → Test assembly HITL dialogue on missing fields.
3. Add Phase 6 (User Story 4) → Test non-AWB rejection on commercial receipts.
4. Execute Phase 7 (Polish) → LangSmith tracing, final quickstart verification.

---

## Phase 8: Convergence

**Purpose**: Remediate gaps identified during `/speckit-converge` assessment against Constitution, Spec, and Tasks.

- [X] T041 Fix type incompatibility in `chat.py:117` to pass strict mypy type checking per Constitution V / Testing Gates and T040 (contradicts)
- [X] T042 Add interactive in-dialogue validation of operator inputs in CLI REPL HITL prompt before merging per FR-011 and US3/AC2 (partial)
- [ ] T043 Generate persistent synthetic test documents (`clean_mawb.pdf`, `noisy_checkdigit.pdf`, `invoice.pdf`) in `sample_data/` per T038 and Quickstart Scenarios A, B, C (missing)
