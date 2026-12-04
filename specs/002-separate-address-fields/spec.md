# Feature Specification: Separate Address Fields for Shipper and Consignee

**Feature Branch**: `002-separate-address-fields`

**Created**: 2026-09-23

**Status**: Draft

**Input**: User description: "user want to update the info extraction data process. Currently, we are getting address of both shipper and consignee, but with city, state, country and postal code. I want you to create separete field and address be free of this typo of info."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Decompose Party Address into Discrete Geographic Fields (Priority: P1)

As a logistics data analyst and downstream system operator,
I want the Air Waybill information extraction process to separate shipper and consignee address blocks into discrete street address, city, state/province, postal code, and country fields,
So that address fields are cleanly separated for automated logistics routing, customs declarations, and geographical querying without street address fields being cluttered with city, state, country, or postal code data.

**Why this priority**: This is the core capability requested by users. Currently, concatenated address blobs prevent automated system ingestion, require error-prone downstream parsing, and fail data cleanliness standards for compliance and customs.

**Independent Test**: Can be fully tested by submitting an Air Waybill document with standard shipper and consignee address blocks and verifying that the resulting extraction records present independent, clean values for street address, city, state/province, postal code, and country, with no duplicate geographic tokens in the street address.

**Acceptance Scenarios**:

1. **Given** an Air Waybill with a multi-line shipper address block (e.g., "742 EXAMPLE CARGO PLAZA, SPRINGFIELD, TX 77001, US"), **When** the information extraction process extracts the shipper details, **Then** the shipper street address is recorded as "742 EXAMPLE CARGO PLAZA", the shipper city as "SPRINGFIELD", the shipper state as "TX", the shipper postal code as "77001", and the shipper country as "US", with city, state, postal code, and country completely excluded from the street address field.
2. **Given** an Air Waybill with a multi-line consignee address block (e.g., "Av. Exemplo 500, Bloco B, 3 Andar, Sampleville, SP, 01000-000, BR"), **When** the information extraction process extracts the consignee details, **Then** the consignee street address is recorded as "Av. Exemplo 500, Bloco B, 3 Andar", the consignee city as "Sampleville", the consignee state as "SP", the consignee postal code as "01000-000", and the consignee country as "BR", free of city, state, postal code, or country tokens.

---

### User Story 2 - Resilient Extraction of International Address Formats (Priority: P2)

As a global air cargo operator,
I want the extraction process to accommodate international address variations where city, state/province subdivisions, or postal codes are not used or omitted,
So that waybills lacking city names, postal codes, or administrative state divisions are processed accurately without spurious validation rejections, as long as mandatory company names, street addresses, and countries are present.

**Why this priority**: Air cargo documents originate globally. While company names, street addresses, and countries are strictly required, enforcing mandatory city, state, or postal code requirements on documents or jurisdictions that omit them would cause widespread extraction failures.

**Independent Test**: Can be fully tested by processing an Air Waybill with international addresses lacking city, postal codes, or provincial subdivisions and verifying that company name, street address, and country are accurately captured while missing optional components remain cleanly empty and pass validation.

**Acceptance Scenarios**:

1. **Given** an Air Waybill where a party's record contains the mandatory company name, street address, and country but no city, postal code, or state/province, **When** information extraction is executed, **Then** party name, street address, and country are extracted into their respective fields, while city, state/province, and postal code are empty, and the record passes mandatory validation.
2. **Given** an Air Waybill where the postal code precedes the city or is placed on a separate postal routing line, **When** information extraction is executed, **Then** the postal code is correctly allocated to the postal code field and removed from both street address and city fields.

---

### User Story 3 - Address Cleansing of Contact and Regulatory Identifiers (Priority: P3)

As a data quality manager,
I want ancillary non-address details (such as telephone numbers, fax numbers, and tax identification codes) embedded in physical address blocks to be excluded from the street address field,
So that the street address strictly represents the physical street location of the facility or warehouse.

**Why this priority**: Real-world waybill address boxes routinely include contact numbers (e.g., "TE +15550100199") and corporate tax identifiers (e.g., "EIN 00-0000000", "CNPJ: 00.000.000/0001-00"). Leaving these in the street address degrades geocoding and automated delivery dispatch.

**Independent Test**: Can be fully tested by processing waybills that include phone numbers or tax numbers within the address area and verifying that the resulting street address field contains only physical address tokens.

**Acceptance Scenarios**:

1. **Given** an address block containing street location information accompanied by telephone numbers or tax identification tags, **When** information extraction is executed, **Then** the street address field contains only physical location information (building, street, suite), with contact tags and tax numbers excluded.

---

### Edge Cases

