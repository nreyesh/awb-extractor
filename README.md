# Air Waybill (AWB) Extractor

Local-first, production-grade agentic transcription platform for logistics Air Waybills (AWBs).

Built with **Python**, **FastAPI**, **React 18 / Tailwind CSS**, **FastMCP**, and **LangGraph**, the system implements a modern dual-process architecture designed for high-accuracy document extraction, mathematical domain validation, automated self-correction, visual Human-in-the-Loop review, and persistent local job management.

---

## Architecture Overview

```text
┌─────────────────────────────────────────────────────────────┐
│       React 18 / TypeScript SPA Dashboard (Port 8000)        │
│  - Drag & Drop Ingestion   - Live SSE Stage Stream (<500ms) │
│  - Split Review Modal      - Persistent Archive & Search    │
└─────────────────────────────┬───────────────────────────────┘
                              │ HTTP REST & SSE
┌─────────────────────────────▼───────────────────────────────┐
│              FastAPI Application Server (Port 8000)          │
│  - Document Ingestion API  - EventBroadcaster SSE Stream    │
│  - Review & Injections API - MCPProcessSupervisor Lifecycle  │
│  - SQLite Job Queue & WAL  - LangGraph SqliteSaver Checkpoint│
└─────────────────────────────┬───────────────────────────────┘
                              │
                    LangGraph Orchestrator
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
 ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
 │ Triage Node  │      │  Crop Node   │      │ Extract Node │
 │  (FastMCP)   │      │   (Pillow)   │      │(Gemini Flash)│
 └──────────────┘      └──────────────┘      └──────────────┘
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              ▼
                       ┌──────────────┐
                       │Validate Node │◄─── Self-Correction Loop
                       │  (FastMCP)   │     (Capped at 2 retries)
                       └──────┬───────┘
                              ▼
                       ┌──────────────┐
                       │Assemble Node │◄─── Human-in-the-Loop Review
                       │ (Completeness│     (Side-by-Side Visual Split)
                       └──────┬───────┘
                              ▼
                       ┌──────────────┐
                       │ Persist Node │ ───► ./output/<doc_name>.json
                       └──────────────┘
```

1. **Unified Web Platform**: A pre-bundled React 18 single-page application served directly by FastAPI at `http://127.0.0.1:8000` (zero Node.js runtime required for operators).
2. **Supervised FastMCP Microservice**: Standalone HTTP server on port 8001 hosting layout triage (`classify_document_pages` enforcing >=5 sections at >=85% confidence) and schema validation (`validate_awb_section` enforcing IATA Modulo-7 check digits and discrete address fields). Supervised automatically as a managed child subprocess.
3. **LangGraph Agent Orchestrator**: Ingests multi-page PDFs and images, executes physical cropping via Pillow (`DocumentCropper`) to minimize network payloads and token hallucinations, coordinates Gemini Flash multimodal extraction, manages self-correction loops, and pauses for operator visual review if mandatory fields are missing.
4. **Persistent Local Archive**: All extraction jobs, page triage classifications, and review sessions are stored locally in SQLite with WAL mode (`./output/jobs.db`), backed by LangGraph checkpointing (`./output/checkpoints.db`) for failure recovery.

---

## Prerequisites

- **Python 3.11+** or **3.12+**
- **uv** package manager:
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- **Poppler** (required by `pdf2image` for rendering PDF pages):
  - **Ubuntu / Debian**:
    ```bash
    sudo apt-get update && sudo apt-get install -y poppler-utils
    ```
  - **macOS**:
    ```bash
    brew install poppler
    ```
