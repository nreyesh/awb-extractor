"""MCP Client Adapter for communicating with the FastMCP microservice."""

import json
import logging
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

from src.config.settings import settings

logger = logging.getLogger("mcp_client")


def _normalize_tool_result(result: Any) -> dict[str, Any]:
    """
    Unwraps and normalizes LangChain/FastMCP tool invocation outputs into a dict.

    Handles:
    - Dict responses directly
    - List of MCP content blocks (e.g. [{'type': 'text', 'text': '...'}]) or objects with .text
    - JSON strings
    - Tuples (e.g. content_and_artifact pairs)
    - Objects with .content attribute (e.g. ToolMessage)
    """
    if isinstance(result, dict):
        return result

    if isinstance(result, tuple):
        for item in result:
            norm = _normalize_tool_result(item)
            if norm:
                return norm
        return {}

    if hasattr(result, "content"):
        return _normalize_tool_result(result.content)

    if isinstance(result, list):
        if not result:
            return {}
        text_parts: list[str] = []
        for item in result:
            if isinstance(item, dict) and "text" in item:
                text_parts.append(str(item["text"]))
            elif hasattr(item, "text"):
                text_parts.append(str(item.text))
            elif isinstance(item, str):
                text_parts.append(item)
            elif isinstance(item, dict) and len(result) == 1:
                return item
        if text_parts:
            full_text = "\n".join(text_parts).strip()
            try:
                parsed = json.loads(full_text)
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                logger.debug("Failed to decode JSON from MCP content block text.")
        return {}

    if isinstance(result, str):
        try:
            parsed = json.loads(result)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, TypeError):
            logger.debug("Failed to decode JSON from MCP tool string result.")

    return {}


class MCPClientAdapter:
    """Client adapter encapsulating communication with the FastMCP microservice."""

    def __init__(self, mcp_url: str | None = None):
        self.mcp_url = mcp_url or settings.fastmcp_url
        self._client: MultiServerMCPClient | None = None

    def get_client(self) -> MultiServerMCPClient:
        """Initializes and returns the MultiServerMCPClient instance."""
        if self._client is None:
            # Configure connection using streamable_http transport
            self._client = MultiServerMCPClient(
                connections={
                    "awb_tools": {
                        "transport": "streamable_http",
                        "url": self.mcp_url,
                    }
                }
            )
        return self._client

    async def get_tools(self) -> list[Any]:
        """Retrieves LangChain-compatible tools from the MCP server."""
        client = self.get_client()
        return await client.get_tools()

    async def classify_document_pages(self, document_path: str) -> dict[str, Any]:
        """Invokes the classify_document_pages tool on the MCP server, with fallback."""
        try:
            client = self.get_client()
            tools = {tool.name: tool for tool in await client.get_tools()}
            if "classify_document_pages" in tools:
                raw_result = await tools["classify_document_pages"].ainvoke(
                    {"document_path": str(document_path)}
                )
                return _normalize_tool_result(raw_result)
        except Exception as exc:
            logger.debug(
                f"MCP microservice connection failed ({exc}). Using direct tool invocation."
            )

        from src.server.tools.classifier import (
            classify_document_pages as direct_classify,
        )

        return await direct_classify(str(document_path))

    async def validate_awb_section(
        self, section_name: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Invokes the validate_awb_section tool on the MCP server, with fallback."""
        try:
            client = self.get_client()
            tools = {tool.name: tool for tool in await client.get_tools()}
            if "validate_awb_section" in tools:
                raw_result = await tools["validate_awb_section"].ainvoke(
                    {"section_name": section_name, "data": data}
                )
                return _normalize_tool_result(raw_result)
        except Exception as exc:
            logger.debug(
                f"MCP microservice connection failed ({exc}). Using direct tool invocation."
            )

        from src.server.tools.validator import validate_awb_section as direct_validate

        return await direct_validate(section_name, data)
