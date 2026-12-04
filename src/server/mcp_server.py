"""FastMCP Server Microservice providing layout classification and IATA validation tools."""

import logging
from typing import Any

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.config.settings import settings
from src.server.tools.classifier import (
    classify_document_pages as _classify_document_pages,
)
from src.server.tools.validator import validate_awb_section as _validate_awb_section

logger = logging.getLogger("mcp_server")
logging.basicConfig(
    level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s"
)

# Instantiate FastMCP server
mcp = FastMCP("AWB-Tools")


@mcp.custom_route("/health", methods=["GET"])
async def mcp_health_check(request: Request) -> JSONResponse:
    """Lightweight operational health endpoint returning HTTP 200."""
    return JSONResponse({"status": "ok"})


@mcp.tool(
    name="classify_document_pages",
    description="Renders pages of a document and detects layout sections to classify each page as an AWB (>= 5 sections with >= 0.85 confidence)",
)
async def classify_document_pages(document_path: str) -> dict[str, Any]:
    """Renders document pages and classifies each page as an AWB."""
    return await _classify_document_pages(document_path)


@mcp.tool(
    name="validate_awb_section",
    description="Validates an extracted section dictionary against strict Pydantic schemas enforcing IATA rules",
)
async def validate_awb_section(
    section_name: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Validates an extracted section dictionary against strict Pydantic models."""
    return await _validate_awb_section(section_name, data)


def run_server() -> None:
    """Launches the FastMCP microservice on the configured host and port."""
    logger.info(
        f"Starting FastMCP microservice on http://{settings.FASTMCP_HOST}:{settings.FASTMCP_PORT}/mcp "
        f"using transport: {settings.FASTMCP_TRANSPORT}"
    )
    mcp.run(
        transport=settings.FASTMCP_TRANSPORT,
        host=settings.FASTMCP_HOST,
        port=settings.FASTMCP_PORT,
    )


if __name__ == "__main__":
    run_server()
