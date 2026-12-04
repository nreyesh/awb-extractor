# Feature Specification: Production-Grade Local Web UI for Air Waybill Extraction

**Feature Branch**: `003-production-web-ui`

**Created**: 2026-09-29

**Status**: Draft

**Input**: User description: "User wnat you to shift from a CLI to Web UI. Also, it is mandatory to develop it as a production grade solution, which still will run locally."

## Clarifications

### Session 2026-09-29

- Q: How should the Human-in-the-Loop (HITL) review interface display documents and handle field corrections? → A: Side-by-side visual split viewer (Option A): The left panel displays the rendered document page and cropped section snippet (with zoom/pan and section highlighting), while the right panel presents editable waybill fields with real-time domain rule validation and approval controls.
- Q: How should document ingestion, concurrency, and job execution be structured? → A: Asynchronous background job queue with batch upload (Option A): Operators can upload multiple documents simultaneously. Files enter a local persistent job queue (backed by lightweight local SQLite persistence) with controlled concurrency, allowing background execution while operators review or inspect other documents.
- Q: How should the web application access boundary and authentication be managed? → A: Local single-operator workspace without authentication (Option A): The application runs on the local workstation bound strictly to localhost (`127.0.0.1`), providing frictionless, zero-login access for the workstation operator while preventing external network exposure.
- Q: Which Web UI architecture and frontend framework should be used to build the local production-grade interface? → A: FastAPI backend with React (TypeScript) SPA pre-bundled for single-port serving (Option A): FastAPI serves REST and SSE APIs while serving the compiled React static assets directly on http://127.0.0.1:8000.
- Q: How should the FastMCP tool microservice process be managed when launching the local web application? → A: Supervised background subprocess via single-command launcher (Option A): The application launcher automatically detects or spawns the FastMCP microservice on port 8001 as a managed child process with clean SIGTERM teardown, enabling single-command execution (uv run awb-web) while maintaining strict HTTP microservice decoupling.

### Session 2026-09-30

- Q: How should the system resume a failed process using the checkpointer? → A: Hybrid automatic and manual resumption via persistent SQLite checkpointer (Option A): LangGraph compiles with a persistent SQLite checkpointer keyed by job_id. Transient failures (e.g. LLM timeouts) automatically retry up to 2 times from the last completed node checkpoint without re-running triage or cropping; unrecovered failures transition to 'failed' with diagnostic error details and expose a 'Retry from Checkpoint' button in the Web UI.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Document Ingestion and Real-Time Extraction Dashboard (Priority: P1)

As a logistics operator,
I want to upload multi-page Air Waybill (AWB) documents (PDF and image formats) through an intuitive local web interface and observe live extraction progress across triage, layout classification, section extraction, and validation,
So that I can process freight documents without interacting with a command-line terminal and immediately see extraction status and results.

**Why this priority**: Shifting the primary document ingestion and transcription visualization from the CLI REPL to the web browser is the core capability requested. It establishes the foundational web user experience for daily logistics operations.

**Independent Test**: Can be fully tested by launching the local web interface, dragging and dropping or selecting a multi-page AWB PDF document, observing real-time progress indicators as the document advances through pipeline stages, and verifying that the extracted waybill records and generated JSON output file are displayed and accessible for download.

**Acceptance Scenarios**:

1. **Given** an operator navigating to the web dashboard, **When** they drag-and-drop or select an AWB document (PDF or image), **Then** the system accepts the file, displays it in the active processing view, and updates the stage progress indicator in real time as triage, page classification, and section extraction execute.
2. **Given** a successfully processed document containing one or more Master AWBs, **When** extraction completes, **Then** the interface displays an extraction summary (waybills discovered, page classifications, populated fields, processing duration) and enables one-click download of the consolidated output JSON file.
3. **Given** an uploaded file that contains no recognizable Air Waybill layouts (fewer than 5 of 6 sections detected at threshold confidence), **When** triage concludes, **Then** the UI clearly flags the document as rejected with an informative explanation of why it was not classified as an AWB.

