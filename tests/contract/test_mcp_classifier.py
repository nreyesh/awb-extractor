"""Contract tests for FastMCP classify_document_pages tool."""

from pathlib import Path

import pytest

from src.server.tools.classifier import classify_document_pages


@pytest.mark.asyncio
async def test_classify_document_pages_contract_with_awb():
    """Verifies classify_document_pages contract adheres to schema for an AWB document."""
    sample_pdf = Path("sample_data/sample_awb_001-23456786.pdf")
    if not sample_pdf.exists():
        pytest.skip(f"{sample_pdf} not found")

    result = await classify_document_pages(str(sample_pdf))

    # Verify top-level structure per contracts/fastmcp-tools.json
    assert isinstance(result, dict)
    assert "document_name" in result
    assert result["document_name"] == sample_pdf.name
    assert "total_pages" in result
    assert result["total_pages"] >= 1
    assert "has_awb" in result
    assert result["has_awb"] is True
    assert "pages" in result
    assert isinstance(result["pages"], list)
    assert len(result["pages"]) == result["total_pages"]

    # Verify page-level structure
    page = result["pages"][0]
    assert page["page_number"] == 1
    assert page["is_awb"] is True
    assert page["detected_sections_count"] >= 5
    assert "sections" in page
    assert isinstance(page["sections"], list)

    # Verify section-level bounding boxes
    for section in page["sections"]:
        assert "section_name" in section
        assert section["section_name"] in [
            "info",
            "issuer",
            "routing",
            "cargo",
            "charge",
            "signature",
        ]
        assert "bbox" in section
        assert len(section["bbox"]) == 4
        # Normalized coordinates [x_min, y_min, x_max, y_max] between 0.0 and 1.0
        assert all(0.0 <= coord <= 1.0 for coord in section["bbox"])
        assert section["bbox"][0] <= section["bbox"][2]
        assert section["bbox"][1] <= section["bbox"][3]
        assert "confidence" in section
        assert 0.0 <= section["confidence"] <= 1.0


@pytest.mark.asyncio
async def test_classify_document_pages_contract_with_non_awb(
    synthetic_invoice_image: Path,
):
    """Verifies classify_document_pages returns has_awb=False for a non-AWB document."""
    result = await classify_document_pages(str(synthetic_invoice_image))

    assert isinstance(result, dict)
    assert result["has_awb"] is False
    assert result["total_pages"] == 1
    page = result["pages"][0]
    assert page["is_awb"] is False
    assert page["detected_sections_count"] < 5
