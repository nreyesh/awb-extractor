# Quickstart & Validation Guide: AWB Transcription Agentic Workflow

**Feature**: `001-awb-transcription-workflow`
**Date**: 2026-09-23

## Prerequisites

1. **Python 3.12+** with `uv` installed:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
2. **Environment Variables**:
   Create a `.env` file in the repository root (do **not** commit this file):
   ```bash
   GEMINI_API_KEY="your-gemini-api-key"
   LANGSMITH_API_KEY="your-langsmith-api-key"        # Optional, for tracing
   LANGSMITH_TRACING="true"                          # Optional
   FASTMCP_PORT="8000"
   FASTMCP_HOST="127.0.0.1"
   ```

---

## 1. Environment Setup

Install all project dependencies into the managed `uv` virtual environment:

```bash
uv sync
```

Dependencies include: `langgraph`, `fastmcp`, `langchain-mcp-adapters`, `langchain-google-genai`, `pillow`, `pydantic`, `pypdf`, `pdf2image`, `python-dotenv`, `pytest`, `pytest-asyncio`.

---

## 2. Launching the Dual-Process System

### Process 1: Start the FastMCP Microservice
In terminal 1:
```bash
uv run python -m src.server.mcp_server
```
*Expected Output:*
```text
FastMCP server listening on http://127.0.0.1:8000/mcp (transport: streamable-http)
Registered tools:
 - classify_document_pages
 - validate_awb_section
```

### Process 2: Start the Interactive CLI REPL
In terminal 2:
```bash
uv run python chat.py
```
*Expected Output:*
```text
============================================================
Air Waybill (AWB) Transcription Assistant
Connected to FastMCP tools engine at http://127.0.0.1:8000/mcp
Type 'help' for instructions or 'exit' to quit.
============================================================
awb-agent> 
```

---

## 3. End-to-End Verification Scenarios

### Scenario A: Clean AWB Transcription
1. Provide a standard sample AWB:
   ```text
   awb-agent> Transcribe ./sample_data/clean_mawb.pdf
   ```
2. *Expected Result*:
   - Triage confirms >=5 sections detected at >=85% confidence.
   - In-process `DocumentCropper` crops the `info` section.
   - Gemini extracts AWB Prefix, Number, Shipper, Consignee, and Agent.
   - FastMCP validates the check digit and fields.
   - Result is saved to `./output/clean_mawb.json`.

### Scenario B: Self-Correction Loop Trigger
1. Provide an AWB with a noisy/degraded check digit:
   ```text
   awb-agent> Transcribe ./sample_data/noisy_checkdigit.pdf
   ```
2. *Expected Result*:
   - Initial validation flags check-digit discrepancy.
   - LangGraph triggers self-correction loop targeting the `info` crop.
   - Error context informs LLM re-reading; corrected value passes validation.
   - Record successfully persisted.

### Scenario C: Non-AWB Document Rejection
1. Submit an invoice or commercial receipt:
   ```text
   awb-agent> Transcribe ./sample_data/commercial_invoice.pdf
   ```
2. *Expected Result*:
   - `classify_document_pages` detects fewer than 5 sections with >= 85% confidence.
   - System outputs: `[INFO] No AWB layout detected. Processing rejected.`
   - No JSON output created under `./output/`.

---

## 4. Automated Testing Suite

Run the complete test suite including contract, unit, and mock integration tests:

```bash
# Run unit tests (models, IATA check digit, DocumentCropper)
uv run pytest tests/unit/ -v

# Run MCP server contract tests
uv run pytest tests/contract/ -v

# Run end-to-end graph state transitions with mocked LLM/FastMCP
uv run pytest tests/integration/ -v
```
