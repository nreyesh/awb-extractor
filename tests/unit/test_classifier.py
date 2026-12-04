"""Unit tests for YOLO layout detector, inference normalization, and fallback behavior."""

from pathlib import Path
from unittest.mock import patch

import pytest

from src.models.enums import SectionName
from src.server.tools.classifier import LayoutDetector, classify_document_pages
from src.services.pdf_renderer import PDFRenderer


def test_yolo_model_loader():
    """Verifies that the YOLO model loads successfully from modelRecorte.pt."""
    model = LayoutDetector.get_model()
    assert model is not None
    expected_classes = {"cargo", "charge", "info", "issuer", "routing", "signature"}
    model_classes = {name.lower() for name in model.names.values()}
    assert expected_classes.issubset(model_classes)


def test_yolo_inference_on_sample_awb_page():
    """Verifies YOLO detection on rendered Page 1 of the sample AWB PDF."""
    pdf_path = Path("sample_data/sample_awb_001-12345675.pdf")
    if not pdf_path.exists():
        pytest.skip("sample_data/sample_awb_001-12345675.pdf not found")

    renderer = PDFRenderer()
    rendered = renderer.render_document(pdf_path)
    page_1_img = rendered[0]

    sections = LayoutDetector.detect_sections_with_yolo(page_1_img)
    assert len(sections) == 6

    section_names = {s["section_name"] for s in sections}
    assert section_names == {
        SectionName.INFO.value,
        SectionName.ISSUER.value,
        SectionName.ROUTING.value,
        SectionName.CARGO.value,
        SectionName.CHARGE.value,
        SectionName.SIGNATURE.value,
    }

    for s in sections:
        assert s["confidence"] >= 0.85
        bbox = s["bbox"]
        assert len(bbox) == 4
        x_min, y_min, x_max, y_max = bbox
        assert 0.0 <= x_min < x_max <= 1.0
        assert 0.0 <= y_min < y_max <= 1.0


@pytest.mark.asyncio
async def test_classify_document_pages_real_sample_pdf():
    """Tests end-to-end classify_document_pages on sample_data/sample_awb_001-12345675.pdf."""
    pdf_path = "sample_data/sample_awb_001-12345675.pdf"
    if not Path(pdf_path).exists():
        pytest.skip(f"{pdf_path} not found")

    result = await classify_document_pages(pdf_path)
    assert result["document_name"] == "sample_awb_001-12345675.pdf"
    assert result["total_pages"] == 9
    assert result["has_awb"] is True

    pages = result["pages"]
    assert len(pages) == 9

    # Page 1 and Page 4 are AWBs
    assert pages[0]["is_awb"] is True
    assert pages[0]["detected_sections_count"] >= 5

    assert pages[3]["is_awb"] is True
    assert pages[3]["detected_sections_count"] >= 5

    # Other pages (invoices, receipts) are not AWBs
    assert pages[1]["is_awb"] is False
    assert pages[4]["is_awb"] is False


def test_detect_sections_with_yolo_when_model_is_none():
    """Verifies that when YOLO model fails to load, detect_sections_with_yolo returns empty list without mock fallback."""
    with patch.object(LayoutDetector, "get_model", return_value=None):
        sections = LayoutDetector.detect_sections_with_yolo(
            image_path="dummy.png",
            page_number=1,
            document_name="real_document.pdf",
        )
        assert sections == []


def test_detect_sections_with_yolo_runs_without_keyword_bypasses():
    """Verifies that document names containing 'synthetic' or 'borderline' are not bypassed and invoke YOLO."""
    pdf_path = Path("sample_data/sample_awb_001-12345675.pdf")
    if not pdf_path.exists():
        pytest.skip("sample_data/sample_awb_001-12345675.pdf not found")

    renderer = PDFRenderer()
    rendered = renderer.render_document(pdf_path)
    page_1_img = rendered[0]

    # Even if document_name contains synthetic or borderline keywords, real YOLO inference is run
    sections = LayoutDetector.detect_sections_with_yolo(
        image_path=page_1_img,
        page_number=1,
        document_name="synthetic_borderline_test.pdf",
    )
    assert len(sections) == 6


def test_detect_sections_with_yolo_calls_get_model_once():
    """Verifies that LayoutDetector.detect_sections_with_yolo invokes get_model exactly once."""
    with patch.object(LayoutDetector, "get_model", return_value=None) as mock_get_model:
        LayoutDetector.detect_sections_with_yolo("dummy.png")
        assert mock_get_model.call_count == 1
