# Feature Specification: Air Waybill (AWB) Transcription Agentic Workflow

**Feature Branch**: `001-awb-transcription-workflow`

**Created**: 2026-09-22

**Status**: Draft

**Input**: User description: "Build the Air Waybill (AWB) transcription agentic workflow based on docs/air_waybill_agent_handoff.md"

## Clarifications

### Session 2026-09-22

- Q: How should the interactive Command-Line Interface (CLI REPL) interaction model and command syntax be structured for the operator? → A: Conversational agent REPL accepting natural language file handoffs (e.g., "Transcribe ./sample.pdf") and contextual prompts for HITL field injection.
- Q: How should the system process multi-page PDF documents when handed off in the CLI REPL? → A: Treat each uploaded document as a collection of pages containing Master Air Waybills (MAWB) and/or House Air Waybills (HAWB); the system iterates through the entire document first to discover all AWBs present (resulting in: no AWB found, at least one MAWB, or at least one MAWB and one or more HAWBs) before transcribing detected waybills.
- Q: Under what specific conditions should the agent pause transcription to trigger a Human-in-the-Loop (HITL) prompt in the CLI REPL? → A: Human intervention occurs when the automated process finalizes (during assembly); the operator is prompted only for missing mandatory fields. Layout output classifies pages across 6 sections (info, issuer, routing, cargo, charge, signature) with normalized bounding boxes [x_min, y_min, x_max, y_max] and confidence scores.
- Q: How should transcribed records be structured and persisted on disk? → A: Save all transcribed waybills from an uploaded document into a single consolidated JSON file per document, named after the input document (e.g., `./output/<document_name>.json`), rather than separate per-page files.

### Session 2026-09-23

