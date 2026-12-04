# HTTP API & Event Streaming Contract

**Feature Branch**: `003-production-web-ui`  
**Base URL**: `http://127.0.0.1:8000/api`  
**Transport**: HTTP/1.1 (JSON) + Server-Sent Events (SSE)  

---

## 1. Document Ingestion & Queue Endpoints

### 1.1 `POST /api/documents/upload`
Uploads one or more PDF or image files to initiate transcription.

* **Request**: `multipart/form-data`
  * `files`: Array of Binary file payloads (supported: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.tiff`)
* **Response Status**: `202 Accepted`
* **Response Body**:
```json
[
  {
    "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
    "filename": "awb_frankfurt.pdf",
    "file_size": 245100,
    "status": "queued",
    "current_stage": "upload",
    "progress_percentage": 0,
    "created_at": "2026-09-29T18:00:00Z"
  }
]
```
* **Errors**:
  * `400 Bad Request`: Unsupported file type or empty file.
  * `413 Payload Too Large`: Single file exceeds 50MB.

---

### 1.2 `GET /api/jobs`
Retrieves a paginated list of all current and historical document jobs.

* **Query Parameters**:
  * `status`: Optional filter (`queued`, `processing`, `needs_review`, `completed`, `rejected`, `failed`)
  * `limit`: Integer (default: 50, max: 200)
  * `offset`: Integer (default: 0)
* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "total": 1,
  "limit": 50,
  "offset": 0,
  "jobs": [
    {
      "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
      "filename": "awb_frankfurt.pdf",
      "file_size": 245100,
      "status": "completed",
      "current_stage": "completed",
      "progress_percentage": 100,
      "total_pages": 2,
      "awb_pages_count": 1,
      "waybill_count": 1,
      "output_file_path": "./output/awb_frankfurt.json",
      "error_message": null,
      "created_at": "2026-09-29T18:00:00Z",
      "updated_at": "2026-09-29T18:00:25Z"
    }
  ]
}
```

---

### 1.3 `GET /api/jobs/{job_id}`
Retrieves detailed status and metadata for a specific job, including page classification outcomes.

* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
  "filename": "awb_frankfurt.pdf",
  "status": "needs_review",
  "current_stage": "review",
  "progress_percentage": 100,
  "total_pages": 2,
  "pages": [
    {
      "page_number": 1,
      "is_awb": true,
      "detected_sections_count": 5,
      "borderline_notice": null,
      "page_image_url": "/artifacts/awb_frankfurt/page_1.png"
    },
    {
      "page_number": 2,
      "is_awb": false,
      "detected_sections_count": 1,
      "borderline_notice": "Insufficient waybill sections detected (1/6). Skipped.",
      "page_image_url": "/artifacts/awb_frankfurt/page_2.png"
    }
  ]
}
```

---

### 1.4 `POST /api/jobs/{job_id}/retry`
Resumes an interrupted or failed document job directly from its last saved LangGraph checkpoint without re-running completed triage or cropping operations.

* **Request**: Empty body (or optional `{"force_full_restart": false}`)
* **Response Status**: `202 Accepted`
* **Response Body**:
```json
{
  "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
  "status": "processing",
  "current_stage": "extraction",
  "message": "Resumed from checkpoint: extract_info_node",
  "resumed_from_checkpoint": true
}
```
* **Errors**:
  * `404 Not Found`: Job ID does not exist.
  * `409 Conflict`: Job is already actively processing.

---

## 2. Real-Time Event Stream (SSE)

### 2.1 `GET /api/jobs/stream`
Server-Sent Events endpoint pushing real-time progress and status transitions to all connected browser clients.

* **Headers**: `Accept: text/event-stream`
* **Response Content-Type**: `text/event-stream`
* **Event Structure**:
```text
event: job_progress
data: {
  "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
  "filename": "awb_frankfurt.pdf",
  "status": "processing",
  "stage": "layout_triage",
  "progress_percentage": 30,
  "message": "Classifying 2 pages with FastMCP YOLO model",
  "timestamp": "2026-09-29T18:00:10Z"
}

