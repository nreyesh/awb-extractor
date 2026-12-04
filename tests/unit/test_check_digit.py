"""Unit tests for IATA Modulo-7 check-digit validator."""

from src.models.validation import ValidationIssue, validate_iata_awb_number


def test_valid_iata_check_digit():
    # 1234567 % 7 == 5
    is_valid, error = validate_iata_awb_number("12345675")
    assert is_valid is True
    assert error is None

    # Another example: 0000007 % 7 == 0 -> "00000070"
    is_valid, error = validate_iata_awb_number("00000070")
    assert is_valid is True
    assert error is None


def test_invalid_check_digit():
    # 1234567 % 7 == 5, but check digit provided is 4
    is_valid, error = validate_iata_awb_number("12345674")
    assert is_valid is False
    assert error is not None
    assert "Modulo-7 check digit mismatch" in error


def test_invalid_length_and_characters():
    is_valid, error = validate_iata_awb_number("1234")
    assert is_valid is False
    assert "8 numeric digits" in error

    is_valid, error = validate_iata_awb_number("1234ABCD")
    assert is_valid is False
    assert "8 numeric digits" in error


def test_validation_issue_creation():
    issue = ValidationIssue(
        field_name="awb_number",
        attempted_value="12345674",
        error_message="Check digit mismatch",
        resolution="auto_corrected",
    )
    assert issue.field_name == "awb_number"
    assert issue.resolution == "auto_corrected"
