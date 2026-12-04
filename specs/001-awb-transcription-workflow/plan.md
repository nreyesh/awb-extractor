# Implementation Plan: Air Waybill (AWB) Transcription Agentic Workflow

**Branch**: `001-awb-transcription-workflow` | **Date**: 2026-09-23 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-awb-transcription-workflow/spec.md`

## Summary

Build a local-first, cloud-ready agentic transcription system for logistics Air Waybills (AWBs) adhering to Python OOP and DRY principles. The system implements a dual-process architecture:
1. A **FastMCP microservice** running over HTTP (`streamable-http`) that hosts `classify_document_pages` (YOLO layout analysis detecting 6 sections: `info`, `issuer`, `routing`, `cargo`, `charge`, `signature`, requiring >= 5 sections at >= 85% confidence for AWB confirmation) and `validate_awb_section` (strict Pydantic schema validation with IATA Modulo-7 check-digit validation).
2. A **LangGraph agent orchestrator** driving an interactive conversational CLI REPL (`chat.py`) that manages document file handoffs, in-process physical image cropping via Pillow (`DocumentCropper`), parallel extraction via Gemini Flash-Lite focused on the `info` section, automated self-correction loops for validation discrepancies, assembly-phase Human-in-the-Loop review for missing mandatory fields, and persistence of all waybills into a single consolidated JSON file per document (`./output/<document_name>.json`).

---

## Technical Context

**Language/Version**: Python 3.12+ managed exclusively via `uv`.

**Primary Dependencies**: `langgraph`, `fastmcp`, `langchain-mcp-adapters`, `langchain-google-genai`, `pillow`, `pydantic` v2, `pypdf`, `pdf2image`, `python-dotenv`.

**Storage**: Local filesystem for intermediate image crops (`./temp/crops/`) and output shipment files (`./output/<document_name>.json`).

**Testing**: `pytest`, `pytest-asyncio`, with mocked FastMCP client/server adapters and deterministic LLM response fixtures.

**Target Platform**: Linux / POSIX-compatible workstations.

**Project Type**: Dual-process microservice + interactive conversational CLI REPL.

**Performance Goals**: End-to-end document transcription in under 30 seconds for standard documents; FastMCP tool latency < 2 seconds per invocation.

**Constraints**: Strict secret hygiene (all credentials in `.env`, added to `.gitignore`, never printed in logs); zero network binary image transport over MCP (in-process cropping via Pillow); 100% type-annotated public APIs.

**Scale/Scope**: Phase 1 implements Master Air Waybills (MAWB) with end-to-end extraction and validation of the mandatory `info` section, with architectural readiness for the remaining 5 layout sections and House AWBs (HAWB).

---

## Constitution Check

*GATE: All checks verified against `.specify/memory/constitution.md`.*

| Principle / Rule | Compliance Analysis | Status |
|------------------|---------------------|--------|
| **I. Pythonic OOP & DRY Foundation** | Python >= 3.12 managed with `uv`. System is structured into single-responsibility classes (`DocumentCropper`, `MCPClientAdapter`, `AWBValidator`, `GraphWorkflow`). Single source of truth for Pydantic schemas. | **PASS** |
| **II. Strict Schema Validation & Self-Correction** | Pydantic v2 models enforce IATA Modulo-7 check-digit validation and non-empty mandatory fields. Validation errors feed directly into LangGraph self-correction loops (capped at 2 retries). | **PASS** |
| **III. Decoupled Microservice & Tooling (FastMCP-First)** | FastMCP runs as an independent local HTTP microservice (`streamable-http`). The LangGraph agent communicates purely via standard MCP adapters (`langchain-mcp-adapters`). | **PASS** |
| **IV. Deterministic Fan-Out/Fan-In & HITL Transparency** | LangGraph state graph executes triage, in-process cropping, extraction, validation, and assembly. Missing mandatory fields trigger conversational HITL in the CLI REPL at final assembly. Output saved to `./output/<document_name>.json`. | **PASS** |
| **V. Observability & Minimal Log Pollution** | CLI REPL maintains clean user dialogue. Verbose LLM and graph tracing routed externally via LangSmith. TDD unit, contract, and integration test suites implemented with deterministic mocks. | **PASS** |
| **Security & Secrets Hygiene** | `GEMINI_API_KEY` and `LANGSMITH_API_KEY` loaded exclusively from local `.env`. `.env` registered in `.gitignore`. No credentials hardcoded or logged. | **PASS** |

---

## Project Structure

### Documentation (this feature)

```text
specs/001-awb-transcription-workflow/
├── spec.md              # Feature specification
├── plan.md              # This implementation plan
├── research.md          # Architectural research & technical decisions
├── data-model.md        # Pydantic schemas, domain entities, & state transitions
├── quickstart.md        # Setup, execution, & testing verification guide
├── checklists/
│   └── requirements.md  # Specification quality validation checklist
└── contracts/
    ├── fastmcp-tools.json   # FastMCP microservice tool schemas
    ├── output-schema.json   # Persisted shipment output schema
    └── cli-interface.md     # CLI REPL protocol & interaction contract
