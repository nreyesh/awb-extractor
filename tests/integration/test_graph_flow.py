"""Integration test for standard AWB transcription workflow with mocked LLM."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.graph.state import GraphState
from src.graph.workflow import create_awb_graph


@pytest.mark.asyncio
async def test_standard_awb_workflow_graph_flow(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """Executes the full LangGraph workflow end-to-end on synthetic_awb_pdf with mocked LLM."""
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Initialize graph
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

    # Mock the LLM call to return the valid_info_dict
    with patch(
        "src.graph.nodes.extract_info_with_llm", new_callable=AsyncMock
    ) as mock_llm:
        mock_llm.return_value = valid_info_dict

        final_state = await graph.ainvoke(initial_state)

    assert final_state["status"] == "completed"
    assert len(final_state["validated_waybills"]) >= 1
    assert final_state["output_file_path"] is not None

    output_path = Path(final_state["output_file_path"])
    assert output_path.exists()

    with open(output_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["document_name"] == synthetic_awb_pdf.name
    assert data["triage_outcome"] == "mawb_only"
    assert len(data["master_waybills"]) == 1
    record = data["master_waybills"][0]
    assert record["waybill_type"] == "MAWB"
    assert record["validation_status"] == "valid"
    assert record["info_section"]["awb_number"] == valid_info_dict["awb_number"]
    assert (
        record["info_section"]["shipper_address"] == valid_info_dict["shipper_address"]
    )
    assert record["info_section"]["shipper_city"] == valid_info_dict["shipper_city"]
    assert (
        record["info_section"]["shipper_state_province"]
        == valid_info_dict["shipper_state_province"]
    )
    assert (
        record["info_section"]["shipper_postal_code"]
        == valid_info_dict["shipper_postal_code"]
    )
    assert (
        record["info_section"]["shipper_country"] == valid_info_dict["shipper_country"]
    )
    assert (
        record["info_section"]["consignee_address"]
        == valid_info_dict["consignee_address"]
    )
    assert record["info_section"]["consignee_city"] == valid_info_dict["consignee_city"]
    assert (
        record["info_section"]["consignee_country"]
        == valid_info_dict["consignee_country"]
    )


@pytest.mark.asyncio
async def test_sample_awb_end_to_end_graph_flow(
    valid_info_dict: dict, tmp_path: Path
):
    """
    Executes the full LangGraph workflow end-to-end on sample_data/sample_awb_001-12345675.pdf
    using the real YOLO model for triage detection and mocked LLM for extraction.
    """
    sample_pdf = Path("sample_data/sample_awb_001-12345675.pdf")
    if not sample_pdf.exists():
        pytest.skip("sample_data/sample_awb_001-12345675.pdf not found")

    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(sample_pdf),
        "document_name": sample_pdf.name,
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

    with patch(
        "src.graph.nodes.extract_info_with_llm", new_callable=AsyncMock
    ) as mock_llm:
        mock_llm.return_value = valid_info_dict

        final_state = await graph.ainvoke(initial_state)

    assert final_state["status"] == "completed"
    # YOLO should have detected pages 1 and 4 as active AWBs
    assert final_state["active_awb_pages"] == [1, 4]
    assert len(final_state["validated_waybills"]) == 2
    assert final_state["output_file_path"] is not None

    output_path = Path(final_state["output_file_path"])
    assert output_path.exists()

    with open(output_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["document_name"] == sample_pdf.name
    assert data["triage_outcome"] == "mawb_only"
    assert len(data["master_waybills"]) == 2
    for record in data["master_waybills"]:
        assert record["waybill_type"] == "MAWB"
        assert record["validation_status"] == "valid"
        info = record["info_section"]
        assert info["shipper_address"] == "123 AIRPORT BLVD"
        assert info["shipper_city"] == "MIAMI"
        assert info["shipper_country"] == "US"
        assert info["consignee_address"] == "456 IMPORT ROAD"
        assert info["consignee_country"] == "GB"


@pytest.mark.asyncio
async def test_graph_flow_cleansed_address_with_phone_and_tax(
    synthetic_awb_pdf: Path, valid_info_dict: dict, tmp_path: Path
):
    """
    Tests that real-world raw address representations with phone and tax tags
    produce output records with strictly cleansed physical street addresses.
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

    cleansed_dict = valid_info_dict.copy()
    cleansed_dict["shipper_address"] = "742 EXAMPLE CARGO PLAZA"
    cleansed_dict["shipper_city"] = "SPRINGFIELD"
    cleansed_dict["shipper_state_province"] = "TX"
    cleansed_dict["shipper_postal_code"] = "77001"
    cleansed_dict["shipper_country"] = "US"
    cleansed_dict["consignee_address"] = "Av. Exemplo 500, Bloco B, 3 Andar"
    cleansed_dict["consignee_city"] = "Sampleville"
    cleansed_dict["consignee_state_province"] = "SP"
    cleansed_dict["consignee_postal_code"] = "01000-000"
    cleansed_dict["consignee_country"] = "BR"

    with patch(
        "src.graph.nodes.extract_info_with_llm", new_callable=AsyncMock
    ) as mock_llm:
        mock_llm.return_value = cleansed_dict

        final_state = await graph.ainvoke(initial_state)

    assert final_state["status"] == "completed"
    record = final_state["validated_waybills"][0]
    info = record["info_section"]
    assert info["shipper_address"] == "742 EXAMPLE CARGO PLAZA"
    assert "EIN" not in info["shipper_address"]
    assert "TE +" not in info["shipper_address"]
    assert "SPRINGFIELD" not in info["shipper_address"]
    assert info["consignee_address"] == "Av. Exemplo 500, Bloco B, 3 Andar"
    assert "CNPJ" not in info["consignee_address"]
    assert "Sampleville" not in info["consignee_address"]
