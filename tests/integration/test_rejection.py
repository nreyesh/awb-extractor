"""Integration tests for non-AWB document rejection and borderline confidence warnings."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from src.graph.state import GraphState
from src.graph.workflow import create_awb_graph
from src.server.tools.classifier import classify_document_pages

BORDERLINE_SECTIONS = [
    {
        "section_name": "info",
        "bbox": [0.05, 0.02, 0.95, 0.32],
        "confidence": 0.88,
    },
    {
        "section_name": "issuer",
        "bbox": [0.05, 0.02, 0.95, 0.15],
        "confidence": 0.86,
    },
    {
        "section_name": "routing",
        "bbox": [0.05, 0.30, 0.95, 0.48],
        "confidence": 0.87,
    },
]


@pytest.fixture
def borderline_awb_pdf(tmp_path: Path) -> Path:
    """Generates a synthetic document simulating borderline layout detection (3 sections)."""
    borderline_img_path = tmp_path / "borderline_sample.png"
    img = Image.new("RGB", (800, 1100), color="white")
    img.save(borderline_img_path)

    pdf_path = tmp_path / "borderline_sample.pdf"
    img.save(pdf_path, "PDF")
    return pdf_path


@pytest.mark.asyncio
async def test_rejection_of_non_awb_document(
    synthetic_invoice_image: Path, tmp_path: Path
):
    """
    Verifies that a commercial invoice is rejected during triage without creating output JSON.
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = create_awb_graph()

    initial_state: GraphState = {
        "document_path": str(synthetic_invoice_image),
        "document_name": synthetic_invoice_image.name,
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

    final_state = await graph.ainvoke(initial_state)

    assert final_state["status"] == "rejected"
    assert len(final_state["active_awb_pages"]) == 0
    assert final_state["output_file_path"] is None

    # Verify no output JSON files were written to output_dir
    json_files = list(output_dir.glob("*.json"))
    assert len(json_files) == 0


@pytest.mark.asyncio
async def test_borderline_layout_warning_in_classification(borderline_awb_pdf: Path):
    """
    Verifies classify_document_pages attaches borderline_notice for 3-4 sections.
    """
    with patch(
        "src.server.tools.classifier.LayoutDetector.detect_sections_with_yolo",
        return_value=BORDERLINE_SECTIONS,
    ):
        result = await classify_document_pages(str(borderline_awb_pdf))

    assert result["has_awb"] is False
    assert len(result["pages"]) >= 1

    page = result["pages"][0]
    assert page["is_awb"] is False
    assert page["detected_sections_count"] in (3, 4)
    assert page["borderline_notice"] is not None
    assert "Borderline layout confidence" in page["borderline_notice"]