---

### User Story 2 - Visual Human-in-the-Loop (HITL) Review and Field Correction (Priority: P2)

As a logistics data validator,
I want the web interface to flag documents with missing mandatory fields or validation discrepancies and present an interactive side-by-side visual review interface (displaying the rendered page and cropped section snippet alongside editable fields),
So that I can visually verify unreadable or missing waybill details, input corrections with real-time domain rule validation, and finalize the waybill before persistence.

**Why this priority**: In the CLI REPL, HITL prompts were limited to sequential text console questions without visual document context. A production-grade web UI must streamline operator intervention with visual inspection and instantaneous validation feedback, preventing corrupt data from entering logistics pipelines.

**Independent Test**: Can be fully tested by uploading an AWB document with missing mandatory fields or an invalid check-digit, confirming that the web interface routes the document into a "Needs Review" state, presents validation error messages, validates operator inputs in real time, and persists the validated waybill upon operator approval.

**Acceptance Scenarios**:

1. **Given** an extracted waybill with missing mandatory fields (e.g., Shipper Name, Consignee Address, AWB Number), **When** automated extraction completes, **Then** the interface transitions the document to "Needs Review", highlights each problematic field with the specific error or missing reason, and guides the operator to provide corrections.
2. **Given** an operator entering a corrected value in the review interface, **When** the value is typed or changed, **Then** the interface immediately validates the value against domain rules (e.g., IATA AWB check-digit rules, address completeness), displaying descriptive error messages if invalid and unlocking the approval action once all mandatory fields are valid.
3. **Given** an operator encountering a field that cannot be deciphered, **When** the operator chooses to skip the field or reject the waybill, **Then** the system records the operator's decision in the document audit metadata and updates the document status accordingly.

---

### User Story 3 - Persistent Local Document Management and Extraction Archive (Priority: P3)

As a logistics supervisor or workstation operator,
I want to access a persistent historical repository of all processed documents within the web UI, view status badges (Completed, Needs Review, Rejected), search or filter past extractions, and re-download outputs,
So that document history and extraction records remain durable and accessible across browser refreshes and application restarts.

**Why this priority**: A production-grade solution must not treat data as transient in-memory state. Operators need reliable access to past records, auditability of manual versus automated inputs, and the ability to retrieve previously extracted JSON files without re-running pipelines.

**Independent Test**: Can be fully tested by processing multiple documents, performing browser page reloads and local application restarts, and verifying that all historical records, statuses, extracted data, and exportable JSON files remain intact and searchable.

**Acceptance Scenarios**:

1. **Given** previously processed documents, **When** the operator opens the document repository view, **Then** a searchable list is displayed showing document names, processing timestamps, status badges, detected waybill counts, and actions to inspect or download.
2. **Given** a user refreshing the browser or restarting the local web application during or after processing, **When** the interface reloads, **Then** historical documents and persistent processing states are restored from local storage without data loss or corruption.
3. **Given** a completed document in the repository, **When** an operator clicks to inspect, **Then** the UI displays the full extracted waybill details, including whether fields were extracted automatically or injected during HITL review.

---

### User Story 4 - Local Operational Diagnostics and System Readiness (Priority: P4)

As a workstation administrator,
I want to view the real-time operational status of local supporting microservices (e.g., layout classification and domain validation), AI model connectivity, and local storage utilization directly in the web UI,
So that I can confirm system readiness and quickly troubleshoot local environmental or service issues without inspecting terminal log streams.

**Why this priority**: Production-grade local software must be self-diagnosing. Operators must know immediately if a background tool microservice is down, if an API key is missing or invalid, or if disk storage is inaccessible, accompanied by clear corrective guidance.

**Independent Test**: Can be fully tested by checking the system diagnostics panel in the web UI under normal conditions (all services healthy) and under simulated service unavailability (e.g., microservice offline), verifying that clear health indicators and actionable troubleshooting instructions are presented.

**Acceptance Scenarios**:

