# CLI REPL Contract & Protocol (`chat.py`)

**Feature**: `001-awb-transcription-workflow`
**Date**: 2026-09-23

## Overview

The interactive command-line interface is launched via `python chat.py`. It runs an ongoing conversational session (Read-Eval-Print Loop) that handles user instructions, provides live progress updates, prompts for Human-in-the-Loop review when required, and retains session context across commands.

---

## 1. Supported User Commands & Intents

| Command / Intent Example | Description | Expected Behavior |
|--------------------------|-------------|-------------------|
| `Transcribe ./path/to/doc.pdf` | Primary file handoff | Initiates document triage, page classification, cropping, extraction, validation, and JSON generation. |
| `Process ./sample.png` | Image file handoff | Accepts raster images directly for single-page waybill transcription. |
| `Status` | Inspection | Reports currently loaded document, active MCP microservice connection status, and last processed file. |
| `Help` | Operational guidance | Displays list of supported commands and expected file formats. |
| `Exit` / `Quit` | Clean termination | Shuts down active graph state and exits the REPL cleanly. |

---

## 2. Terminal Output Formatting & Protocol

### A. Document Triage Progress
```text
awb-agent> Transcribe ./batch.pdf
[INFO] Loading document: ./batch.pdf (3 pages detected)
[INFO] Calling FastMCP tool: classify_document_pages...
[INFO] Page 1: Confirmed AWB (6/6 sections detected, conf: 0.96)
[WARN] Page 2: Borderline layout confidence (3/6 sections detected). Skipped.
[INFO] Page 3: Confirmed AWB (5/6 sections detected, conf: 0.89)
```

### B. Extraction & Self-Correction Progress
```text
[INFO] Processing Page 1: Cropping 'info' section locally via DocumentCropper...
[INFO] Submitting 'info' crop to Gemini Flash-Lite...
[INFO] Validating Page 1 'info' data via FastMCP validate_awb_section...
[WARN] Validation failure on Page 1: Check digit mismatch for AWB '001-12345674' (expected 5).
[INFO] Triggering self-correction loop (attempt 1/2)...
[INFO] Re-reading snippet with correction prompt...
[INFO] FastMCP validation passed: AWB 001-12345675 verified!
```

### C. Human-in-the-Loop Dialogue (When Self-Correction Exceeds Limits)
```text
======================================================================
[HUMAN-IN-THE-LOOP REQUIRED] Page 3
Automated extraction completed, but 1 mandatory field is missing:
----------------------------------------------------------------------
Missing Field: Consignee Name (consignee_name)
Reason: Text in consignee block obscured or low resolution.
----------------------------------------------------------------------
Please enter the Consignee Name (or type 'skip' to abort):
> Acme Logistics Global Ltd.
[INFO] Value accepted and validated. Merging into Page 3 record.
======================================================================
```

### D. Completion Summary
```text
[SUCCESS] Document processing complete!
Output file: ./output/batch.json
Waybills transcribed: 2 Master AWBs (Page 1, Page 3)
Elapsed time: 14.2s
awb-agent> 
```
