# Data Model: Separate Address Fields for Shipper and Consignee

**Feature**: `002-separate-address-fields`
**Date**: 2026-09-28

## Domain Models & Schemas

### 1. Updated `InfoSection` Model

Representing the transcribed core identification, party details, and decomposed address structures:

| Field | Type | Mandatory? | Constraint / Validation Rule |
|-------|------|------------|------------------------------|
| `airline_prefix` | `str` | **Yes** | Exactly 3 numeric digits (`^\d{3}$`). |
| `awb_number` | `str` | **Yes** | 8-digit serial number satisfying Modulo-7 check digit: `int(serial[:7]) % 7 == int(serial[7])`. |
| `shipper_name` | `str` | **Yes** | Shipping company or individual name. Non-empty string. |
| `shipper_address` | `str` | **Yes** | Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string. |
| `shipper_city` | `Optional[str]` | *No* | City or municipality name. Stripped string or `None`. |
| `shipper_state_province` | `Optional[str]` | *No* | State, province, or region. Stripped string or `None`. |
| `shipper_postal_code` | `Optional[str]` | *No* | Postal or ZIP code. Stripped string or `None`. |
| `shipper_country` | `str` | **Yes** | Country name or standard 2-letter ISO code (`US`, `BR`, etc.). Non-empty string. |
| `consignee_name` | `str` | **Yes** | Receiving company or individual name. Non-empty string. |
| `consignee_address` | `str` | **Yes** | Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string. |
| `consignee_city` | `Optional[str]` | *No* | City or municipality name. Stripped string or `None`. |
| `consignee_state_province` | `Optional[str]` | *No* | State, province, or region. Stripped string or `None`. |
| `consignee_postal_code` | `Optional[str]` | *No* | Postal or ZIP code. Stripped string or `None`. |
| `consignee_country` | `str` | **Yes** | Country name or standard 2-letter ISO code (`US`, `BR`, etc.). Non-empty string. |
| `issuing_agent_name` | `str` | **Yes** | Issuing cargo agent name. Non-empty string. |
| `issuing_agent_city` | `str` | **Yes** | Issuing cargo agent city. Non-empty string. |

---

### 2. Validation & Normalization Rules

1. **Mandatory Non-Empty Validator**:
   The following 10 fields MUST be present, non-empty, and contain non-whitespace characters:
   - `airline_prefix`
   - `awb_number`
   - `shipper_name`
   - `shipper_address`
   - `shipper_country`
   - `consignee_name`
   - `consignee_address`
   - `consignee_country`
   - `issuing_agent_name`
   - `issuing_agent_city`

2. **Optional Field Normalization**:
   The following 6 fields are optional:
   - `shipper_city`, `shipper_state_province`, `shipper_postal_code`
   - `consignee_city`, `consignee_state_province`, `consignee_postal_code`
   Values that are empty strings, whitespace-only, or `None` are normalized to `None`. Non-empty values are stripped of surrounding whitespace.

3. **IATA Modulo-7 Serial Check-Digit**:
   Enforced on `awb_number`:
   - 8 digits total.
   - First 7 digits modulo 7 must equal the 8th digit (`int(awb_number[:7]) % 7 == int(awb_number[7])`).

---

### 3. Model Hierarchy in Persisted Shipment Record

```mermaid
classDiagram
    class DocumentShipmentRecord {
        +str document_name
        +int total_pages
        +str triage_outcome
        +datetime processed_at
        +List~AirWaybillRecord~ master_waybills
        +dict metadata
    }
    
    class AirWaybillRecord {
        +str waybill_id
        +WaybillType waybill_type
        +int source_page_number
        +ValidationStatus validation_status
        +InfoSection info_section
        +List~ValidationIssue~ validation_issues
    }
    
    class InfoSection {
        +str airline_prefix
        +str awb_number
        +str shipper_name
        +str shipper_address
        +Optional~str~ shipper_city
        +Optional~str~ shipper_state_province
        +Optional~str~ shipper_postal_code
        +str shipper_country
        +str consignee_name
        +str consignee_address
        +Optional~str~ consignee_city
        +Optional~str~ consignee_state_province
        +Optional~str~ consignee_postal_code
        +str consignee_country
        +str issuing_agent_name
        +str issuing_agent_city
    }
    
    DocumentShipmentRecord "1" *-- "*" AirWaybillRecord
    AirWaybillRecord "1" *-- "1" InfoSection
```

---

### 4. Human-in-the-Loop (HITL) State Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Extraction: Image crop submitted to Gemini Flash-Lite
    Extraction --> Validation: Validate against InfoSection schema via FastMCP
    
    Validation --> Validated: All mandatory fields valid
    Validation --> SelfCorrection: Validation failure (attempts < 2)
    SelfCorrection --> Extraction: Re-prompt with error context
    
    Validation --> CheckAssembly: Validation failure (attempts >= 2)
    CheckAssembly --> IncompleteRecord: Store with INCOMPLETE status
    
    Validated --> Assemble: Check mandatory fields
    Assemble --> Completed: All mandatory fields present
    Assemble --> HITLPrompt: Missing mandatory field (e.g. shipper_country unreadable)
    
    HITLPrompt --> Validated: Operator provides valid value in REPL
    HITLPrompt --> IncompleteRecord: Operator types 'skip'
    
    Completed --> PersistJSON: Write ./output/<doc>.json
    IncompleteRecord --> PersistJSON: Write ./output/<doc>.json
    PersistJSON --> [*]
```
