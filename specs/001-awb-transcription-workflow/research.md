# Research & Architectural Decisions: AWB Transcription Agentic Workflow

**Feature**: `001-awb-transcription-workflow`
**Date**: 2026-09-23

## Technical Decisions & Research Consolidation

### 1. FastMCP Server Architecture & Transport (`streamable-http`)

- **Decision**: Implement the tools microservice using FastMCP over HTTP with `streamable-http` transport running locally on `http://127.0.0.1:8000/mcp`.
- **Rationale**:
  - The Constitution (Principle III) requires decoupling tools from the agent orchestrator via MCP.
  - Stdio transport is brittle for dual-process multi-client debugging and CLI REPLs because standard I/O streams are shared with the terminal.
  - `streamable-http` provides a robust, streamable HTTP connection that works reliably with `langchain-mcp-adapters` while allowing independent lifecycle management, logging, and inspection.
- **Tools Registered**:
  1. `classify_document_pages`: Accepts PDF/image path; converts PDF pages to images; runs layout model (YOLO); returns page classification (is AWB if >= 5 of 6 sections detected with >= 0.85 confidence) and bounding boxes for `info`, `issuer`, `routing`, `cargo`, `charge`, `signature`.
  2. `validate_awb_section`: Accepts section type (`"info"`) and dictionary of extracted fields; executes strict Pydantic model validation with IATA rules; returns `{ "valid": true }` or `{ "valid": false, "errors": [...] }`.
- **Alternatives Considered**:
  - *Stdio Transport*: Discarded due to stream collisions with interactive CLI REPL.
  - *Direct in-process function imports*: Discarded because Constitution Principle III explicitly mandates microservice decoupling over standard MCP adapters.

---

### 2. Orchestration Engine (LangGraph State Machine)

- **Decision**: Use `langgraph` state graph with a map-reduce pattern, conditional routing for validation self-correction, and an assembly breakpoint for Human-in-the-Loop review.
- **Rationale**:
  - Declarative state machine provides deterministic transitions between document ingestion, page triage, section extraction, validation loops, and HITL.
  - Map-reduce allows parallel section processing (essential when subsequent sections are activated) while maintaining unified document state.
  - Self-correction is modeled cleanly as a conditional edge: `validate_node -> is_valid? -> (yes: assemble_node | no: re_extract_node)`. Max retries are capped at 2 iterations to avoid infinite loops.
  - HITL breakpoint occurs after assembly: if any mandatory field is missing, the graph yields control to the REPL input handler before persistence.
- **Alternatives Considered**:
  - *Sequential Procedural Script*: Discarded due to lack of declarative state tracking, inability to fan-out, and poor testing ergonomics.
  - *CrewAI / Autogen multi-agent chat*: Discarded because multi-agent chatter introduces high token overhead and non-deterministic behavior for what is fundamentally a structured document pipeline.

---

### 3. Model Inference & Token Optimization (Gemini Flash-Lite + Local Cropping)

- **Decision**: Use `langchain-google-genai` with Gemini 1.5/2.5/3.5 Flash-Lite multimodal capabilities, coupled with in-process local image cropping via `Pillow`.
- **Rationale**:
  - Flash-Lite offers sub-second vision inference latencies at exceptionally low cost.
  - Physical cropping of the `info` section locally before submitting to Gemini eliminates background noise (other sections, carrier disclaimers, charge blocks), preventing spatial hallucinations and reducing image token payloads by ~70%.
  - Pydantic structured output parsing via `model.with_structured_output(InfoSectionModel)` guarantees type conformity at extraction time.
- **Alternatives Considered**:
  - *Full-page submission to Gemini with bounding box prompts*: Discarded due to higher latency, increased token consumption, and observed hallucinations on crowded waybill layouts.
  - *Remote cropping tool on FastMCP*: Discarded because sending raw high-res images back and forth over HTTP between two processes on the same machine adds needless serialization latency.

---

### 4. PDF Rendering & In-Process Image Cropping (`DocumentCropper`)

- **Decision**: Encapsulate PDF-to-image rendering and image cropping in an internal agent service class `DocumentCropper` using `pypdf` / `pdf2image` and `Pillow`.
- **Rationale**:
  - Satisfies Constitution Principle I (OOP & DRY Foundation): single source of truth for coordinate conversion and image slicing.
  - Converts normalized YOLO coordinates (`[x_min, y_min, x_max, y_max]` in 0.0-1.0 range) to integer pixel boundaries based on image dimensions.
  - Saves intermediate crops to a managed local temporary directory (`./temp/crops/`) with deterministic file naming (`<doc_id>_p<page>_<section>.png`).
- **Alternatives Considered**:
  - *Ad-hoc cropping code inside graph nodes*: Discarded as a violation of DRY and OOP principles.

---

### 5. IATA Air Waybill Domain Validation (Check Digit & Formats)

- **Decision**: Implement strict Pydantic validators enforcing standard IATA rules:
  - **Airline Prefix**: Exactly 3 numeric digits (e.g., `001` for American Airlines, `020` for Lufthansa).
  - **Serial Number & Check Digit**: Standard 8-digit format where the first 7 digits are the sequential serial number, and the 8th digit is the Modulo-7 check digit (`serial[:7] % 7 == int(serial[7])`).
  - **Airport Codes**: Exactly 3 uppercase alphabetic characters matching standard IATA airport codes.
- **Rationale**:
  - Eliminates corrupt logistics records at the validation gate.
  - Clear, human-readable error messages are generated on failure, directly informing the self-correction prompt for the LLM.
- **Alternatives Considered**:
  - *Loose regex-only validation*: Discarded because it fails to catch mathematical check-digit errors.
