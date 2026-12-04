"""LangGraph Orchestration State schema for the Air Waybill transcription workflow."""

from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    """
    Maintains workflow execution state across LangGraph nodes.

    Attributes:
        document_path: Absolute or relative path to the input document.
        document_name: Base filename of the input document (e.g. 'batch.pdf').
        total_pages: Total number of pages in the input document.
        page_images: Local file paths of rendered page images.
        page_classifications: Classification results per page from FastMCP tool.
        active_awb_pages: 1-based page numbers classified as valid AWBs.
        current_page_index: 0-based pointer to current active AWB page being processed.
        cropped_snippets: Mapping of snippet key (e.g. 'p1_info') to cropped image file path.
        raw_extractions: Mapping of page number to raw extracted info dict.
        validated_waybills: List of validated waybill dictionaries or AirWaybillRecord dicts.
        missing_mandatory_fields: Fields missing at assembly needing HITL review.
        correction_attempts: Count of self-correction attempts (capped at 2).
        status: Workflow lifecycle status ('triage', 'extracting', 'hitl', 'completed', 'rejected').
        output_file_path: Final persisted JSON file path (e.g. './output/batch.json').
        output_dir: Optional target directory for JSON output (defaults to settings.OUTPUT_DIR).
    """

    document_path: str
    document_name: str
    total_pages: int
    page_images: list[str]
    page_classifications: list[dict[str, Any]]
    active_awb_pages: list[int]
    current_page_index: int
    cropped_snippets: dict[str, str]
    raw_extractions: dict[int, dict[str, Any]]
    validated_waybills: list[dict[str, Any]]
    missing_mandatory_fields: list[dict[str, Any]]
    validation_issues: list[dict[str, Any]]
    correction_attempts: int
    status: str
    output_file_path: str | None
    output_dir: str | None