- **Google Gemini API Key**: [Google AI Studio](https://aistudio.google.com/)

---

## Installation & Setup

1. **Clone and navigate to the project directory**:
   ```bash
   cd awb-extractor
   ```

2. **Install dependencies**:
   ```bash
   uv sync --extra dev
   ```

3. **Configure Environment Variables**:
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set your credentials:
   ```env
   # Gemini API Key (Required for transcription)
   GEMINI_API_KEY="your-gemini-api-key"
   GEMINI_MODEL="gemini-2.5-flash"

   # FastMCP Microservice Settings
   FASTMCP_HOST="127.0.0.1"
   FASTMCP_PORT=8001
   FASTMCP_TRANSPORT="streamable-http"

   # LangSmith Observability (Optional)
   LANGSMITH_TRACING=false
   LANGSMITH_API_KEY=""
   LANGSMITH_PROJECT="awb-extractor"
   ```

---

## Launching the Web Platform

Start the entire local web platform with a single command:

```bash
uv run awb-web
```

The launcher automatically:
1. Performs pre-flight availability checks on ports 8000 and 8001.
2. Supervises the FastMCP microservice on `http://127.0.0.1:8001/mcp` as a managed child subprocess.
3. Initializes the SQLite job database (`./output/jobs.db`) and checkpointer (`./output/checkpoints.db`) in WAL mode.
4. Starts the background job queue worker pool with controlled local concurrency.
5. Serves the pre-bundled React 18 / Tailwind CSS dashboard at **`http://127.0.0.1:8000`**.
6. Handles graceful SIGTERM teardown on `Ctrl+C` without orphan processes.

---

## Platform Features

### 1. Batch Document Ingestion
- Drag-and-drop multi-file ingestion supporting PDF, PNG, JPEG, and TIFF documents up to 50MB per file.
- Automatic document staging in `./output/uploads/<job_id>/`.

### 2. Real-Time Stage Streaming
- Server-Sent Events (SSE) stream live stage transitions (`Triage` → `Cropping` → `Extraction` → `Validation` → `Persistence`) with animated progress bars (<500ms latency).

### 3. Visual Human-in-the-Loop (HITL) Split Review
- Flags waybills with missing mandatory fields or invalid check digits into `needs_review`.
- **Side-by-Side Modal**:
  - **Left Pane (Document Viewport)**: High-resolution Pillow crop snippet and full page viewer with mouse wheel zoom (50%–350%) and drag-to-pan canvas.
  - **Right Pane (Verification Form)**: Editable form with debounced (<200ms) live FastMCP validation feedback and approve/reject actions.

### 4. Persistent Archive & Inspection
- SQLite job archive persisting across browser refreshes and server reboots.
- Status filter tabs: `All Documents`, `In Progress`, `Needs Review`, `Completed`, `Rejected`, `Failed`.
- Full-text search by document name or AWB number.
- Waybill inspection modal displaying extracted party components, discrete address fields, and page triage breakdown.
- Direct JSON export download.

### 5. Checkpoint Resumption
- Interrupted or failed jobs can be resumed directly from saved LangGraph checkpoints via the "Retry from Checkpoint" action, skipping redundant triage and cropping stages.

---

## Output Schema

Persisted JSON artifacts in `./output/<document_name>.json` conform to the following schema:

```json
{
  "document_name": "clean_mawb.pdf",
  "total_pages": 1,
  "awb_pages_count": 1,
  "waybills": [
    {
      "waybill_id": "AWB-001-12345675",
      "waybill_type": "MAWB",
      "source_page_number": 1,
      "validation_status": "valid",
      "info_section": {
        "airline_prefix": "001",
        "awb_number": "12345675",
        "shipper_name": "ACME LOGISTICS CORP",
        "shipper_address": "123 AIRPORT BLVD",
        "shipper_city": "MIAMI",
        "shipper_state_province": "FL",
        "shipper_postal_code": "33101",
        "shipper_country": "US",
        "consignee_name": "GLOBAL FREIGHT SERVICES",
        "consignee_address": "456 IMPORT ROAD",
        "consignee_city": "LONDON",
        "consignee_state_province": null,
        "consignee_postal_code": "EC1A 1BB",
        "consignee_country": "GB",
        "issuing_agent_name": "SPEEDY AIR CARGO AGENT",
        "issuing_agent_city": "MIAMI"
      },
      "validation_issues": []
    }
  ]
}
```

---

## Running the Automated Test Suite

Run the full automated test suite (84 tests across unit, contract, and integration):

```bash
# Run complete test suite
uv run pytest -v

# Run unit tests only
uv run pytest tests/unit/ -v

# Run FastMCP & HTTP contract tests only
uv run pytest tests/contract/ -v

# Run integration tests (web flow, queue, graph, HITL, self-correction)
uv run pytest tests/integration/ -v
```

### Static Analysis & Quality Checks

```bash
# Linting checks
uv run ruff check src tests

# Formatting check
uv run ruff format --check src tests

# Static type checking
uv run mypy src
```

---

## Frontend Development (Optional)

The web dashboard is already pre-compiled into `src/web/dist/` and served directly by FastAPI. If you modify files in `frontend/src/`, re-build the distribution bundle using:

```bash
npm --prefix frontend run build
```
