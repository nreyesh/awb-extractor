# Implementation Plan: Separate Address Fields for Shipper and Consignee

**Branch**: `002-separate-address-fields` | **Date**: 2026-09-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-separate-address-fields/spec.md`

## Summary

Update the Air Waybill information extraction data process to decompose shipper and consignee address blocks into discrete geographic components: street address, city, state/province, postal/ZIP code, and country. Cleanse the street address fields (`shipper_address` and `consignee_address`) so they strictly contain physical street-level location lines free of city, state, country, postal code, telephone numbers, and tax identification tags. Enforce that the mandatory fields required for transcription validation are strictly the AWB prefix, AWB serial number, shipper company name, shipper street address, shipper country, consignee company name, consignee street address, and consignee country, while city, state/province, and postal code are optional to accommodate global document format variations.

---

## Technical Context

**Language/Version**: Python 3.12+ managed exclusively via `uv`.

**Primary Dependencies**: `langgraph`, `fastmcp`, `langchain-mcp-adapters`, `langchain-google-genai`, `pillow`, `pydantic` v2, `python-dotenv`.

**Storage**: Local filesystem for intermediate image crops (`./temp/crops/`) and consolidated shipment outputs (`./output/<document_name>.json`).

**Testing**: `pytest`, `pytest-asyncio` covering unit models, FastMCP tool contract validation, and LangGraph workflow integration with deterministic mocks.

**Target Platform**: Linux / POSIX-compatible workstations.

**Project Type**: Dual-process architecture (FastMCP microservice over HTTP + LangGraph agent CLI REPL).

**Performance Goals**: Info section vision extraction latency < 2 seconds; overall document processing time overhead <= 15% compared to single-field address extraction baseline.

**Constraints**: Strict secret hygiene (`.env` never committed or logged); strict schema validation with IATA Modulo-7 check digit; non-breaking flat serialization for `info_section`.

**Scale/Scope**: Info section extraction and validation across Master Air Waybills (MAWB) with readiness for House Air Waybills (HAWB).

---

## Constitution Check

*GATE: All checks verified against `.specify/memory/constitution.md`.*

| Principle / Rule | Compliance Analysis | Status |
|------------------|---------------------|--------|
| **I. Pythonic OOP & DRY Foundation** | Domain models (`InfoSection`) and validators maintain single-source-of-truth definitions shared across FastMCP server, agent graph, and REPL. Managed via `uv`. | **PASS** |
| **II. Strict Schema Validation & Self-Correction** | Updated Pydantic schema enforces mandatory non-empty strings (`airline_prefix`, `awb_number`, `shipper_name`, `shipper_address`, `shipper_country`, `consignee_name`, `consignee_address`, `consignee_country`) and normalizes optional fields. Schema failures trigger LangGraph self-correction loops. | **PASS** |
| **III. Decoupled Microservice & Tooling (FastMCP-First)** | `validate_awb_section` tool on FastMCP microservice is updated to validate the decomposed schema over HTTP (`streamable-http`). | **PASS** |
| **IV. Deterministic Fan-Out/Fan-In & HITL Transparency** | Assembly node evaluates missing mandatory fields. HITL in CLI REPL prompts operator strictly for missing mandatory items (e.g. shipper country), never blocking on optional city/state/postal fields. | **PASS** |
| **V. Observability & Minimal Log Pollution** | Clean REPL dialogue. TDD verification with updated unit tests, FastMCP contract tests, and graph integration tests. | **PASS** |
| **Security & Secrets Hygiene** | All Gemini API calls use keys loaded strictly from `.env`. Zero secrets exposed. | **PASS** |

---

## Project Structure

### Documentation (this feature)

```text
specs/002-separate-address-fields/
├── spec.md              # Feature specification
├── plan.md              # This implementation plan
├── research.md          # Architectural decisions & research consolidation
├── data-model.md        # Data models, schema updates, and validation rules
├── quickstart.md        # Runnable verification scenarios
├── contracts/           # Interface and schema contracts
│   ├── fastmcp-tools.json   # FastMCP validate_awb_section tool contract
│   ├── output-schema.json   # Output JSON schema for ./output/<doc>.json
│   └── cli-interface.md     # CLI REPL HITL and command protocol
└── checklists/          # Quality validation checklists
    └── requirements.md  # Requirements completeness checklist
```

### Source Code Layout

```text
src/
├── config/
│   └── settings.py          # Environment settings
├── models/
│   ├── enums.py             # Domain enums
│   ├── validation.py        # IATA Modulo-7 validation logic
│   └── waybill.py           # InfoSection & AirWaybillRecord models (UPDATED)
├── server/
│   ├── mcp_server.py        # FastMCP server runner
│   └── tools/
│       └── validator.py     # validate_awb_section tool implementation
├── graph/
│   ├── state.py             # LangGraph state schema
│   ├── nodes.py             # Extraction prompt & assemble HITL list (UPDATED)
│   ├── edges.py             # Routing & self-correction conditional edges
│   └── workflow.py          # Compiled LangGraph workflow
└── services/
    ├── cropper.py           # DocumentCropper (Pillow)
    ├── pdf_renderer.py      # PDF to image renderer
    └── mcp_client.py        # FastMCP client adapter

chat.py                      # Interactive CLI REPL (UPDATED)

tests/
├── conftest.py              # Test fixtures (UPDATED)
├── contract/
│   └── test_mcp_validator.py # FastMCP contract tests (UPDATED)
├── unit/
│   └── test_models.py       # Pydantic schema unit tests (UPDATED)
└── integration/
    ├── test_graph_flow.py   # End-to-end graph state flow tests (UPDATED)
    └── test_hitl.py         # HITL operator prompt tests (UPDATED)
```

**Structure Decision**: Single project architecture extending existing models in `src/models/waybill.py`, extraction prompts and assembly logic in `src/graph/nodes.py`, HITL probe in `chat.py`, and test fixtures in `tests/`.

---

## Complexity Tracking

> No violations of constitutional principles. No architectural changes requiring exceptions.