```

### Source Code Layout (Repository Root)

```text
.
├── chat.py                           # Interactive CLI REPL entrypoint
├── pyproject.toml                    # uv project configuration & dependencies
├── .env.example                      # Template for required environment variables
├── .gitignore                        # Git ignore excluding .env, output/, temp/, .venv/
├── src/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py               # Environment configuration & constants
│   ├── models/
│   │   ├── __init__.py
│   │   ├── enums.py                  # SectionName, TriageOutcome, WaybillType, ValidationStatus
│   │   ├── document.py               # DocumentShipmentRecord & PageClassificationResult
│   │   ├── waybill.py                # AirWaybillRecord & InfoSection schemas
│   │   └── validation.py             # ValidationIssue & IATA check-digit validator
│   ├── services/
│   │   ├── __init__.py
│   │   ├── pdf_renderer.py           # Converts PDF pages into local image files
│   │   ├── cropper.py                # DocumentCropper (Pillow in-process cropping)
│   │   └── mcp_client.py             # LangChain MCP adapter client connecting to FastMCP
│   ├── graph/
│   │   ├── __init__.py
│   │   ├── state.py                  # GraphState TypedDict
│   │   ├── nodes.py                  # Triage, crop, extract, validate, assemble nodes
│   │   ├── edges.py                  # Conditional routing logic for self-correction & HITL
│   │   └── workflow.py               # Compiled LangGraph state machine
│   └── server/
│       ├── __init__.py
│       ├── mcp_server.py             # FastMCP HTTP microservice entrypoint
│       └── tools/
│           ├── __init__.py
│           ├── classifier.py         # classify_document_pages tool implementation
│           └── validator.py          # validate_awb_section tool implementation
└── tests/
    ├── conftest.py                   # Shared pytest fixtures, sample images, & mocks
    ├── unit/
    │   ├── test_models.py            # Pydantic serialization & schema tests
    │   ├── test_check_digit.py       # IATA Modulo-7 check-digit validation tests
    │   ├── test_pdf_renderer.py      # PDF page rendering tests
    │   └── test_cropper.py           # DocumentCropper pixel slicing tests
    ├── contract/
    │   ├── test_mcp_classifier.py    # Contract tests for classify_document_pages
    │   └── test_mcp_validator.py     # Contract tests for validate_awb_section
    └── integration/
        ├── test_graph_flow.py        # End-to-end graph state transitions (mocked LLM)
        ├── test_self_correction.py   # Multi-turn self-correction loop tests
        ├── test_hitl.py              # Assembly-phase HITL breakpoint & injection tests
        ├── test_rejection.py         # Non-AWB rejection & borderline warning tests
        └── test_cli_repl.py          # CLI command parsing & file handoff smoke tests
```

**Structure Decision**: A modular, decoupled architecture reflecting the dual-process model. Tools reside cleanly in `src/server/` while the orchestrator and domain services reside in `src/services/` and `src/graph/`.

---

## Complexity Tracking

> *Zero constitution violations. No complexity exemptions required.*

| Aspect | Selected Pattern | Simpler Alternative Rejected Because |
|--------|------------------|-------------------------------------|
| Dual-Process Microservice | FastMCP over HTTP (`streamable-http`) | Direct in-process imports violate Constitution Principle III (FastMCP-First tooling architecture). |
| Image Cropping | In-process Pillow service (`DocumentCropper`) | Transferring high-res images over HTTP to a remote tool adds unnecessary network latency and serialization overhead. |
| Orchestration | LangGraph State Machine with Map-Reduce | Ad-hoc procedural scripts cannot reliably handle conditional self-correction loops or multi-page fan-out. |
