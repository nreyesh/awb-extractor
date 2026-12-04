"""IATA validation logic, check-digit algorithms, and error models."""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    """Represents a validation failure or discrepancy during extraction."""

    field_name: str
    attempted_value: str | None = None
    error_message: str
    resolution: str = Field(
        default="unresolved",
        description="Resolution status: 'auto_corrected', 'user_injected', or 'unresolved'",
    )


def format_validation_error_context(
    issues: Sequence[ValidationIssue | dict[str, Any]],
) -> str:
    """
    Formats a list of ValidationIssue objects or dicts into a concise, actionable error string
    suitable for LLM self-correction prompts.
    """
    if not issues:
        return ""

    formatted_lines: list[str] = []
    for item in issues:
        if isinstance(item, dict):
            field = item.get("field_name", "unknown")
            val = item.get("attempted_value")
            msg = item.get("error_message", "Invalid value")
        else:
            field = item.field_name
            val = item.attempted_value
            msg = item.error_message

        val_str = f"'{val}'" if val is not None else "<missing>"
        formatted_lines.append(
            f"- Field '{field}': attempted value {val_str}. Error: {msg}"
        )

    return "\n".join(formatted_lines)


def validate_iata_awb_number(serial_number: str) -> tuple[bool, str | None]:
    """
    Validates an 8-digit AWB serial number against the IATA Modulo-7 check-digit algorithm.

    Rule: The first 7 digits form an integer whose remainder when divided by 7
    must equal the 8th digit.
    """
    # Sanitize whitespace and hyphens
    cleaned = serial_number.replace("-", "").replace(" ", "").strip()

    if len(cleaned) != 8 or not cleaned.isdigit():
        return (
            False,
            f"AWB serial number '{serial_number}' must be exactly 8 numeric digits.",
        )

    base_number = int(cleaned[:7])
    expected_check_digit = base_number % 7
    actual_check_digit = int(cleaned[7])

    if expected_check_digit != actual_check_digit:
        return (
            False,
            (
                f"Modulo-7 check digit mismatch for '{serial_number}': "
                f"expected {expected_check_digit}, but found {actual_check_digit}."
            ),
        )

    return True, None
