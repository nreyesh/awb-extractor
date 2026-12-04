# CLI REPL Contract & Protocol (`chat.py`)

**Feature**: `002-separate-address-fields`
**Date**: 2026-09-28

## Overview

The interactive command-line interface is launched via `python chat.py`. It manages the document transcription workflow, providing real-time feedback, schema self-correction tracing, and interactive Human-in-the-Loop (HITL) prompting strictly for missing mandatory fields.

---

## 1. Updated Mandatory vs Optional Field Handling

When evaluating extracted waybill records during the assembly phase:

### Mandatory Fields (Trigger HITL if missing or unreadable)
- `airline_prefix`: 3-digit IATA airline prefix.
- `awb_number`: 8-digit Modulo-7 serial number.
- `shipper_name`: Shipper company or individual name.
- `shipper_address`: Street-level physical address (free of city, state, postal code, and country).
- `shipper_country`: Country name or 2-letter ISO code.
- `consignee_name`: Consignee company or individual name.
- `consignee_address`: Street-level physical address (free of city, state, postal code, and country).
- `consignee_country`: Country name or 2-letter ISO code.
- `issuing_agent_name`: Issuing carrier cargo agent name.
- `issuing_agent_city`: Issuing cargo agent city.

### Optional Fields (Never trigger HITL; allow empty / null)
- `shipper_city`, `shipper_state_province`, `shipper_postal_code`
- `consignee_city`, `consignee_state_province`, `consignee_postal_code`

---

## 2. Interactive HITL Prompt Dialogue Example

When mandatory fields fail extraction (for example, shipper country is smudged):

```text
======================================================================
[HUMAN-IN-THE-LOOP REQUIRED] Page 1
Automated extraction completed, but 1 mandatory field is missing:
----------------------------------------------------------------------
Missing Field: Shipper Country (shipper_country)
Reason: Text in 'shipper_country' block was obscured, unreadable, or missing.
----------------------------------------------------------------------
Please enter the Shipper Country (or type 'skip' to abort):
> US
[INFO] Value accepted and validated. Merging into Page 1 record.
======================================================================
```

Note: Missing optional fields (e.g. `shipper_postal_code` or `consignee_state_province`) will **not** trigger an operator prompt; the system cleanly populates `null` and completes processing.
