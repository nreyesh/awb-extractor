"""Document-level models, layout bounding boxes, and consolidated shipment records."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from src.models.enums import SectionName, TriageOutcome
from src.models.waybill import AirWaybillRecord


class LayoutSectionBoundingBox(BaseModel):
    """Normalized bounding box and confidence score for a detected document layout section."""

    section_name: SectionName = Field(
        ...,
        description="Name of the detected layout section",
    )
    bbox: list[float] = Field(
        ...,
        description="Normalized coordinates [x_min, y_min, x_max, y_max] in range 0.0 to 1.0",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Layout model confidence score between 0.0 and 1.0",
    )

    @field_validator("bbox", mode="after")
    @classmethod
    def validate_bounding_box(cls, v: list[float]) -> list[float]:
        """Ensures the bounding box contains exactly 4 coordinates in [0.0, 1.0] with valid ordering."""
        if len(v) != 4:
            raise ValueError(
                f"Bounding box must contain exactly 4 coordinates [x_min, y_min, x_max, y_max], got {len(v)}."
            )
        for coord in v:
            if coord < 0.0 or coord > 1.0:
                raise ValueError(
                    f"Coordinate {coord} is outside valid normalized range [0.0, 1.0]."
                )
        if v[0] > v[2]:
            raise ValueError(f"x_min ({v[0]}) cannot be greater than x_max ({v[2]}).")
        if v[1] > v[3]:
            raise ValueError(f"y_min ({v[1]}) cannot be greater than y_max ({v[3]}).")
        return v


class PageClassificationResult(BaseModel):
    """Classification outcome and detected layout sections for a single document page."""

    page_number: int = Field(
        ...,
        ge=1,
        description="1-based page index in the document",
    )
    is_awb: bool = Field(
        ...,
        description="True if page meets the threshold (>= 5 sections with confidence >= 0.85)",
    )
    detected_sections_count: int = Field(
        ...,
        ge=0,
        description="Total number of layout sections detected with qualifying confidence",
    )
    sections: list[LayoutSectionBoundingBox] = Field(
        default_factory=list,
        description="Detected section layout bounding boxes",
    )
    borderline_notice: str | None = Field(
        default=None,
        description="Informational notice for operator if borderline confidence (3-4 sections detected)",
    )


class DocumentShipmentRecord(BaseModel):
    """Consolidated shipment output record persisted to ./output/<document_name>.json."""

    document_name: str = Field(
        ...,
        description="Base filename of input document (e.g. 'batch.pdf')",
    )
    total_pages: int = Field(
        ...,
        ge=1,
        description="Total number of pages processed in the document",
    )
    triage_outcome: TriageOutcome = Field(
        ...,
        description="Overall triage outcome ('no_awb' or 'mawb_only')",
    )
    processed_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of processing completion in ISO 8601 format",
    )
    master_waybills: list[AirWaybillRecord] = Field(
        default_factory=list,
        description="List of transcribed Master Air Waybill records",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Runtime execution metadata (timings, model versions, etc.)",
    )
