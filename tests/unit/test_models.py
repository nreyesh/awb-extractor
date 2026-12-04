"""Unit tests for Pydantic domain models."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.models.document import (
    DocumentShipmentRecord,
    LayoutSectionBoundingBox,
    PageClassificationResult,
)
from src.models.enums import SectionName, TriageOutcome, ValidationStatus, WaybillType
from src.models.waybill import AirWaybillRecord, InfoSection


def test_layout_section_bounding_box_valid():
    """Tests valid creation of LayoutSectionBoundingBox."""
    bbox = LayoutSectionBoundingBox(
        section_name=SectionName.INFO,
        bbox=[0.05, 0.02, 0.95, 0.32],
        confidence=0.97,
    )
    assert bbox.section_name == SectionName.INFO
    assert bbox.bbox == [0.05, 0.02, 0.95, 0.32]
    assert bbox.confidence == 0.97


def test_layout_section_bounding_box_invalid():
    """Tests that out-of-range bounding box or confidence raises ValidationError."""
    with pytest.raises(ValidationError):
        LayoutSectionBoundingBox(
            section_name=SectionName.INFO,
            bbox=[0.0, 0.0, 1.5, 0.5],  # > 1.0
            confidence=0.95,
        )

    with pytest.raises(ValidationError):
        LayoutSectionBoundingBox(
            section_name=SectionName.INFO,
            bbox=[0.1, 0.1, 0.5, 0.5],
            confidence=1.5,  # > 1.0
        )


def test_page_classification_result():
    """Tests PageClassificationResult structure and properties."""
    sections = [
        LayoutSectionBoundingBox(
            section_name=SectionName.INFO, bbox=[0.0, 0.0, 1.0, 0.3], confidence=0.95
        ),
        LayoutSectionBoundingBox(
            section_name=SectionName.ISSUER, bbox=[0.0, 0.3, 1.0, 0.4], confidence=0.90
        ),
        LayoutSectionBoundingBox(
            section_name=SectionName.ROUTING, bbox=[0.0, 0.4, 1.0, 0.5], confidence=0.92
        ),
        LayoutSectionBoundingBox(
            section_name=SectionName.CARGO, bbox=[0.0, 0.5, 1.0, 0.7], confidence=0.88
        ),
        LayoutSectionBoundingBox(
            section_name=SectionName.CHARGE, bbox=[0.0, 0.7, 1.0, 0.9], confidence=0.86
        ),
    ]
    page = PageClassificationResult(
        page_number=1,
        is_awb=True,
        detected_sections_count=5,
        sections=sections,
    )
    assert page.is_awb is True
    assert page.detected_sections_count == 5
    assert page.borderline_notice is None


def test_info_section_valid(valid_info_dict: dict):
    """Tests InfoSection model parses valid dictionary correctly with discrete address fields."""
    info = InfoSection(**valid_info_dict)
    assert info.airline_prefix == "001"
    assert info.awb_number == "12345675"
    assert info.shipper_name == "ACME LOGISTICS CORP"
    assert info.shipper_address == "123 AIRPORT BLVD"
    assert info.shipper_city == "MIAMI"
    assert info.shipper_state_province == "FL"
    assert info.shipper_postal_code == "33101"
    assert info.shipper_country == "US"
    assert info.consignee_name == "GLOBAL FREIGHT SERVICES"
    assert info.consignee_address == "456 IMPORT ROAD"
    assert info.consignee_city == "LONDON"
    assert info.consignee_state_province is None
    assert info.consignee_postal_code == "EC1A 1BB"
    assert info.consignee_country == "GB"


def test_info_section_missing_mandatory_country(valid_info_dict: dict):
    """Tests InfoSection rejects missing shipper or consignee country."""
    invalid_shipper = valid_info_dict.copy()
    del invalid_shipper["shipper_country"]
    with pytest.raises(ValidationError):
        InfoSection(**invalid_shipper)

    invalid_consignee = valid_info_dict.copy()
    del invalid_consignee["consignee_country"]
    with pytest.raises(ValidationError):
        InfoSection(**invalid_consignee)


def test_info_section_optional_fields_none_or_omitted(valid_info_dict: dict):
    """Tests InfoSection permits optional fields to be omitted or set to None/empty."""
    minimal = valid_info_dict.copy()
    minimal["shipper_city"] = None
    minimal["shipper_state_province"] = None
    minimal["shipper_postal_code"] = None
    minimal["consignee_city"] = ""
    minimal["consignee_postal_code"] = "   "

    info = InfoSection(**minimal)
    assert info.shipper_city is None
    assert info.shipper_state_province is None
    assert info.shipper_postal_code is None
    assert info.consignee_city is None
    assert info.consignee_postal_code is None
    assert info.shipper_country == "US"
    assert info.consignee_country == "GB"


def test_info_section_invalid_prefix(valid_info_dict: dict):
    """Tests InfoSection rejects invalid airline prefix."""
    invalid = valid_info_dict.copy()
    invalid["airline_prefix"] = "12"  # Must be 3 digits
    with pytest.raises(ValidationError):
        InfoSection(**invalid)


def test_info_section_invalid_awb_check_digit(valid_info_dict: dict):
    """Tests InfoSection validates IATA Modulo-7 check digit."""
    invalid = valid_info_dict.copy()
    invalid["awb_number"] = "12345674"  # Expected check digit 5
    with pytest.raises(ValidationError):
        InfoSection(**invalid)


def test_info_section_empty_mandatory_field(valid_info_dict: dict):
    """Tests InfoSection rejects empty or whitespace-only mandatory fields."""
    for field in [
        "shipper_name",
        "shipper_address",
        "shipper_country",
        "consignee_name",
        "consignee_address",
        "consignee_country",
        "issuing_agent_name",
        "issuing_agent_city",
    ]:
        invalid = valid_info_dict.copy()
        invalid[field] = "   "
        with pytest.raises(ValidationError, match=field):
            InfoSection(**invalid)


def test_info_section_cleansed_street_address(valid_info_dict: dict):
    """Tests InfoSection with cleansed street address (excluding phone and tax tags)."""
    cleansed = valid_info_dict.copy()
    cleansed["shipper_address"] = "742 EXAMPLE CARGO PLAZA"
    cleansed["shipper_city"] = "SPRINGFIELD"
    cleansed["shipper_state_province"] = "TX"
    cleansed["shipper_postal_code"] = "77001"
    cleansed["shipper_country"] = "US"
    cleansed["consignee_address"] = "Av. Exemplo 500, Bloco B, 3 Andar"
    cleansed["consignee_city"] = "Sampleville"
    cleansed["consignee_state_province"] = "SP"
    cleansed["consignee_postal_code"] = "01000-000"
    cleansed["consignee_country"] = "BR"

    info = InfoSection(**cleansed)
    assert info.shipper_address == "742 EXAMPLE CARGO PLAZA"
    assert "EIN" not in info.shipper_address
    assert "TE +" not in info.shipper_address
    assert info.consignee_address == "Av. Exemplo 500, Bloco B, 3 Andar"
    assert "CNPJ" not in info.consignee_address


def test_air_waybill_record(valid_info_dict: dict):
    """Tests AirWaybillRecord model defaults and serialization."""
    info = InfoSection(**valid_info_dict)
    record = AirWaybillRecord(
        waybill_id="AWB-001-12345675",
        waybill_type=WaybillType.MAWB,
        source_page_number=1,
        validation_status=ValidationStatus.VALID,
        info_section=info,
    )
    assert record.waybill_type == WaybillType.MAWB
    assert record.validation_status == ValidationStatus.VALID
    assert len(record.validation_issues) == 0

    data = record.model_dump()
    assert data["waybill_id"] == "AWB-001-12345675"
    assert data["info_section"]["airline_prefix"] == "001"


def test_document_shipment_record(valid_info_dict: dict):
    """Tests DocumentShipmentRecord conforms to contracts/output-schema.json."""
    info = InfoSection(**valid_info_dict)
    record = AirWaybillRecord(
        waybill_id="AWB-001-12345675",
        waybill_type=WaybillType.MAWB,
        source_page_number=1,
        validation_status=ValidationStatus.VALID,
        info_section=info,
    )
    shipment = DocumentShipmentRecord(
        document_name="test_doc.pdf",
        total_pages=1,
        triage_outcome=TriageOutcome.MAWB_ONLY,
        processed_at=datetime.now(UTC),
        master_waybills=[record],
        metadata={"model": "gemini-flash-lite"},
    )
    assert shipment.total_pages == 1
    assert shipment.triage_outcome == TriageOutcome.MAWB_ONLY
    assert len(shipment.master_waybills) == 1

    json_str = shipment.model_dump_json()
    assert "test_doc.pdf" in json_str
    assert "001-12345675" in json_str
