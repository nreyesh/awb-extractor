"""Core domain enumerations for the Air Waybill transcription workflow."""

from enum import Enum


class SectionName(str, Enum):
    """Layout sections detected by the YOLO classification model."""

    INFO = "info"
    ISSUER = "issuer"
    ROUTING = "routing"
    CARGO = "cargo"
    CHARGE = "charge"
    SIGNATURE = "signature"


class TriageOutcome(str, Enum):
    """Holistic outcome of document-level triage across all pages."""

    NO_AWB = "no_awb"
    MAWB_ONLY = "mawb_only"


class WaybillType(str, Enum):
    """Classification of the air waybill."""

    MAWB = "MAWB"
    HAWB = "HAWB"


class ValidationStatus(str, Enum):
    """Validation lifecycle status for extracted records."""

    VALID = "valid"
    AUTO_CORRECTED = "auto_corrected"
    USER_INJECTED = "user_injected"
    INCOMPLETE = "incomplete"
