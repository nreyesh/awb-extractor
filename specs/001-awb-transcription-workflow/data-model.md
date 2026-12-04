# Data Model: Air Waybill (AWB) Transcription Workflow

**Feature**: `001-awb-transcription-workflow`
**Date**: 2026-09-23

## Domain Models & Schemas

### 1. Root Persisted Schema: `DocumentShipmentRecord`
Saved to `./output/<document_name>.json`.

| Field | Type | Description |
|-------|------|-------------|
| `document_name` | `str` | Base filename of input document (e.g. `"batch.pdf"`) |
| `total_pages` | `int` | Total number of pages processed |
| `triage_outcome` | `TriageOutcome` | Categorization: `"no_awb"` or `"mawb_only"` |
| `processed_at` | `datetime` (ISO 8601) | Timestamp of transcription completion |
| `master_waybills` | `List[AirWaybillRecord]` | Transcribed Master Air Waybills |
| `metadata` | `Dict[str, Any]` | Runtime metadata (timings, model name, version) |

---

### 2. Page Layout Classification: `PageClassificationResult`
Returned by FastMCP tool `classify_document_pages`.

| Field | Type | Description |
|-------|------|-------------|
| `page_number` | `int` | 1-based page index in document |
| `is_awb` | `bool` | True if >= 5 of 6 sections detected with confidence >= 0.85 |
| `detected_sections_count` | `int` | Count of qualifying sections |
| `sections` | `List[LayoutSectionBoundingBox]` | Detected section regions |
| `borderline_notice` | `Optional[str]` | Operator notification if 3-4 sections detected |

---

### 3. Spatial Bounding Box: `LayoutSectionBoundingBox`

| Field | Type | Description |
|-------|------|-------------|
| `section_name` | `SectionName` | Enum: `"info"`, `"issuer"`, `"routing"`, `"cargo"`, `"charge"`, `"signature"` |
| `bbox` | `List[float]` | Normalized coordinates `[x_min, y_min, x_max, y_max]` in range `[0.0, 1.0]` |
| `confidence` | `float` | Model confidence score `[0.0, 1.0]` |

---

### 4. Waybill Record: `AirWaybillRecord`

| Field | Type | Description |
|-------|------|-------------|
| `waybill_id` | `str` | Unique identifier (e.g., `"AWB-001-12345675"`) |
| `waybill_type` | `WaybillType` | Enum: `"MAWB"` (extensible to `"HAWB"`) |
| `source_page_number` | `int` | Source document page number |
| `validation_status` | `ValidationStatus` | Enum: `"valid"`, `"auto_corrected"`, `"user_injected"`, `"incomplete"` |
| `info_section` | `InfoSection` | Transcribed core identification and party details |
| `validation_issues` | `List[ValidationIssue]` | History of validation discrepancies and resolutions |

---

### 5. Info Section (Phase 1 Target): `InfoSection`

| Field | Type | Constraint / Validation Rule |
|-------|------|------------------------------|
| `airline_prefix` | `str` | **Mandatory**. Exactly 3 numeric digits (`^\d{3}$`). |
| `awb_number` | `str` | **Mandatory**. 8-digit serial number satisfying Modulo-7 check digit: `int(serial[:7]) % 7 == int(serial[7])`. |
| `shipper_name` | `str` | **Mandatory**. Non-empty string. |
| `shipper_address` | `str` | **Mandatory**. Non-empty string containing street/city. |
| `consignee_name` | `str` | **Mandatory**. Non-empty string. |
| `consignee_address` | `str` | **Mandatory**. Non-empty string containing street/city. |
| `issuing_agent_name` | `str` | **Mandatory**. Non-empty string. |
| `issuing_agent_city` | `str` | **Mandatory**. Non-empty string. |

---

### 6. Validation Issue: `ValidationIssue`

| Field | Type | Description |
|-------|------|-------------|
| `field_name` | `str` | Name of the failing attribute (e.g., `"awb_number"`) |
| `attempted_value` | `Optional[str]` | The value that triggered the validation error |
| `error_message` | `str` | Descriptive rule violation (e.g., `"Check digit 4 does not match expected 5 for serial 1234567"`) |
| `resolution` | `str` | Resolution method: `"auto_corrected"`, `"user_injected"`, `"unresolved"` |

---

### 7. LangGraph Orchestration State: `GraphState`

```python
class GraphState(TypedDict):
    document_path: str
    document_name: str
    total_pages: int
    page_images: List[str]                  # Local file paths of rendered pages
    page_classifications: List[PageClassificationResult]
    active_awb_pages: List[int]             # Page indices identified as AWBs
    current_page_index: int
    cropped_snippets: Dict[str, str]        # Key: "p{page}_info", Value: crop file path
    raw_extractions: Dict[int, Dict[str, Any]]
    validated_waybills: List[AirWaybillRecord]
    missing_mandatory_fields: List[Dict[str, Any]]
    correction_attempts: int                # Capped at 2
    status: str                             # "triage", "extracting", "hitl", "completed", "rejected"
    output_file_path: Optional[str]
```

---

## State Transitions & Workflow Lifecycle

```mermaid
stateDiagram-v2
    [*] --> IngestDocument: User submits file in REPL
    IngestDocument --> RenderPages: Convert PDF pages to local images
    RenderPages --> ClassifyPages: Call FastMCP classify_document_pages
    
    ClassifyPages --> RejectDocument: No page has >= 5 sections with >= 0.85 conf
    RejectDocument --> [*]: CLI REPL informs user
    
    ClassifyPages --> CropSections: At least one AWB page detected
    CropSections --> ExtractInfo: In-process DocumentCropper (Pillow)
    ExtractInfo --> ValidateInfo: Send cropped snippet to Gemini Flash-Lite
    
    ValidateInfo --> FastMCPValidation: Call FastMCP validate_awb_section
    FastMCPValidation --> SelfCorrection: Invalid & correction_attempts < 2
    SelfCorrection --> ExtractInfo: Re-read snippet with error context
    
    FastMCPValidation --> AssembleRecord: Valid schema
    FastMCPValidation --> CheckHITL: Invalid & correction_attempts >= 2
    
    CheckHITL --> AssembleRecord: All mandatory fields present
    CheckHITL --> OperatorPrompt: Mandatory field missing
    OperatorPrompt --> AssembleRecord: Operator enters value in REPL
    
    AssembleRecord --> PersistOutput: Write ./output/<document_name>.json
    PersistOutput --> [*]: REPL displays completion summary
```
