"""Integration tests for assembly-phase HITL review and value injection."""

from pathlib import Path
from unittest.mock import patch

import pytest

from src.graph.nodes import apply_hitl_injection
from src.graph.state import GraphState
from src.graph.workflow import create_awb_graph
from src.models.enums import ValidationStatus


@pytest.mark.asyncio
async def test_assembly_detects_missing_mandatory_field_and_sets_hitl(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that when a mandatory field is missing from extraction,
    assemble_node flags it in missing_mandatory_fields and sets status to 'hitl'.
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(synthetic_awb_pdf),
        "document_name": synthetic_awb_pdf.name,
        "total_pages": 0,
        "page_images": [],
        "page_classifications": [],
        "active_awb_pages": [],
        "current_page_index": 0,
        "cropped_snippets": {},
        "raw_extractions": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
        "validation_issues": [],
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    # Missing consignee_name
    missing_consignee_dict = valid_info_dict.copy()
    missing_consignee_dict["consignee_name"] = ""

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        return missing_consignee_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        state = await graph.ainvoke(initial_state)

    assert state["status"] == "hitl"
    assert len(state["missing_mandatory_fields"]) >= 1
    assert any(
        f.get("field_name") == "consignee_name"
        for f in state["missing_mandatory_fields"]
    )


@pytest.mark.asyncio
async def test_operator_value_injection_validates_and_completes(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests injecting a missing mandatory value via apply_hitl_injection:
    validates the new data, marks as USER_INJECTED, and completes persistence.
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(synthetic_awb_pdf),
        "document_name": synthetic_awb_pdf.name,
        "total_pages": 0,
        "page_images": [],
        "page_classifications": [],
        "active_awb_pages": [],
        "current_page_index": 0,
        "cropped_snippets": {},
        "raw_extractions": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
        "validation_issues": [],
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    missing_consignee_dict = valid_info_dict.copy()
    missing_consignee_dict["consignee_name"] = ""

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        return missing_consignee_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        hitl_state = await graph.ainvoke(initial_state)

    assert hitl_state["status"] == "hitl"

    # Operator injects the missing consignee_name
    injections = {"consignee_name": "GLOBAL FREIGHT SERVICES LTD"}
    final_state = await apply_hitl_injection(hitl_state, injections)

    assert final_state["status"] == "completed"
    assert final_state["output_file_path"] is not None
    assert len(final_state["validated_waybills"]) == 1

    record = final_state["validated_waybills"][0]
    assert record["validation_status"] == ValidationStatus.USER_INJECTED.value
    assert record["info_section"]["consignee_name"] == "GLOBAL FREIGHT SERVICES LTD"


@pytest.mark.asyncio
async def test_hitl_ignores_omitted_optional_fields(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that when optional fields (city, state, postal code) are None or omitted,
    assemble_node does NOT set status to 'hitl' and completes successfully.
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(synthetic_awb_pdf),
        "document_name": synthetic_awb_pdf.name,
        "total_pages": 0,
        "page_images": [],
        "page_classifications": [],
        "active_awb_pages": [],
        "current_page_index": 0,
        "cropped_snippets": {},
        "raw_extractions": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
        "validation_issues": [],
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    # Optional fields omitted
    omitted_dict = valid_info_dict.copy()
    omitted_dict["shipper_city"] = None
    omitted_dict["shipper_state_province"] = None
    omitted_dict["shipper_postal_code"] = None
    omitted_dict["consignee_city"] = None
    omitted_dict["consignee_state_province"] = None
    omitted_dict["consignee_postal_code"] = None

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        return omitted_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        state = await graph.ainvoke(initial_state)

    assert state["status"] == "completed"
    assert len(state["missing_mandatory_fields"]) == 0
    assert len(state["validated_waybills"]) == 1


@pytest.mark.asyncio
async def test_hitl_triggers_on_missing_mandatory_country(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that when mandatory shipper_country is missing, HITL is triggered.
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(synthetic_awb_pdf),
        "document_name": synthetic_awb_pdf.name,
        "total_pages": 0,
        "page_images": [],
        "page_classifications": [],
        "active_awb_pages": [],
        "current_page_index": 0,
        "cropped_snippets": {},
        "raw_extractions": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
        "validation_issues": [],
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    missing_country_dict = valid_info_dict.copy()
    missing_country_dict["shipper_country"] = ""

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        return missing_country_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        state = await graph.ainvoke(initial_state)

    assert state["status"] == "hitl"
    assert any(
        f.get("field_name") == "shipper_country"
        for f in state["missing_mandatory_fields"]
    )