- Q: Which specific tool capabilities should be hosted on the FastMCP microservice versus handled internally by the LangGraph agent process? → A: FastMCP microservice hosts layout analysis (YOLO model exposing `classify_document_pages` with 6 detectable sections: `info`, `issuer`, `routing`, `cargo`, `charge`, `signature`) and domain validation (`validate_awb_section` enforcing Pydantic IATA rules). Local image cropping and JSON persistence remain in-process agent utilities. For initial implementation: all AWBs are treated as Master Air Waybills (MAWB), and extraction focuses specifically on the 'info' section (AWB 3-digit prefix, number/serial, Shipper Name & Address, Consignee Name & Address, and Issuing Carrier's Agent Name & City).
- Q: How should the physical image cropping of detected sections be executed within the architecture? → A: Physical image cropping is performed in-process by an internal agent service class (`DocumentCropper`) using Pillow, converting normalized bounding boxes to pixel slices. The FastMCP layout tool is named `classify_document_pages`; it converts PDF pages to images and evaluates the 6 layout sections (`info`, `issuer`, `routing`, `cargo`, `charge`, `signature`). A page is classified as an AWB if and only if at least 5 of the 6 sections are detected with a confidence level of at least 85% (>=0.85). For every AWB page, it returns detected sections with `section_name`, normalized `bbox`, and `confidence`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Core End-to-End AWB Ingestion, Triage, and Info Section Transcription (Priority: P1)

A logistics clerk interacts with the system via a continuous conversational CLI REPL session, submitting document files (e.g., "Transcribe ./batch.pdf"). The system treats the uploaded document as a collection of pages and calls the FastMCP microservice `classify_document_pages` tool. The tool renders PDF pages into images and runs layout analysis searching for 6 sections (`info`, `issuer`, `routing`, `cargo`, `charge`, `signature`). A page is confirmed as an Air Waybill if at least 5 of the 6 sections are detected with >= 85% confidence. In this initial phase, all confirmed AWBs are treated as Master Air Waybills (MAWB).

For each confirmed AWB page, an internal agent service class (`DocumentCropper`) physically crops the `info` section locally from the page image using Pillow and submits the snippet to the LLM (Gemini Flash-Lite). The system extracts core waybill identification and party fields: AWB Prefix (3 digits) and AWB Number, Shipper Name and Address, Consignee Name and Address, and Issuing Carrier's Agent Name and City. The extracted data is validated via FastMCP's `validate_awb_section` tool against Pydantic schema rules, and the complete record is persisted to a single structured JSON file named after the input document (e.g., `./output/batch.json`) while maintaining the active REPL session.

**Why this priority**: Establishing the end-to-end integration between the conversational CLI, FastMCP microservice, in-process Pillow image cropping, Gemini extraction, and schema validation on the primary `info` section proves the entire architecture slice while delivering immediate value.

**Independent Test**: Can be fully tested by submitting an AWB document file via conversational instruction in the CLI REPL. The system detects the AWB layout (>=5 sections at >=85% confidence), crops the `info` section locally, extracts waybill prefix/number and parties, validates them via FastMCP, and writes a single consolidated JSON file named after the document without manual intervention.

**Acceptance Scenarios**:

1. **Given** an uploaded document (e.g., `sample.pdf`), **When** the user submits the file in the CLI REPL, **Then** FastMCP's `classify_document_pages` classifies the page as an AWB, `DocumentCropper` crops the `info` region locally, the agent extracts the AWB prefix (3 digits), AWB number, Shipper Name/Address, Consignee Name/Address, and Issuing Agent Name/City, validates the data via FastMCP, and saves `./output/sample.json`.
2. **Given** an uploaded document with multiple pages of Master AWBs, **When** triage completes, **Then** the system extracts the `info` section for each waybill and writes all transcribed records into the single document-named JSON file.

---

### User Story 2 - Domain Validation and Self-Correcting Extraction (Priority: P2)

When an AWB `info` section exhibits visual noise, degraded scan quality, or ambiguous characters, the system validates the extracted fields via FastMCP against standard air freight rules (e.g., 3-digit prefix format, check-digit algorithms). If validation fails, FastMCP returns explicit schema error details, and LangGraph automatically triggers a targeted self-correction re-examination of the cropped `info` snippet before finalizing.

**Why this priority**: Automated error detection and self-correction dramatically reduces human operator workload and prevents corrupted logistics data from entering downstream billing and tracking systems.

**Independent Test**: Can be tested by providing an AWB document with a visually noisy or ambiguous check digit or prefix in the `info` section. The system detects the initial validation failure, re-evaluates the `info` crop with error feedback, resolves the discrepancy, and outputs a valid record.

**Acceptance Scenarios**:

1. **Given** an extracted AWB number that violates the check-digit rule, **When** FastMCP domain validation runs, **Then** it returns validation error details and the agent executes an automated self-correction loop targeting the `info` section to correct the transcription.
2. **Given** missing address components detected during schema validation, **When** self-correction runs, **Then** the LLM re-reads the snippet specifically seeking street and city details.

---

### User Story 3 - Human-in-the-Loop Review and Value Injection (Priority: P3)

When automated extraction and self-correction loops finalize during the assembly phase, the system inspects the record for mandatory `info` section fields. If any mandatory field (AWB Prefix, AWB Number, Shipper Name, Shipper Address, Consignee Name, Consignee Address, Issuing Agent Name, Issuing Agent City) remains missing or invalid, the system presents an interactive prompt in the CLI REPL displaying only the missing mandatory fields. The operator supplies or confirms the values, and the system merges them to finalize the shipment record.

**Why this priority**: Unreadable physical documents occasionally require human judgment. Providing a targeted review at final assembly ensures no shipment processing gets stuck indefinitely while maintaining 100% data integrity without operator alert fatigue.

**Independent Test**: Can be tested by supplying an AWB document with an intentionally obscured consignee name or agent city. The system successfully extracts legible fields, reaches final assembly, prompts the operator specifically for the missing mandatory field in the CLI REPL, incorporates the operator's response, and produces the complete record.

**Acceptance Scenarios**:

1. **Given** an AWB document where a mandatory `info` field (e.g., Consignee Name or Agent City) is missing upon final assembly, **When** automated extraction concludes, **Then** the CLI REPL displays a summary table of the missing mandatory fields and prompts the user for manual entry.
2. **Given** a conversational prompt in the REPL for a missing mandatory field, **When** the user provides the accurate value, **Then** the system validates the entered value, merges it into the assembled document record, and saves the final file.

---

### User Story 4 - Graceful Rejection of Non-AWB or Corrupted Documents (Priority: P4)

A user provides a file that is not an Air Waybill (e.g., a commercial invoice, a packing slip, a bill of lading, or a corrupted image). FastMCP's `classify_document_pages` tool evaluates each page image and finds fewer than 5 of the 6 layout sections with >= 85% confidence. The system classifies the document as containing no valid AWBs, terminates further processing without attempting false field extraction, and returns a clear, polite explanation to the user in the REPL session.

**Why this priority**: Prevents wasted compute resources, protects system state from garbage data, and delivers immediate actionable feedback when the wrong document type is uploaded.

**Independent Test**: Can be tested by submitting an invoice or blank document. FastMCP detects fewer than 5 sections with >= 85% confidence, halts processing, and notifies the user in the CLI without generating false output records.

**Acceptance Scenarios**:

1. **Given** an uploaded document where every page has fewer than 5 layout sections meeting the 85% confidence threshold, **When** `classify_document_pages` completes, **Then** the system concludes the outcome is "No AWB detected" and informs the user in the REPL without attempting section extraction.
2. **Given** an unreadable or corrupted file, **When** ingested, **Then** the system reports a descriptive error message indicating the file cannot be processed.

---

### Edge Cases

- **Multi-page Collections with Mixed Non-AWB Pages**: A batch PDF where page 1 has 5 sections with >=85% confidence (AWB) and page 2 has only 1 section (invoice). System transcribes page 1 while skipping page 2.
- **Borderline Layout Confidence**: When a page exhibits partial layout detection (e.g., 3 or 4 sections meet the 85% threshold), the system MUST inform the operator in the CLI REPL with the page number and detected section count, rather than failing silently or hallucinating partial records.
- **Skewed or Rotated Documents**: Scanned pages that are tilted, skewed, or rotated. Both the YOLO layout analysis model and the vision LLM handle rotation and skew natively, so no separate pre-rotation or image de-skewing implementation is required.
- **Multiple Agent Addresses**: Issuing agent block containing corporate headquarters alongside local airport branch. System must extract the local issuing agent name and city.
- **Long Shipper/Consignee Descriptions**: Entity names spanning multiple lines with tax IDs and phone numbers. System must preserve complete name and street address.
- **REPL Session Interruptions**: User issuing exit, help, or interrupt signals during processing. System must cleanly terminate in-flight triage/extraction gracefully.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide a continuous conversational CLI REPL that accepts natural language instructions (including file handoffs such as "Transcribe ./path/to/file.pdf", help requests, and exit commands) and maintains session context across requests.
- **FR-002**: System MUST integrate with a standalone FastMCP microservice exposing the `classify_document_pages` tool, which renders PDF pages into images and scans for 6 layout sections:
  1. `info` (Identification and parties)
  2. `issuer` (Carrier issuer details)
  3. `routing` (Airport routing and flight details)
  4. `cargo` (Weight and piece descriptions)
  5. `charge` (Freight and valuation charges)
  6. `signature` (Agent signature and execution)
- **FR-003**: System MUST classify a document page as an Air Waybill (AWB) if and only if at least 5 of the 6 layout sections are detected with a confidence level of at least 85% (`>= 0.85`). Pages failing this threshold MUST be classified as non-AWB pages. If a page exhibits borderline layout confidence (e.g., 3 or 4 sections detected at >= 85%), the system MUST inform the operator in the CLI REPL with the page number and detected section count.
- **FR-004**: For every page classified as an AWB, `classify_document_pages` MUST return the page index and detected section bounding box objects containing `section_name`, normalized coordinates `bbox: [x_min, y_min, x_max, y_max]`, and `confidence`.
- **FR-005**: System MUST execute physical image cropping in-process via a dedicated agent service class (`DocumentCropper`) using Pillow, converting normalized bounding box coordinates into pixel slices and saving local cropped image snippets.
- **FR-006**: In the initial implementation, all detected Air Waybills MUST be treated as Master Air Waybills (MAWB).
- **FR-007**: In the initial implementation, the extraction pipeline MUST focus on the **`info`** section, capturing the following mandatory fields:
  1. AWB Airline Prefix (3 digits)
  2. AWB Number / Serial Number (including check digit)
  3. Shipper Full Name
  4. Shipper Full Address
  5. Consignee Full Name
  6. Consignee Full Address
  7. Issuing Carrier's Agent Name
  8. Issuing Carrier's Agent City
- **FR-008**: System MUST validate extracted `info` fields by calling the FastMCP microservice tool `validate_awb_section` enforcing strict Pydantic schemas and IATA format rules.
- **FR-009**: System MUST execute an automatic LangGraph self-correction loop targeting the cropped `info` snippet when initial extraction violates Pydantic validation rules.
- **FR-010**: System MUST perform final assembly evaluation: if any mandatory `info` field remains missing, unreadable, or invalid after self-correction, the system MUST pause before persistence and present an interactive Human-in-the-Loop prompt in the CLI REPL listing only the missing mandatory fields.
- **FR-011**: System MUST allow the operator to inject, confirm, or edit missing mandatory values directly in the CLI REPL dialogue, validating manual inputs before merging.
- **FR-012**: System MUST assemble validated waybill records for the document and persist everything into a single consolidated JSON file per document named after the input file (e.g., `./output/<document_name>.json`).
- **FR-013**: System MUST maintain architectural extensibility to incorporate subsequent sections (`issuer`, `routing`, `cargo`, `charge`, `signature`) and House AWBs (HAWB) in future milestones without redesigning core orchestration.
- **FR-014**: System MUST isolate external credentials and sensitive tokens, ensuring no API keys or authentication credentials appear in user-facing CLI logs or committed files.

### Key Entities *(include if feature involves data)*

- **Document Shipment Record**: The root persisted entity for `./output/<document_name>.json`. Contains:
  - `document_name`: Base filename of the input document (e.g., `"batch.pdf"`)
  - `total_pages`: Total number of pages inspected
  - `triage_outcome`: Categorization (`no_awb`, `mawb_only`)
  - `processed_at`: ISO 8601 processing timestamp
  - `master_waybills`: Array of transcribed Master Air Waybill (MAWB) records
- **Page Classification Result**: Represents the layout triage output for an individual page.
  - `page_number`: 1-based page index
  - `is_awb`: Boolean flag indicating whether at least 5 of 6 sections were detected with >= 85% confidence
  - `detected_sections_count`: Number of qualifying sections detected
  - `sections`: List of detected `Layout Section Bounding Box` records
- **Layout Section Bounding Box**: Coordinate model representing a detected section. Attributes: `section_name` (`info` | `issuer` | `routing` | `cargo` | `charge` | `signature`), `bbox` (`[x_min, y_min, x_max, y_max]`), `confidence` (float >= 0.85).
- **Air Waybill Record**: The model representing an individual transcribed waybill. Attributes: `waybill_type` (`MAWB`), `source_page_number`, `validation_status`, and `info_section`.
- **Info Section**:
  - `airline_prefix`: 3-digit carrier prefix *(Mandatory)*
  - `awb_number`: AWB serial/number with check digit *(Mandatory)*
  - `shipper_name`: Shipper company/individual name *(Mandatory)*
  - `shipper_address`: Shipper full address *(Mandatory)*
  - `consignee_name`: Consignee company/individual name *(Mandatory)*
  - `consignee_address`: Consignee full address *(Mandatory)*
  - `issuing_agent_name`: Issuing carrier's agent name *(Mandatory)*
  - `issuing_agent_city`: Issuing carrier's agent city *(Mandatory)*
- **Validation Issue**: Represents an automated rule failure or extraction discrepancy. Contains target field name, detected value, violated rule description, timestamp, and resolution status (`auto-corrected`, `user-injected`, or `unresolved`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Transcription of the `info` section from an uploaded document completes from user submission to saved consolidated `<document_name>.json` in under 30 seconds for a standard document.
- **SC-002**: Achieve at least 95% field extraction accuracy across standard, legible AWB `info` sections without requiring manual operator correction.
- **SC-003**: 100% of persisted AWB numbers strictly conform to the 3-digit prefix and waybill number formatting rules.
- **SC-004**: 100% of pages with fewer than 5 detected sections at >= 85% confidence are classified as non-AWB pages, generating zero false extraction records.
- **SC-005**: In Human-in-the-Loop scenarios, an operator can review and resolve flagged mandatory `info` fields within 3 conversational prompts in the CLI REPL.
- **SC-006**: FastMCP tools (`classify_document_pages` and `validate_awb_section`) execute via HTTP MCP protocol with response latencies under 2 seconds per tool call.
- **SC-007**: Zero API credentials or authorization tokens are exposed in terminal transcripts, application logs, or output artifacts.

## Assumptions

- Uploaded document files are collections of pages (PDF or image batches) containing standard Air Waybills in English.
- All AWBs in the initial release are treated as Master Air Waybills (MAWB).
- A page is an AWB if and only if at least 5 of 6 sections are detected with >= 85% confidence.
- Physical cropping is performed in-process by the agent service class `DocumentCropper` using Pillow.
- Extraction in Phase 1 targets the `info` section; future phases will activate `issuer`, `routing`, `cargo`, `charge`, and `signature`.
- Skewed or rotated documents are handled natively by the YOLO model and vision LLM, requiring no pre-rotation or image straightening steps.
- The operator interacting with the CLI REPL possesses basic familiarity with air cargo documents and waybill fields.
- Document storage and processing occur locally on the user's workstation, with external network calls limited to model inference and visual tracing.
