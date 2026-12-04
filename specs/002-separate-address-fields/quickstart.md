# Quickstart & Validation Guide: Separate Address Fields for Shipper and Consignee

**Feature**: `002-separate-address-fields`
**Date**: 2026-09-28

## Prerequisites

1. **Python 3.12+** with `uv` package manager installed.
2. **Environment Variables**:
   A `.env` file in the workspace root configuring:
   ```bash
   GEMINI_API_KEY="your-gemini-api-key"
   FASTMCP_PORT="8000"
   FASTMCP_HOST="127.0.0.1"
   ```

---

## 1. Environment & Server Setup

Ensure dependencies are installed and synchronized:

```bash
uv sync
```

### Start the FastMCP Microservice
In a separate terminal or background session:
```bash
uv run python -m src.server.mcp_server
```

---

## 2. End-to-End Verification Scenarios

### Scenario A: Clean Decomposition of Multi-Line Addresses
1. Submit an Air Waybill PDF with complete addresses:
   ```bash
   uv run python chat.py
   awb-agent> Transcribe ./sample_data/sample_awb_001-12345675.pdf
   ```
2. **Validation Check**:
   Inspect `./output/sample_awb_001-12345675.json`:
   - `info_section` contains discrete fields:
     - `shipper_address`: Contains street line only (e.g., `"742 EXAMPLE CARGO PLAZA"`), excluding city, state, postal code, country, phone (`TE +...`), and tax IDs (`EIN ...`).
     - `shipper_city`: `"SPRINGFIELD"`
     - `shipper_state_province`: `"TX"`
     - `shipper_postal_code`: `"77001"`
     - `shipper_country`: `"US"`
     - `consignee_address`: `"Av. Exemplo 500, Bloco B, 3 Andar, Sala 301"`
     - `consignee_city`: `"Sampleville"`
     - `consignee_state_province`: `"SP"`
     - `consignee_postal_code`: `"01000-000"`
     - `consignee_country`: `"BR"`
   - Reference contract: [`output-schema.json`](./contracts/output-schema.json).

### Scenario B: International Address with Omitted Postal or State
1. Submit a document with an international address lacking state or postal code.
2. **Validation Check**:
   - Extraction succeeds without validation errors.
   - `state_province` and `postal_code` are set to `null` in `info_section`.
   - Record passes validation and is saved to `./output/`.

### Scenario C: Human-in-the-Loop on Obscured Mandatory Address Component
1. Test with an AWB where `shipper_country` is unreadable or obscured:
2. **Validation Check**:
   - The CLI REPL displays:
     ```text
     [HUMAN-IN-THE-LOOP REQUIRED] Page 1
     Missing Field: Shipper Country (shipper_country)
     Reason: Text in 'shipper_country' block was obscured, unreadable, or missing.
     Please enter the Shipper Country (or type 'skip' to abort):
     > US
     ```
   - Operator injects `"US"`; validation passes and record is persisted.
   - Missing optional fields (`city`, `state_province`, `postal_code`) do **not** trigger HITL prompts.
   - Reference protocol: [`cli-interface.md`](./contracts/cli-interface.md).

---

## 3. Automated Test Execution

Run unit, contract, and integration tests to verify schema integrity:

```bash
# Verify Pydantic model validation and discrete address fields
uv run pytest tests/unit/test_models.py -v

# Verify FastMCP validate_awb_section tool contract with discrete address schema
uv run pytest tests/contract/test_mcp_validator.py -v

# Verify full agent graph flow and HITL transitions
uv run pytest tests/integration/test_graph_flow.py tests/integration/test_hitl.py -v
```
