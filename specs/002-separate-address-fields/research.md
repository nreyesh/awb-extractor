# Research & Architectural Decisions: Separate Address Fields for Shipper and Consignee

**Feature**: `002-separate-address-fields`
**Date**: 2026-09-28

## Technical Decisions & Research Consolidation

### 1. Data Model & Schema Representation for Decomposed Addresses

- **Decision**: Decompose the address fields in `InfoSection` using flat attribute keys:
  - `shipper_name: str` *(Mandatory)*
  - `shipper_address: str` *(Mandatory: physical street-level lines only; free of city, state, postal code, country, phone, and tax IDs)*
  - `shipper_city: str | None = None` *(Optional)*
  - `shipper_state_province: str | None = None` *(Optional)*
  - `shipper_postal_code: str | None = None` *(Optional)*
  - `shipper_country: str` *(Mandatory)*
  - `consignee_name: str` *(Mandatory)*
  - `consignee_address: str` *(Mandatory: physical street-level lines only; free of city, state, postal code, country, phone, and tax IDs)*
  - `consignee_city: str | None = None` *(Optional)*
  - `consignee_state_province: str | None = None` *(Optional)*
  - `consignee_postal_code: str | None = None` *(Optional)*
  - `consignee_country: str` *(Mandatory)*
  - `issuing_agent_name: str` *(Mandatory)*
  - `issuing_agent_city: str` *(Mandatory)*

- **Rationale**:
  - Direct alignment with user specification: separates city, state, country, and postal code into distinct fields while ensuring `shipper_address` and `consignee_address` are cleaned of this information.
  - Maintains flat serialization in `info_section` within `output/<doc>.json` and FastMCP payload parameters, preserving compatibility with existing pipeline consumers.
  - Enforces the user's explicit rule: mandatory fields are strictly AWB prefix, AWB number, shipper name, shipper street address, shipper country, consignee name, consignee street address, and consignee country.
  - City, state/province, and postal code are optional (`str | None = None`), permitting empty values for international waybills where these designations do not exist or are omitted.

- **Alternatives Considered**:
  - *Nested sub-models (`shipper: PartyAddress`)*: Breaking `info_section` into nested dictionaries would break the existing FastMCP tool signatures and downstream consumers of `output/<document>.json`.
  - *Renaming `shipper_address` to `shipper_street_address`*: `shipper_address` was retained as the canonical field name with alias support, ensuring zero breaking changes for existing code reading `shipper_address`.

---

### 2. Extraction Prompt Engineering with Negative Constraints

- **Decision**: Update Gemini Flash-Lite extraction prompt in `src/graph/nodes.py` to explicitly require 14 target fields with strict negative constraints:
  1. `airline_prefix`: 3 digits.
  2. `awb_number`: 8 digits.
  3. `shipper_name`: Shipping party company/individual name.
  4. `shipper_address`: Street-level address lines ONLY (street name, building number, suite, floor, unit). MUST NOT include city, state, postal code, country, telephone/fax, or tax identifiers (e.g. EIN, CNPJ).
  5. `shipper_city`: City or municipality name (or empty string if not present).
  6. `shipper_state_province`: State, province, or region code/name (or empty string if not present).
  7. `shipper_postal_code`: Postal code or ZIP code (or empty string if not present).
  8. `shipper_country`: Standard country name or 2-letter ISO code.
  9. `consignee_name`: Receiving party company/individual name.
  10. `consignee_address`: Street-level address lines ONLY. MUST NOT include city, state, postal code, country, telephone/fax, or tax identifiers.
  11. `consignee_city`: City or municipality name (or empty string if not present).
  12. `consignee_state_province`: State, province, or region code/name (or empty string if not present).
  13. `consignee_postal_code`: Postal code or ZIP code (or empty string if not present).
  14. `consignee_country`: Standard country name or 2-letter ISO code.
  15. `issuing_agent_name`: Cargo agent name.
  16. `issuing_agent_city`: Cargo agent city.

- **Rationale**:
  - LLMs excel at simultaneous decomposition and filtering when given clear negative constraints ("MUST NOT include city, state, country, or postal code").
  - Eliminates the need for a secondary parsing LLM call or brittle regular expressions, preserving the sub-second inference latency target (< 2 seconds).
  - Explicitly filtering phone prefixes (`TE:`, `TEL:`, `FAX:`) and tax identifiers (`EIN:`, `CNPJ:`) directly solves real-world noisy waybill samples.

- **Alternatives Considered**:
  - *Post-processing regex heuristics*: Discarded because international addresses vary too widely (e.g., Brazilian addresses vs US vs German vs UAE). The multimodal LLM possesses contextual understanding to accurately delineate street lines from city/state/postal/country.

---

### 3. Validation and Self-Correction Strategy

- **Decision**: Update Pydantic validators on `InfoSection`:
  - `validate_mandatory_strings`: Validates that `airline_prefix`, `awb_number`, `shipper_name`, `shipper_address`, `shipper_country`, `consignee_name`, `consignee_address`, `consignee_country`, `issuing_agent_name`, and `issuing_agent_city` are non-empty strings.
  - `validate_optional_strings`: Normalizes `shipper_city`, `shipper_state_province`, `shipper_postal_code`, `consignee_city`, `consignee_state_province`, `consignee_postal_code` by stripping whitespace and converting empty strings to `None`.
  - Self-correction in LangGraph feeds validation errors (e.g. missing country or invalid AWB number) back to Gemini for up to 2 retry attempts.

- **Rationale**:
  - Strict compliance with Constitution Principle II (Strict Schema Validation & Self-Correction).
  - Ensures clean serialization without whitespace clutter or empty string vs `None` ambiguity.

---

### 4. FastMCP Tool Contract & REPL Integration

- **Decision**:
  - The `validate_awb_section` FastMCP tool validates the updated `InfoSection` schema.
  - `MANDATORY_INFO_FIELDS` in `src/graph/nodes.py` is updated to include the newly mandatory fields (`shipper_name`, `shipper_address`, `shipper_country`, `consignee_name`, `consignee_address`, `consignee_country`, `airline_prefix`, `awb_number`, `issuing_agent_name`, `issuing_agent_city`).
  - `CLIRepl.validate_field_input` in `chat.py` is updated with a default probe dictionary matching the new schema.

- **Rationale**:
  - When mandatory fields (such as shipper country or consignee address) are obscured on a physical document, the assembly node cleanly transitions to `status="hitl"`, presenting the operator with the specific missing field prompt.
  - Optional fields (`city`, `state_province`, `postal_code`) are never flagged as missing in HITL, preventing unnecessary operator friction.