1. **Given** the web application is running, **When** the operator opens the system health or status view, **Then** real-time connectivity indicators display the status of the layout microservice, the domain validator, AI model API accessibility, and output directory write permissions.
2. **Given** an external dependency failure (e.g., layout microservice unreachable or API quota exceeded), **When** an extraction is attempted, **Then** the UI presents a graceful, descriptive error banner with actionable recovery steps rather than a generic application crash.

---

### Edge Cases

- What happens when a user uploads an unsupported file type (e.g., `.docx`, `.exe`) or a corrupted/empty PDF? The UI must immediately reject the file at the drop zone with a clear validation message indicating supported formats (PDF, PNG, JPG, TIFF) and maximum allowable file size.
- What happens if the browser connection drops or the process fails mid-extraction? The system preserves the last completed node state in the local SQLite checkpointer (keyed by job_id). On restart or retry, the pipeline resumes execution from the exact point of failure without re-executing triage or image cropping.
- What happens if an uploaded PDF contains 50+ pages? The UI must handle large multi-page documents gracefully with paginated preview and progress counters without freezing the browser interface.
- What happens when multiple documents are uploaded concurrently? The system enqueues all submitted documents into a local asynchronous job queue, assigns individual tracking identifiers, and processes them with controlled local concurrency while streaming independent status updates for each document without blocking the UI.
- What happens if a local operator tries to modify an already finalized/approved document? Finalized documents must be read-only in the archive, with an option to create a new revision or re-trigger extraction if re-processing is desired.
- What happens if port 8000 or port 8001 is already bound by an unrelated application? The application launcher verifies port availability during pre-flight checks. If port 8000 is occupied, or if port 8001 is bound by a process that does not respond as a healthy FastMCP server, the launcher halts startup immediately and presents an actionable message indicating which port is blocked and instructing the operator to free the port or terminate the conflicting process.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The web interface MUST provide a document upload dropzone interface supporting drag-and-drop and standard file picker for PDF and image (PNG, JPG, TIFF) files up to 50MB.
- **FR-002**: The system MUST stream or update document processing progress in real time, displaying active pipeline stages (document ingestion, layout analysis, page classification, section cropping, AI transcription, and schema validation).
- **FR-003**: The web interface MUST present page classification outcomes for every page of an uploaded document, clearly identifying pages confirmed as Air Waybills (>=5 of 6 sections detected at threshold confidence) and explaining non-AWB classifications.
- **FR-004**: The system MUST persist all transcribed waybills and processing states to local storage (`./output/<document_name>.json` and metadata stores) conforming strictly to local data boundary standards.
- **FR-005**: The web interface MUST provide a Human-in-the-Loop (HITL) review view whenever mandatory waybill fields are missing or fail domain schema validation, blocking final persistence until resolved or explicitly skipped.
- **FR-006**: The HITL review interface MUST validate user-entered field values in real time against domain rules (e.g., IATA airline prefixes, check-digit validation, discrete address components) and provide clear field-level error messages.
- **FR-007**: The HITL review interface MUST provide a side-by-side visual split viewer displaying the rendered document page and cropped section snippet alongside editable waybill fields with real-time domain validation feedback and zoom/pan inspection controls.
- **FR-008**: The system MUST support asynchronous batch document ingestion via a local background job queue with controlled local concurrency (1–2 active workers), allowing operators to upload multiple documents concurrently, track individual processing stages in real time, and continue interacting with completed or reviewable documents without blocking the application.
- **FR-009**: The web application access boundary MUST be governed by a local single-operator model without authentication, bound strictly to the local loopback interface (`127.0.0.1`) to ensure zero-friction workstation use while preventing external network exposure.
- **FR-010**: The web interface MUST provide a document repository/history view displaying past processed documents, their statuses (Completed, Needs Review, Rejected), waybill counts, and timestamps.
- **FR-011**: The web interface MUST provide one-click download of the consolidated output JSON file and visual inspection of extracted fields for any processed document.
- **FR-012**: The web interface MUST provide a system status and health indicator showing the operational state of supporting microservices (FastMCP layout and validation tools), AI model connectivity, and local storage paths.
- **FR-013**: The web application MUST remain fully functional when deployed and operated strictly in a local offline/intranet environment (excepting outbound AI model API calls configured via local environment variables).
- **FR-014**: The web application MUST be packaged as a single-command deployable local service where the FastAPI backend serves both REST/SSE APIs and pre-bundled static frontend assets on a unified local port (`http://127.0.0.1:8000`).
- **FR-015**: The application launcher MUST supervise the FastMCP microservice lifecycle on port 8001, automatically detecting existing instances or spawning a managed background subprocess and terminating it cleanly upon application shutdown.
- **FR-016**: The system MUST utilize a persistent LangGraph checkpointer (keyed by job_id) to persist graph state after each completed node, enabling automatic background retries for transient failures and manual operator resumption from the exact point of failure without re-running completed triage or cropping operations.

