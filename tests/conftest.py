"""Shared pytest fixtures, synthetic documents, and test doubles."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw


@pytest.fixture
def test_temp_dir(tmp_path: Path) -> Path:
    """Provides an isolated temporary directory for test outputs."""
    temp_dir = tmp_path / "test_scratch"
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


@pytest.fixture
def synthetic_awb_image(tmp_path: Path) -> Path:
    """Generates a synthetic 800x1100 Air Waybill image with visual section blocks."""
    img_path = tmp_path / "synthetic_awb.png"
    img = Image.new("RGB", (800, 1100), color="white")
    draw = ImageDraw.Draw(img)

    # Header / Info section box (top 30%)
    draw.rectangle([40, 30, 760, 320], outline="black", width=2)
    draw.text((60, 50), "001-12345675", fill="black")
    draw.text((60, 80), "SHIPPER: ACME LOGISTICS CORP", fill="black")
    draw.text((60, 110), "123 AIRPORT BLVD, MIAMI, FL", fill="black")
    draw.text((60, 150), "CONSIGNEE: GLOBAL FREIGHT SERVICES", fill="black")
    draw.text((60, 180), "456 IMPORT ROAD, LONDON, UK", fill="black")
    draw.text((60, 220), "AGENT: SPEEDY AIR CARGO AGENT - MIAMI", fill="black")

    # Routing section box
    draw.rectangle([40, 340, 760, 500], outline="black", width=2)
    draw.text((60, 360), "ORIGIN: MIA -> DESTINATION: LHR", fill="black")

    # Cargo section box
    draw.rectangle([40, 520, 760, 700], outline="black", width=2)
    draw.text(
        (60, 540), "PIECES: 10 | GROSS WT: 250.0 KG | CHG WT: 250.0 KG", fill="black"
    )

    # Charges section box
    draw.rectangle([40, 720, 760, 900], outline="black", width=2)
    draw.text((60, 740), "TOTAL FREIGHT CHARGE: USD 1,250.00 PP", fill="black")

    # Signature box
    draw.rectangle([40, 920, 760, 1050], outline="black", width=2)
    draw.text((60, 940), "EXECUTED AT MIAMI ON 2026-09-22", fill="black")

    img.save(img_path)
    return img_path


@pytest.fixture
def synthetic_invoice_image(tmp_path: Path) -> Path:
    """Generates a synthetic commercial invoice image with no AWB layout structure."""
    img_path = tmp_path / "synthetic_invoice.png"
    img = Image.new("RGB", (800, 1100), color="white")
    draw = ImageDraw.Draw(img)

    draw.text((60, 60), "COMMERCIAL INVOICE #98765", fill="black")
    draw.text((60, 100), "SOLD TO: John Doe", fill="black")
    draw.text((60, 140), "Item: Widget A - Qty: 2 - Price: $20.00", fill="black")
    draw.text((60, 180), "TOTAL AMOUNT DUE: $40.00", fill="black")

    img.save(img_path)
    return img_path


@pytest.fixture
def synthetic_awb_pdf(synthetic_awb_image: Path, tmp_path: Path) -> Path:
    """Generates a 1-page PDF containing the synthetic AWB image."""
    pdf_path = tmp_path / "synthetic_awb.pdf"
    img = Image.open(synthetic_awb_image)
    img.save(pdf_path, "PDF", resolution=100.0)
    return pdf_path


@pytest.fixture
def valid_info_dict() -> dict:
    """Provides a valid InfoSection dictionary adhering to all IATA rules and discrete address fields."""
    return {
        "airline_prefix": "001",
        "awb_number": "12345675",  # 1234567 % 7 == 5
        "shipper_name": "ACME LOGISTICS CORP",
        "shipper_address": "123 AIRPORT BLVD",
        "shipper_city": "MIAMI",
        "shipper_state_province": "FL",
        "shipper_postal_code": "33101",
        "shipper_country": "US",
        "consignee_name": "GLOBAL FREIGHT SERVICES",
        "consignee_address": "456 IMPORT ROAD",
        "consignee_city": "LONDON",
        "consignee_state_province": None,
        "consignee_postal_code": "EC1A 1BB",
        "consignee_country": "GB",
        "issuing_agent_name": "SPEEDY AIR CARGO AGENT",
        "issuing_agent_city": "MIAMI",
    }


@pytest.fixture(autouse=True)
def mock_yolo_for_synthetic_awb(monkeypatch):
    """Ensure synthetic_awb test documents pass layout detection in integration tests."""
    from src.server.tools.classifier import LayoutDetector

    orig_detect = LayoutDetector.detect_sections_with_yolo

    def patched_detect(image_path, *args, **kwargs):
        path_str = str(image_path).lower()
        if (
            ("synthetic_awb" in path_str or "synthetic" in path_str)
            and "invoice" not in path_str
            and "borderline" not in path_str
        ):
            return [
                {
                    "section_name": "info",
                    "bbox": [0.05, 0.02, 0.95, 0.32],
                    "confidence": 0.95,
                },
                {
                    "section_name": "issuer",
                    "bbox": [0.05, 0.02, 0.95, 0.15],
                    "confidence": 0.95,
                },
                {
                    "section_name": "routing",
                    "bbox": [0.05, 0.30, 0.95, 0.48],
                    "confidence": 0.95,
                },
                {
                    "section_name": "cargo",
                    "bbox": [0.05, 0.48, 0.95, 0.65],
                    "confidence": 0.95,
                },
                {
                    "section_name": "charge",
                    "bbox": [0.05, 0.65, 0.95, 0.82],
                    "confidence": 0.95,
                },
                {
                    "section_name": "signature",
                    "bbox": [0.05, 0.82, 0.95, 0.98],
                    "confidence": 0.95,
                },
            ]
        return orig_detect(image_path, *args, **kwargs)

    monkeypatch.setattr(
        LayoutDetector, "detect_sections_with_yolo", staticmethod(patched_detect)
    )


@pytest.fixture(autouse=True)
def isolate_mcp_microservice(monkeypatch, request):
    """Prevent tests from connecting to an active microservice running outside pytest."""
    if "test_mcp_client" in request.module.__name__:
        return
    from src.server.tools.classifier import classify_document_pages as direct_classify
    from src.server.tools.validator import validate_awb_section as direct_validate
    from src.services.mcp_client import MCPClientAdapter

    monkeypatch.setattr(
        MCPClientAdapter, "classify_document_pages", staticmethod(direct_classify)
    )
    monkeypatch.setattr(
        MCPClientAdapter, "validate_awb_section", staticmethod(direct_validate)
    )