event: job_status_change
data: {
  "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
  "filename": "awb_frankfurt.pdf",
  "status": "needs_review",
  "stage": "review",
  "progress_percentage": 100,
  "message": "Mandatory field missing: Shipper Street Address",
  "timestamp": "2026-09-29T18:00:20Z"
}
```

---

## 3. Human-in-the-Loop Review Endpoints

### 3.1 `GET /api/jobs/{job_id}/review`
Returns all data required to render the Side-by-Side Review Viewer: document page image URLs, cropped snippet image URLs, current extracted values, and validation errors.

* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "job_id": "c7a8b840-7e44-4b55-a50d-cf0bf3ef7091",
  "waybill_id": "AWB-001-12345674",
  "page_number": 1,
  "crop_image_url": "/artifacts/awb_frankfurt/page_1_info_crop.png",
  "page_image_url": "/artifacts/awb_frankfurt/page_1.png",
  "fields": {
    "airline_prefix": "001",
    "awb_number": "12345674",
    "shipper_name": "ACME LOGISTICS INC",
    "shipper_address": "",
    "shipper_city": "MIAMI",
    "shipper_state_province": "FL",
    "shipper_postal_code": "33142",
    "shipper_country": "US",
    "consignee_name": "GLOBAL CARGO GMBH",
    "consignee_address": "100 EXAMPLE CARGO WAY",
    "consignee_city": "EXAMPLEBERG",
    "consignee_state_province": "EX",
    "consignee_postal_code": "10001",
    "consignee_country": "DE",
    "issuing_agent_name": "EXAMPLE AIR CARGO AGENT",
    "issuing_agent_city": "EXAMPLEBERG"
  },
  "missing_fields": [
    {
      "field_name": "shipper_address",
      "field_label": "Shipper Street Address",
      "reason": "Text obscured or unreadable on document crop snippet."
    }
  ],
  "validation_issues": [
    {
      "field": "awb_number",
      "message": "Invalid check digit: expected 5, found 4 for number 12345674"
    }
  ]
}
```

---

### 3.2 `POST /api/jobs/{job_id}/validate-field`
Performs instantaneous validation of a single field value against FastMCP IATA rules (called on debounced user typing in the review form).

* **Request Body**:
```json
{
  "field_name": "awb_number",
  "field_value": "12345675"
}
```
* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "is_valid": true,
  "error_message": null
}
```
*(Or if invalid)*:
```json
{
  "is_valid": false,
  "error_message": "Invalid check digit: remainder modulo 7 must match last digit."
}
```

---

### 3.3 `POST /api/jobs/{job_id}/review`
Submits the operator's corrected and approved values for a waybill, triggering finalization.

* **Request Body**:
```json
{
  "decision": "approved",
  "injected_fields": {
    "awb_number": "12345675",
    "shipper_address": "1200 AIRPORT BLVD, SUITE 400"
  }
}
```
* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "success": true,
  "status": "completed",
  "output_file_path": "./output/awb_frankfurt.json"
}
```

---

## 4. Export & Diagnostics Endpoints

### 4.1 `GET /api/jobs/{job_id}/download`
Downloads the consolidated final JSON transcription file.

* **Headers**: `Content-Disposition: attachment; filename="awb_frankfurt.json"`
* **Response Status**: `200 OK`
* **Response Body**: Raw JSON output payload.

---

### 4.2 `GET /api/health`
Returns the operational health and readiness of all local components.

* **Response Status**: `200 OK`
* **Response Body**:
```json
{
  "web_server_status": "healthy",
  "fastmcp_status": "connected",
  "fastmcp_url": "http://127.0.0.1:8001/mcp",
  "fastmcp_pid": 48211,
  "gemini_api_configured": true,
  "output_dir_writable": true,
  "active_workers": 1,
  "queued_jobs_count": 0
}
```