### Key Entities

- **Document Job**: Represents an uploaded file submitted for processing. Attributes include: unique job identifier, file name, original file size, upload timestamp, total page count, current processing stage, overall status (`queued`, `processing`, `needs_review`, `completed`, `rejected`, `failed`), and output file path.
- **Page Layout Result**: Represents the layout triage for an individual document page. Attributes include: page number, classification status (`is_awb`), detected sections count, section details (section name, normalized bounding box coordinates, confidence score), and borderline notices.
- **Waybill Record**: Represents the discrete transcribed logistics data for an individual confirmed Air Waybill. Attributes include: AWB identification (prefix, serial/number, check-digit validity), party details (Shipper and Consignee decomposed into name, street address, city, state/province, postal code, country), issuing agent details, section validation status, and audit flags (indicating whether each field was auto-extracted or manually corrected).
- **System Health Report**: Represents the current diagnostic status of local services. Attributes include: layout analysis service status, domain validation service status, AI model provider accessibility, and local storage read/write status.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Operators can complete document ingestion and initiate transcription in under 5 seconds from opening the web interface.
- **SC-002**: Real-time progress updates reflect stage transitions in the web UI within 500 milliseconds of state changes in the underlying processing graph.
- **SC-003**: 100% of documents requiring Human-in-the-Loop review are caught and routed to the review interface prior to finalizing JSON persistence, ensuring zero unvalidated mandatory field omissions.
- **SC-004**: Field validation feedback in the HITL review interface is presented to the operator in under 300 milliseconds upon entering or editing a field value.
- **SC-005**: 100% of historical document jobs, extracted waybill records, and output JSON files remain accessible and downloadable across browser refreshes and local service restarts.
- **SC-006**: Users can review and finalize a flagged waybill in under 60 seconds using the web review interface, representing a >50% time reduction compared to sequential command-line text prompts.
- **SC-007**: Operators can launch the complete local web application and supervised FastMCP microservice using a single terminal command (`uv run awb-web`) in under 3 seconds without managing background processes manually.
- **SC-008**: Resuming a failed or interrupted document job from a checkpoint completes in under 50% of the initial end-to-end processing time by completely bypassing previously completed layout triage and cropping stages.


## Assumptions

- The solution is designed to run locally on the operator's workstation with local filesystem access to input documents and the `./output/` directory.
- The web interface will be accessed via modern desktop browsers (Chrome, Edge, Firefox, Safari) at standard desktop resolutions (1280x720 or higher).
- The React single-page application is pre-bundled into static distribution assets served directly by the Python FastAPI server, requiring no Node.js runtime on the operator workstation.
- The FastMCP microservice remains strictly decoupled over HTTP on port 8001 and is supervised automatically by the web application launcher.
- Supporting FastMCP tool microservices (YOLO layout analysis and domain validation) and external LLM APIs (Gemini) will be configured and launched locally via environment variables as defined in project standards.
- Production-grade local criteria entails robust state persistence, responsive real-time UI feedback, automated error recovery, comprehensive input validation, and clean architectural separation between web presentation and backend extraction services.
- Multi-language localization is out of scope for the initial release; the user interface and domain terms will be in English.
