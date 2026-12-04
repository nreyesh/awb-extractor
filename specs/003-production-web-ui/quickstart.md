# Quickstart Validation Guide: Production-Grade Local Web UI

**Feature Branch**: `003-production-web-ui`  
**Purpose**: Runnable validation scenarios proving the local Web UI operates end-to-end in accordance with feature specifications.

---

## 1. Prerequisites & Environment Setup

1. **Verify Python 3.12+ and `uv` Installation**:
   ```bash
   uv --version
   python --version
   ```
2. **Environment Secrets**:
   Ensure `.env` exists in the project root with your Gemini API key:
   ```bash
   GEMINI_API_KEY=your_gemini_api_key_here
   FASTMCP_HOST=127.0.0.1
   FASTMCP_PORT=8001
   FASTMCP_TRANSPORT=streamable_http
   ```
3. **Install Dependencies**:
   ```bash
   uv sync
   ```

---

## 2. Launching the Application

Start the entire local web platform with a single command:
```bash
uv run awb-web
```

### Expected Startup Output
```text
[INFO] Starting Air Waybill Extractor Web Platform...
[INFO] FastMCP microservice check: not running on port 8001.
[INFO] Spawning FastMCP microservice subprocess (PID: 48921)...
[INFO] FastMCP microservice verified healthy at http://127.0.0.1:8001/mcp
[INFO] SQLite database initialized at ./output/jobs.db (WAL mode enabled)
[INFO] Asynchronous job queue worker pool started (concurrency: 2)
[INFO] Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
[INFO] Opening default browser to http://127.0.0.1:8000 ...
```

---

## 3. End-to-End Validation Scenarios

### Scenario 1: Clean Batch Upload & Automated Ingestion
**Goal**: Verify multi-file drag-and-drop ingestion, asynchronous queueing, and automated transcription to JSON.

1. Navigate to `http://127.0.0.1:8000`.
2. Drag and drop sample waybills (e.g. `sample_data/sample.pdf` and `sample_data/sample2.pdf`) into the dropzone.
3. **Verify**:
   * Both files immediately appear in the **Active Jobs** table with `QUEUED` badges.
   * As worker slots open, status transitions to `PROCESSING` with active progress bars.
   * Real-time stage badges update: `Triage` → `Layout Analysis` → `Extraction` → `Validation`.
   * Upon completion, status badge turns green (`COMPLETED`).
   * Clicking `[Download JSON]` downloads `./output/<filename>.json`.
   * Clicking `[Inspect]` displays the extracted party fields and AWB number.

---

### Scenario 2: Human-in-the-Loop (HITL) Review in Side-by-Side Viewer
**Goal**: Verify that waybills with missing mandatory fields or invalid check digits trigger the review interface with real-time field validation.

1. Upload an AWB document with degraded scan quality or an ambiguous check-digit.
2. Observe the document processing through triage and extraction.
3. **Verify**:
   * The job transitions to an amber badge: **`NEEDS REVIEW`**.
   * Other queued jobs continue processing without interruption.
   * Clicking **`[Review & Approve]`** opens the **Side-by-Side Split Viewer**.
   * **Left Panel**: Displays the high-resolution cropped `info` snippet and the full PDF page with working zoom and pan controls.
   * **Right Panel**: Highlights missing fields in red with specific validation explanations (e.g., *"Invalid check digit: expected 5, found 4"*).
4. Edit the flagged field:
   * Enter a valid check digit or street address.
   * Verify that the input box turns green in <300ms via real-time FastMCP validation.
5. Click **`[Approve & Finalize]`**:
   * Verify that the review modal closes, status updates to `COMPLETED`, and the finalized record is persisted to `./output/<doc>.json`.

---

### Scenario 3: Non-AWB Document Rejection
**Goal**: Verify that non-freight documents are rejected gracefully without crashes.

1. Upload an invalid document (e.g., an invoice, plain text document, or photo without waybill layout).
2. **Verify**:
   * FastMCP layout classification completes.
   * The job transitions to a red badge: **`REJECTED`**.
   * The explanation displays: *"Non-AWB document: 1 of 6 required sections detected (minimum 5 required at >=85% confidence)."*
   * No invalid JSON is persisted to `./output/`.

---

### Scenario 4: FastMCP Process Supervision & Clean Teardown
**Goal**: Verify that the application supervisor manages background microservice lifecycles cleanly without zombie processes.

1. In the terminal where `uv run awb-web` is running, press `Ctrl+C`.
2. **Verify Terminal Output**:
   ```text
   [INFO] Received shutdown signal. Terminating services...
   [INFO] Stopping job queue workers...
   [INFO] Terminating FastMCP microservice (PID: 48921)...
   [INFO] FastMCP microservice terminated cleanly.
   [INFO] SQLite database connections closed.
   [INFO] Shutdown complete.
   ```
3. Run `lsof -i :8001` or `curl http://127.0.0.1:8001/mcp`:
   * Confirm that port 8001 is freed and no orphan processes remain.
