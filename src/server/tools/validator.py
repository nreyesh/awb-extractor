"""FastMCP tool for validating AWB sections against Pydantic domain models."""

import logging
from typing import Any

from pydantic import ValidationError

from src.models.waybill import InfoSection

logger = logging.getLogger("validator_tool")


async def validate_awb_section(
    section_name: str, data: dict[str, Any]
) -> dict[str, Any]:
    """
    Validates extracted waybill section data against strict Pydantic domain models.

    Args:
        section_name: Target section name (e.g. 'info').
        data: Dictionary of extracted section fields.

    Returns:
        Dictionary conforming to FastMCP validate_awb_section contract:
        - is_valid: bool
        - errors: List of {field, message} dictionaries
        - validated_data: Validated dictionary if valid, else None
    """
    logger.info(f"Validating section '{section_name}' with {len(data)} fields")

    if section_name.lower() != "info":
        return {
            "is_valid": False,
            "errors": [
                {
                    "field": "section_name",
                    "message": f"Section '{section_name}' is not supported in Phase 1. Only 'info' is supported.",
                }
            ],
            "validated_data": None,
        }

    try:
        validated_model = InfoSection(**data)
        return {
            "is_valid": True,
            "errors": [],
            "validated_data": validated_model.model_dump(),
        }
    except ValidationError as exc:
        errors: list[dict[str, str]] = []
        for err in exc.errors():
            field_name = ".".join(str(loc) for loc in err.get("loc", [])) or "unknown"
            errors.append(
                {
                    "field": field_name,
                    "message": err.get("msg", "Validation error"),
                }
            )
        return {
            "is_valid": False,
            "errors": errors,
            "validated_data": None,
        }
