"""Integration tests for multi-turn self-correction loops and error context formatting."""

from pathlib import Path
from unittest.mock import patch

import pytest

from src.graph.state import GraphState
from src.graph.workflow import create_awb_graph
from src.models.enums import ValidationStatus


@pytest.mark.asyncio
async def test_self_correction_loop_recovers_invalid_check_digit(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that a check digit mismatch triggers a self-correction loop,
    re-invokes extract with error context, and successfully saves as AUTO_CORRECTED.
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
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    # First turn: returns invalid check digit (12345674 instead of 12345675)
    # Second turn: self-correction succeeds and returns valid_info_dict
    invalid_dict = valid_info_dict.copy()
    invalid_dict["awb_number"] = "12345674"

    call_count = 0
    passed_error_context = None

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        nonlocal call_count, passed_error_context
        call_count += 1
        passed_error_context = error_context
        if call_count == 1:
            return invalid_dict
        return valid_info_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        final_state = await graph.ainvoke(initial_state)

    assert call_count == 2
    assert passed_error_context is not None
    assert (
        "awb_number" in passed_error_context
        or "check digit" in passed_error_context.lower()
    )
    assert len(final_state["validated_waybills"]) == 1

    record = final_state["validated_waybills"][0]
    assert record["validation_status"] == ValidationStatus.AUTO_CORRECTED.value
    assert record["info_section"]["awb_number"] == "12345675"
    assert record["info_section"]["shipper_address"] == "123 AIRPORT BLVD"
    assert record["info_section"]["shipper_city"] == "MIAMI"
    assert record["info_section"]["shipper_state_province"] == "FL"
    assert record["info_section"]["shipper_postal_code"] == "33101"
    assert record["info_section"]["shipper_country"] == "US"


@pytest.mark.asyncio
async def test_self_correction_loop_caps_at_max_retries(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that persistent validation failures cap at 2 retries without infinite looping.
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
        "correction_attempts": 0,
        "status": "triage",
        "output_file_path": None,
        "output_dir": str(output_dir),
    }

    invalid_dict = valid_info_dict.copy()
    invalid_dict["awb_number"] = "12345674"

    call_count = 0

    async def mocked_llm(crop_path: str, error_context: str | None = None):
        nonlocal call_count
        call_count += 1
        return invalid_dict

    with patch("src.graph.nodes.extract_info_with_llm", side_effect=mocked_llm):
        final_state = await graph.ainvoke(initial_state)

    # Initial attempt (1) + 2 retries = 3 total attempts
    assert call_count == 3
    assert final_state["status"] == "completed"
    assert len(final_state["validated_waybills"]) == 1
    record = final_state["validated_waybills"][0]
    assert record["validation_status"] == ValidationStatus.INCOMPLETE.value
    assert len(record["validation_issues"]) >= 1
