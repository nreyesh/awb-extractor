"""Pydantic domain models for Air Waybills and extracted section data."""

from typing import Any

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from src.models.enums import ValidationStatus, WaybillType
from src.models.validation import ValidationIssue, validate_iata_awb_number


class InfoSection(BaseModel):
    """Pydantic model representing the mandatory 'info' section of an Air Waybill with discrete address fields."""

    airline_prefix: str = Field(
        ...,
        pattern=r"^\d{3}$",
        description="3-digit IATA airline prefix (e.g. '001', '020')",
    )
    awb_number: str = Field(
        ...,
        description="8-digit serial number satisfying IATA Modulo-7 check digit",
    )
    shipper_name: str = Field(
        ...,
        description="Shipping company or individual name. Non-empty string.",
    )
    shipper_address: str = Field(
        ...,
        description="Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string.",
    )
    shipper_city: str | None = Field(
        default=None,
        description="City or municipality name. Stripped string or None.",
    )
    shipper_state_province: str | None = Field(
        default=None,
        description="State, province, or region. Stripped string or None.",
    )
    shipper_postal_code: str | None = Field(
        default=None,
        description="Postal or ZIP code. Stripped string or None.",
    )
    shipper_country: str = Field(
        ...,
        description="Country name or standard 2-letter ISO code (US, BR, etc.). Non-empty string.",
    )
    consignee_name: str = Field(
        ...,
        description="Receiving company or individual name. Non-empty string.",
    )
    consignee_address: str = Field(
        ...,
        description="Street-level physical address only (street name, building, suite, unit). Must be free of city, state, postal code, country, phone, and tax IDs. Non-empty string.",
    )
    consignee_city: str | None = Field(
        default=None,
        description="City or municipality name. Stripped string or None.",
    )
    consignee_state_province: str | None = Field(
        default=None,
        description="State, province, or region. Stripped string or None.",
    )
    consignee_postal_code: str | None = Field(
        default=None,
        description="Postal or ZIP code. Stripped string or None.",
    )
    consignee_country: str = Field(
        ...,
        description="Country name or standard 2-letter ISO code (US, BR, etc.). Non-empty string.",
    )
    issuing_agent_name: str = Field(
        ...,
        description="Issuing cargo agent name. Non-empty string.",
    )
    issuing_agent_city: str = Field(
        ...,
        description="Issuing cargo agent city. Non-empty string.",
    )

    @field_validator(
        "shipper_name",
        "shipper_address",
        "shipper_country",
        "consignee_name",
        "consignee_address",
        "consignee_country",
        "issuing_agent_name",
        "issuing_agent_city",
        mode="after",
    )
    @classmethod
    def validate_non_empty_string(cls, v: str, info: ValidationInfo) -> str:
        """Enforces that mandatory string fields are non-empty and not only whitespace."""
        if not v or not v.strip():
            raise ValueError(
                f"Field '{info.field_name}' cannot be empty or whitespace."
            )
        return v.strip()

    @field_validator(
        "shipper_city",
        "shipper_state_province",
        "shipper_postal_code",
        "consignee_city",
        "consignee_state_province",
        "consignee_postal_code",
        mode="before",
    )
    @classmethod
    def normalize_optional_string(cls, v: Any) -> str | None:
        """Normalizes optional string fields: empty or whitespace becomes None, else stripped string."""
        if v is None:
            return None
        s = str(v).strip()
        return s if s else None

    @field_validator("awb_number", mode="after")
    @classmethod
    def validate_awb_serial_check_digit(cls, v: str) -> str:
        """Enforces IATA Modulo-7 check-digit validation."""
        is_valid, error_msg = validate_iata_awb_number(v)
        if not is_valid:
            raise ValueError(error_msg or f"Invalid AWB number: '{v}'")
        return v.replace("-", "").replace(" ", "").strip()


class AirWaybillRecord(BaseModel):
    """Domain model representing a single transcribed Air Waybill record."""

    waybill_id: str = Field(
        ...,
        description="Unique identifier for the waybill record (e.g. 'AWB-001-12345675')",
    )
    waybill_type: WaybillType = Field(
        default=WaybillType.MAWB,
        description="Classification of the air waybill (MAWB or HAWB)",
    )
    source_page_number: int = Field(
        ...,
        ge=1,
        description="1-based page number in the source document",
    )
    validation_status: ValidationStatus = Field(
        default=ValidationStatus.VALID,
        description="Validation status (valid, auto_corrected, user_injected, incomplete)",
    )
    info_section: InfoSection = Field(
        ...,
        description="Transcribed core identification and party details",
    )
    validation_issues: list[ValidationIssue] = Field(
        default_factory=list,
        description="History of validation discrepancies and resolutions",
    )
