# Tasks: Separate Address Fields for Shipper and Consignee

**Feature**: `002-separate-address-fields`
**Branch**: `002-separate-address-fields`
**Date**: 2026-09-28
**Spec**: [`specs/002-separate-address-fields/spec.md`](./spec.md) | **Plan**: [`specs/002-separate-address-fields/plan.md`](./plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and test fixture setup

- [X] T001 Synchronize virtual environment and verify dependencies via `uv sync` in `pyproject.toml`
- [X] T002 [P] Update `valid_info_dict` fixture in `tests/conftest.py` to include discrete address fields (`shipper_address`, `shipper_city`, `shipper_state_province`, `shipper_postal_code`, `shipper_country`, `consignee_address`, `consignee_city`, `consignee_state_province`, `consignee_postal_code`, `consignee_country`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core schema validation and FastMCP tool updates that MUST be complete before user story extraction

**⚠️ CRITICAL**: No user story extraction work can begin until this foundational phase is complete

- [X] T003 [P] Write unit tests for updated `InfoSection` schema in `tests/unit/test_models.py` verifying mandatory fields (`airline_prefix`, `awb_number`, `shipper_name`, `shipper_address`, `shipper_country`, `consignee_name`, `consignee_address`, `consignee_country`, `issuing_agent_name`, `issuing_agent_city`) and optional fields (`shipper_city`, `shipper_state_province`, `shipper_postal_code`, `consignee_city`, `consignee_state_province`, `consignee_postal_code`)
- [X] T004 [P] Write contract tests for FastMCP `validate_awb_section` tool in `tests/contract/test_mcp_validator.py` verifying validation with decomposed address attributes
- [X] T005 Update `InfoSection` Pydantic model in `src/models/waybill.py` with verbatim constraints:
  - `shipper_address`: "Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string."
  - `shipper_city`: "City or municipality name. Stripped string or None."
  - `shipper_state_province`: "State, province, or region. Stripped string or None."
  - `shipper_postal_code`: "Postal or ZIP code. Stripped string or None."
  - `shipper_country`: "Country name or standard 2-letter ISO code (US, BR, etc.). Non-empty string."
  - `consignee_address`: "Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string."
  - `consignee_city`: "City or municipality name. Stripped string or None."
  - `consignee_state_province`: "State, province, or region. Stripped string or None."
  - `consignee_postal_code`: "Postal or ZIP code. Stripped string or None."
  - `consignee_country`: "Country name or standard 2-letter ISO code (US, BR, etc.). Non-empty string."
- [X] T006 Update `validate_awb_section` tool in `src/server/tools/validator.py` to validate incoming section payloads against the updated `InfoSection` model
- [X] T007 Update probe payload dictionary in `CLIRepl.validate_field_input` in `chat.py` to include the updated mandatory fields

**Checkpoint**: Foundation ready — domain models, validators, and contract tests pass. User story implementation can now begin.

---

## Phase 3: User Story 1 - Decompose Party Address into Discrete Geographic Fields (Priority: P1) 🎯 MVP

**Goal**: Extract and decompose shipper and consignee address blocks into discrete street address, city, state/province, postal code, and country fields, ensuring street address contains only physical street-level details free of city, state, country, or postal code tokens.

**Independent Test**: Submit an Air Waybill document with complete standard addresses (e.g. `sample_awb_001-12345675.pdf`); verify extraction generates discrete fields in `./output/<doc>.json` and `shipper_address`/`consignee_address` contain no duplicated city/state/postal/country tokens.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T008 [P] [US1] Write integration test in `tests/integration/test_graph_flow.py` asserting that extraction output produces discrete address fields (`shipper_city`, `shipper_state_province`, `shipper_postal_code`, `shipper_country`, `consignee_city`, etc.) in the consolidated JSON record

### Implementation for User Story 1

- [X] T009 [US1] Update Gemini Flash-Lite extraction prompt in `src/graph/nodes.py` (`extract_info_section`) to request 16 fields with negative constraints instructing the model to cleanly extract street-level lines into `shipper_address` and `consignee_address` while omitting city, state, postal code, and country
- [X] T010 [US1] Update fallback `InfoSection.model_construct` in `validate_info_node` in `src/graph/nodes.py` to populate all 16 fields
- [X] T011 [US1] Update `MANDATORY_INFO_FIELDS` in `src/graph/nodes.py` to include `shipper_name`, `shipper_address`, `shipper_country`, `consignee_name`, `consignee_address`, and `consignee_country`
- [X] T012 [US1] Update mock extractions in `tests/integration/test_graph_flow.py` and verify all tests pass for User Story 1

**Checkpoint**: User Story 1 is fully functional and independently testable (MVP delivery).

---

## Phase 4: User Story 2 - Resilient Extraction of International Address Formats (Priority: P2)

**Goal**: Accommodate international address variations where city, state/province subdivisions, or postal codes are not used or omitted, ensuring waybills pass validation as long as mandatory company names, street addresses, and countries are present.

**Independent Test**: Process an Air Waybill with international addresses lacking city, postal code, or provincial subdivisions; verify `shipper_name`, `consignee_name`, street addresses, and countries are extracted and validated, while missing optional components remain `None` without failing validation.

### Tests for User Story 2 ⚠️

- [X] T013 [P] [US2] Write unit tests in `tests/unit/test_models.py` verifying `InfoSection` accepts payloads where `city`, `state_province`, and `postal_code` are `None` or omitted while mandatory fields are present
- [X] T014 [P] [US2] Write contract tests in `tests/contract/test_mcp_validator.py` verifying FastMCP `validate_awb_section` accepts valid records lacking optional geographic fields

### Implementation for User Story 2

- [X] T015 [US2] Update `assemble_node` in `src/graph/nodes.py` to ensure only `MANDATORY_INFO_FIELDS` are checked for missing values and optional fields (`city`, `state_province`, `postal_code`) never trigger HITL prompts
- [X] T016 [US2] Update HITL integration tests in `tests/integration/test_hitl.py` to verify HITL only triggers when a mandatory field (e.g. `shipper_country`) is missing, and does NOT trigger when `postal_code` or `city` is omitted

**Checkpoint**: User Stories 1 AND 2 are both independently functional and validated.

---

## Phase 5: User Story 3 - Address Cleansing of Contact and Regulatory Identifiers (Priority: P3)

**Goal**: Exclude ancillary non-address details (such as telephone numbers, fax numbers, and tax identification codes like EIN or CNPJ) embedded in physical address blocks from the street address field.

**Independent Test**: Process an Air Waybill containing phone numbers (e.g. `TE +15550100199`) or tax identifiers (e.g. `EIN 00-0000000`, `CNPJ: 00.000.000/0001-00`) within the address area; verify that the resulting street address field contains only physical address tokens.

### Tests for User Story 3 ⚠️

- [X] T017 [P] [US3] Write unit test in `tests/unit/test_models.py` asserting that street addresses cleansed of phone and tax tokens validate properly
- [X] T018 [P] [US3] Write integration test in `tests/integration/test_graph_flow.py` with mock extraction containing phone numbers and tax codes in raw inputs, verifying that persisted `shipper_address` and `consignee_address` are free of phone/tax markers

### Implementation for User Story 3

- [X] T019 [US3] Enhance extraction prompt in `src/graph/nodes.py` with explicit negative filtering instructions targeting telephone tags (`TE`, `TEL`, `PHONE`, `FAX`) and tax registration numbers (`EIN`, `CNPJ`, `VAT`, `TAX ID`)

**Checkpoint**: All user stories (P1, P2, P3) are fully functional and independently verified.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Verification, regression testing, and documentation alignment

- [X] T020 [P] Update self-correction integration tests in `tests/integration/test_self_correction.py` to match the updated 16-field `InfoSection` schema
- [X] T021 [P] Update CLI REPL integration tests in `tests/integration/test_cli_repl.py` for updated probe data and mandatory field prompts
- [X] T022 Execute manual quickstart verification scenarios per [`specs/002-separate-address-fields/quickstart.md`](./quickstart.md)
- [X] T023 Run complete test suite via `uv run pytest` to ensure 100% test pass rate with zero regressions

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Phase 1 completion — **BLOCKS all user stories**.
- **User Story 1 (Phase 3 - MVP)**: Depends on Phase 2 completion.
- **User Story 2 (Phase 4)**: Depends on Phase 2 completion; can proceed in parallel or after US1.
- **User Story 3 (Phase 5)**: Depends on Phase 2 completion; enhances US1 prompt.
- **Polish (Phase 6)**: Depends on all user stories being complete.

### User Story Dependencies

- **User Story 1 (P1)**: Independent of US2 and US3. Core discrete address decomposition.
- **User Story 2 (P2)**: Independent of US3. Relies on `InfoSection` optional field handling from Phase 2.
- **User Story 3 (P3)**: Builds on US1 prompt in `src/graph/nodes.py` to add contact/tax negative filtering.

### Parallel Opportunities

- **Phase 1**: T002 can proceed in parallel with virtual environment sync.
- **Phase 2**: T003 (unit tests) and T004 (contract tests) can be written in parallel before model implementation.
- **Phase 3**: T008 (US1 integration test) can be written while reviewing prompts.
- **Phase 4**: T013 (unit tests) and T014 (contract tests) can be written in parallel.
- **Phase 5**: T017 (unit test) and T018 (integration test) can be written in parallel.
- **Phase 6**: T020 and T021 can run in parallel.

---

## Parallel Example: Foundational Phase

```bash
# Launch test creation in parallel:
Task T003: "Write unit tests for updated InfoSection schema in tests/unit/test_models.py"
Task T004: "Write contract tests for FastMCP validate_awb_section tool in tests/contract/test_mcp_validator.py"

# Implement core model and FastMCP tool:
Task T005: "Update InfoSection Pydantic model in src/models/waybill.py"
Task T006: "Update validate_awb_section tool in src/server/tools/validator.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (`uv sync`, test fixtures).
2. Complete Phase 2: Foundational (Pydantic models, validators, FastMCP tool updates).
3. Complete Phase 3: User Story 1 (Prompt update, assembly list, graph integration test).
4. **STOP and VALIDATE**: Verify User Story 1 independently with `uv run pytest tests/unit/test_models.py tests/integration/test_graph_flow.py`.

### Incremental Delivery

1. Foundation ready (Phase 1 + 2) → All schema contracts and validators in place.
2. Deliver US1 (MVP) → Multi-line addresses decomposed into clean street address, city, state, postal code, and country.
3. Deliver US2 → Optional city/state/postal code handling for international waybills.
4. Deliver US3 → Cleansing of phone and tax IDs from physical address fields.
5. Polish (Phase 6) → Complete test suite execution and verification.