- **Multi-line Street Details**: When a physical address includes complex location details across multiple lines (e.g., building name, industrial park, floor/suite number), all physical location lines MUST be preserved in the street address field and not prematurely truncated.
- **Varying Country Naming**: Addresses may display 2-letter country codes (e.g., "US"), 3-letter codes ("USA"), or full country names ("United States"). The system MUST cleanly extract the country entity regardless of the representation used in the source document.
- **Postal Codes Containing Letters and Digits**: International postal codes containing alphanumeric formats (e.g., UK "SW1A 1AA", Canada "K1A 0B1") MUST be recognized as postal codes and excluded from street address and city fields.
- **Ambiguous Abbreviations**: Short codes that could be city abbreviations or state codes MUST be resolved based on standard geographic hierarchies so that state and city are correctly categorized.
- **Unclear or Partially Illegible Address Elements**: If a specific geographic field (e.g., postal code) is smudged or illegible while the remainder of the address is readable, the system MUST capture the legible fields and mark the uncertain field as unverified rather than contaminating the street address with unparsed text.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST extract and decompose the address information for both the Shipper and the Consignee into distinct, dedicated fields:
  - Street address
  - City
  - State / Province / Region
  - Postal / ZIP code
  - Country
- **FR-002**: The system MUST ensure that the street address field contains only street-level physical location data (such as street number, street name, suite, unit, building, or industrial park) and is strictly free of city name, state/province, postal/ZIP code, and country.
- **FR-003**: The system MUST extract city name into its designated field for both shipper and consignee.
- **FR-004**: The system MUST extract state, province, or administrative region into its designated field when present in the source document.
- **FR-005**: The system MUST extract postal code or ZIP code into its designated field when present in the source document.
- **FR-006**: The system MUST extract country name or standard country identifier into its designated field for both shipper and consignee.
- **FR-007**: The system MUST treat city, state/province, and postal code as optional fields to support international addresses and documents where city names, postal codes, or regional subdivisions are not present.
- **FR-008**: The system MUST enforce that the mandatory fields required for valid waybill transcription are strictly:
  - AWB airline prefix
  - AWB serial number
  - Shipper company name
  - Shipper street address
  - Shipper country
  - Consignee company name
  - Consignee street address
  - Consignee country
  - Issuing cargo agent name
  - Issuing cargo agent city
- **FR-009**: The system MUST exclude non-address ancillary content (such as phone numbers, fax numbers, and tax identification numbers like EIN or CNPJ) from the street address field.
- **FR-010**: The system MUST include the structured address fields in the output transcription record generated for each processed Air Waybill.

### Key Entities *(include if feature involves data)*

- **Party Address**: A structured data entity representing the physical geographic location of a logistics party:
  - `street_address` (serialized as `shipper_address` / `consignee_address` in the flat InfoSection schema): Primary physical location lines (street name, number, building, suite, unit). Free of city, state, postal code, and country. *(Mandatory)*
  - `city`: Municipality or city where the party is located. *(Optional)*
  - `state_province`: State, province, region, or administrative territory. *(Optional)*
  - `postal_code`: Postal code, ZIP code, or postal routing number. *(Optional)*
  - `country`: Country name or standardized country code. *(Mandatory)*
- **Shipper Party**: The originating consignor party on the Air Waybill, comprising party/company name *(Mandatory)* and a structured Party Address.
- **Consignee Party**: The receiving recipient party on the Air Waybill, comprising party/company name *(Mandatory)* and a structured Party Address.
- **Info Section**: The foundational Air Waybill transcription section containing airline prefix *(Mandatory)*, waybill serial number *(Mandatory)*, Shipper Party, Consignee Party, and issuing cargo agent details (`issuing_agent_name` and `issuing_agent_city` both *Mandatory*).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of successfully transcribed waybill records output discrete fields for street address, city, state/province, postal code, and country for both shipper and consignee.
- **SC-002**: At least 95% of extracted street address fields contain zero occurrences of the extracted city, state/province, postal code, or country values.
- **SC-003**: Address component extraction achieves at least 92% field-level accuracy across benchmark test documents in `sample_data/` (e.g., `sample_awb_001-12345675.pdf` and synthetic AWB fixtures) with legible addresses.
- **SC-004**: Processing time for the decomposed address information extraction does not increase by more than 15% relative to previous single-field address extraction.
- **SC-005**: 0% of valid waybills lacking city, postal code, or state/province subdivisions are rejected when mandatory fields (AWB prefix, AWB number, shipper company name, consignee company name, street address, and country) are present.

## Assumptions

- The strictly mandatory fields for waybill transcription are the AWB airline prefix, AWB serial number, shipper company name, shipper street address, shipper country, consignee company name, consignee street address, consignee country, issuing carrier agent name, and issuing carrier agent city; city, state/province, and postal code are optional due to global geographical variations and document formatting differences.
- Country identification will normalize to ISO 3166-1 alpha-2 codes (e.g., "US", "BR", "DE") where reliably identified, falling back to full country names as printed.
- Ancillary contact information (phone, email) and tax identifiers (EIN, CNPJ) appearing inside the physical address boxes will be excluded from the street address field; future features may capture these in dedicated contact/tax fields if required.
- The structured address extraction applies equally to Master Air Waybills (MAWB) and House Air Waybills (HAWB).
