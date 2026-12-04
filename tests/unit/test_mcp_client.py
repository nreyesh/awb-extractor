"""Unit tests for MCPClientAdapter response normalization and error handling."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services.mcp_client import MCPClientAdapter, _normalize_tool_result


def test_normalize_tool_result_with_dict():
    data = {"status": "ok", "value": 42}
    assert _normalize_tool_result(data) == data


def test_normalize_tool_result_with_list_of_text_blocks():
    raw = [{"type": "text", "text": '{"pages": [{"page_number": 1}], "has_awb": true}'}]
    normalized = _normalize_tool_result(raw)
    assert isinstance(normalized, dict)
    assert normalized["has_awb"] is True
    assert len(normalized["pages"]) == 1


def test_normalize_tool_result_with_list_of_objects_having_text_attr():
    class ContentBlock:
        def __init__(self, text: str):
            self.text = text

    raw = [ContentBlock('{"is_valid": true, "errors": []}')]
    normalized = _normalize_tool_result(raw)
    assert isinstance(normalized, dict)
    assert normalized["is_valid"] is True
    assert normalized["errors"] == []


def test_normalize_tool_result_with_json_string():
    raw_str = '{"document_name": "test.pdf", "total_pages": 1}'
    normalized = _normalize_tool_result(raw_str)
    assert isinstance(normalized, dict)
    assert normalized["document_name"] == "test.pdf"


def test_normalize_tool_result_with_tuple():
    raw_tuple = ([{"type": "text", "text": '{"airline_prefix": "001"}'}], None)
    normalized = _normalize_tool_result(raw_tuple)
    assert isinstance(normalized, dict)
    assert normalized["airline_prefix"] == "001"


def test_normalize_tool_result_with_content_attr():
    mock_msg = MagicMock()
    mock_msg.content = [{"type": "text", "text": '{"result": "success"}'}]
    normalized = _normalize_tool_result(mock_msg)
    assert normalized == {"result": "success"}


def test_normalize_tool_result_with_invalid_or_empty():
    assert _normalize_tool_result([]) == {}
    assert _normalize_tool_result("") == {}
    assert _normalize_tool_result("not-json") == {}
    assert _normalize_tool_result([123, 456]) == {}
    assert _normalize_tool_result([{"unknown": 123}]) == {"unknown": 123}


@pytest.mark.asyncio
async def test_mcp_client_classify_document_pages_unwraps_list():
    adapter = MCPClientAdapter()
    mock_tool = MagicMock()
    mock_tool.name = "classify_document_pages"
    mock_tool.ainvoke = AsyncMock(
        return_value=[
            {
                "type": "text",
                "text": '{"document_name": "sample.pdf", "has_awb": true, "pages": []}',
            }
        ]
    )

    mock_client = MagicMock()
    mock_client.get_tools = AsyncMock(return_value=[mock_tool])

    with patch.object(adapter, "get_client", return_value=mock_client):
        result = await adapter.classify_document_pages("sample.pdf")

    assert isinstance(result, dict)
    assert result["document_name"] == "sample.pdf"
    assert result["has_awb"] is True
    assert result["pages"] == []


@pytest.mark.asyncio
async def test_mcp_client_validate_awb_section_unwraps_list():
    adapter = MCPClientAdapter()
    mock_tool = MagicMock()
    mock_tool.name = "validate_awb_section"
    mock_tool.ainvoke = AsyncMock(
        return_value=[
            {
                "type": "text",
                "text": '{"is_valid": true, "errors": [], "validated_data": {"awb_number": "12345675"}}',
            }
        ]
    )

    mock_client = MagicMock()
    mock_client.get_tools = AsyncMock(return_value=[mock_tool])

    with patch.object(adapter, "get_client", return_value=mock_client):
        result = await adapter.validate_awb_section(
            "info", {"airline_prefix": "001", "awb_number": "12345675"}
        )

    assert isinstance(result, dict)
    assert result["is_valid"] is True
    assert result["errors"] == []
    assert result["validated_data"]["awb_number"] == "12345675"
