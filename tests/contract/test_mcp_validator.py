"""Contract tests for FastMCP validate_awb_section tool."""

import pytest

from src.server.tools.validator import validate_awb_section


@pytest.mark.asyncio
async def test_validate_awb_section_valid_info(valid_info_dict: dict):
    """Verifies validate_awb_section returns is_valid=True for valid info section with discrete address fields."""
    result = await validate_awb_section("info", valid_info_dict)

    assert isinstance(result, dict)
    assert result["is_valid"] is True
    assert result["errors"] == []
    assert result["validated_data"] is not None
    assert (
        result["validated_data"]["airline_prefix"] == valid_info_dict["airline_prefix"]
    )
    assert result["validated_data"]["awb_number"] == valid_info_dict["awb_number"]
    assert (
        result["validated_data"]["shipper_address"]
        == valid_info_dict["shipper_address"]
    )
    assert (
        result["validated_data"]["shipper_country"]
        == valid_info_dict["shipper_country"]
    )
    assert (
        result["validated_data"]["consignee_country"]
        == valid_info_dict["consignee_country"]
    )


@pytest.mark.asyncio
async def test_validate_awb_section_missing_mandatory_country(valid_info_dict: dict):
    """Verifies validate_awb_section flags missing shipper_country."""
    invalid_data = valid_info_dict.copy()
    del invalid_data["shipper_country"]

    result = await validate_awb_section("info", invalid_data)

    assert result["is_valid"] is False
    assert any("shipper_country" in err["field"] for err in result["errors"])


@pytest.mark.asyncio
async def test_validate_awb_section_omitted_optional_fields(valid_info_dict: dict):
    """Verifies validate_awb_section accepts payload lacking optional city/state/postal fields."""
    minimal_data = valid_info_dict.copy()
    del minimal_data["shipper_city"]
    del minimal_data["shipper_state_province"]
    del minimal_data["shipper_postal_code"]

    result = await validate_awb_section("info", minimal_data)

    assert result["is_valid"] is True
    assert result["validated_data"]["shipper_city"] is None


@pytest.mark.asyncio
async def test_validate_awb_section_check_digit_failure(valid_info_dict: dict):
    """Verifies validate_awb_section rejects check-digit mismatch."""
    invalid_data = valid_info_dict.copy()
    invalid_data["awb_number"] = "12345674"  # 1234567 % 7 is 5, not 4

    result = await validate_awb_section("info", invalid_data)

    assert result["is_valid"] is False
    assert len(result["errors"]) >= 1
    assert any(
        "check digit" in err["message"].lower() or "awb_number" in err["field"]
        for err in result["errors"]
    )
    assert result["validated_data"] is None


@pytest.mark.asyncio
async def test_validate_awb_section_missing_mandatory_field(valid_info_dict: dict):
    """Verifies validate_awb_section flags missing mandatory fields."""
    invalid_data = valid_info_dict.copy()
    del invalid_data["consignee_name"]

    result = await validate_awb_section("info", invalid_data)

    assert result["is_valid"] is False
    assert len(result["errors"]) >= 1
    assert any(err["field"] == "consignee_name" for err in result["errors"])


@pytest.mark.asyncio
async def test_validate_awb_section_invalid_prefix(valid_info_dict: dict):
    """Verifies validate_awb_section flags airline_prefix not matching 3 digits."""
    invalid_data = valid_info_dict.copy()
    invalid_data["airline_prefix"] = "01"  # Needs 3 digits

    result = await validate_awb_section("info", invalid_data)

    assert result["is_valid"] is False
    assert any(err["field"] == "airline_prefix" for err in result["errors"])
