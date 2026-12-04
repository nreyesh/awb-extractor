"""Unit tests for LLM extraction, content unpacking, and error handling in graph nodes."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.graph.nodes import extract_info_node, extract_info_with_llm
from src.graph.state import GraphState


@pytest.mark.asyncio
async def test_extract_info_with_llm_handles_list_content(tmp_path: Path):
    """
    Verifies that extract_info_with_llm properly unpacks multi-part response
    content when returned as a list of dictionaries by LangChain / Gemini.
    """
    img_path = tmp_path / "test_crop.png"
    img_path.write_bytes(b"\x89PNG\r\n\x1a\nfakeimagecontent")

    expected_payload = {
        "airline_prefix": "001",
        "awb_number": "12345675",
        "shipper_name": "Mock Freight Forwarding GmbH",
        "shipper_address": "100 Example Cargo Way, Building 4",
        "shipper_city": "Exampleberg",
        "shipper_state_province": "EX",
        "shipper_postal_code": "10001",
        "shipper_country": "DE",
        "consignee_name": "Example Logistics Ltda.",
        "consignee_address": "Av. Exemplo 1000, Floor 4, Suite 400",
        "consignee_city": "Sampleville",
        "consignee_state_province": "SP",
        "consignee_postal_code": "01000-000",
        "consignee_country": "BR",
        "issuing_agent_name": "MOCK AIR CARGO AGENT",
        "issuing_agent_city": "EXAMPLEBERG",
    }

    mock_response = MagicMock()
    mock_response.content = [
        {
            "type": "text",
            "text": json.dumps(expected_payload),
            "extras": {"signature": "abc123xyz"},
        }
    ]

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=mock_response)

    with (
        patch("src.graph.nodes.ChatGoogleGenerativeAI", return_value=mock_llm),
        patch("src.graph.nodes.settings.GEMINI_API_KEY", "dummy-key"),
    ):
        result = await extract_info_with_llm(str(img_path))

    assert result == expected_payload
    assert result["airline_prefix"] == "001"
    assert result["awb_number"] == "12345675"


@pytest.mark.asyncio
async def test_extract_info_with_llm_handles_markdown_and_preamble(tmp_path: Path):
    """
    Verifies that extract_info_with_llm extracts JSON even when wrapped in
    markdown code blocks and explanatory preamble text.
    """
    img_path = tmp_path / "test_crop.png"
    img_path.write_bytes(b"\x89PNG\r\n\x1a\nfakeimagecontent")

    expected_payload = {
        "airline_prefix": "001",
        "awb_number": "12345675",
        "shipper_name": "ACME CORP",
    }

    mock_response = MagicMock()
    mock_response.content = f"Here is the transcription:\n```json\n{json.dumps(expected_payload)}\n```\nEnd of output."

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=mock_response)

    with (
        patch("src.graph.nodes.ChatGoogleGenerativeAI", return_value=mock_llm),
        patch("src.graph.nodes.settings.GEMINI_API_KEY", "dummy-key"),
    ):
        result = await extract_info_with_llm(str(img_path))

    assert result == expected_payload


@pytest.mark.asyncio
async def test_extract_info_node_catches_unhandled_exception(tmp_path: Path):
    """
    Verifies that extract_info_node catches extraction exceptions and stores
    an empty dict rather than terminating the LangGraph state machine.
    """
    state: GraphState = {
        "document_path": "test.pdf",
        "document_name": "test.pdf",
        "total_pages": 1,
        "page_images": [],
        "page_classifications": [],
        "active_awb_pages": [1],
        "current_page_index": 0,
        "cropped_snippets": {"p1_info": str(tmp_path / "crop.png")},
        "raw_extractions": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
        "correction_attempts": 0,
        "status": "extracting",
        "output_file_path": None,
        "output_dir": str(tmp_path / "output"),
    }

    with patch(
        "src.graph.nodes.extract_info_with_llm",
        side_effect=json.JSONDecodeError("Expecting property", "doc", 2),
    ):
        result = await extract_info_node(state)

    assert "raw_extractions" in result
    assert result["raw_extractions"] == {1: {}}
