"""LangGraph workflow node implementations for AWB transcription."""

import base64
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from src.config.settings import settings
from src.graph.state import GraphState
from src.models.document import DocumentShipmentRecord
from src.models.enums import TriageOutcome, ValidationStatus, WaybillType
from src.models.validation import ValidationIssue
from src.models.waybill import AirWaybillRecord, InfoSection
from src.services.cropper import DocumentCropper
from src.services.mcp_client import MCPClientAdapter
from src.services.pdf_renderer import PDFRenderer

logger = logging.getLogger("graph_nodes")
logging.basicConfig(
    level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s"
)


async def extract_info_with_llm(
    crop_path: str, error_context: str | None = None
) -> dict[str, Any]:
    """
    Extracts 8 mandatory fields of the 'info' section from a cropped snippet image using Gemini Flash-Lite.

    Args:
        crop_path: Local path to the cropped info section image.
        error_context: Optional error details from previous validation attempts to guide self-correction.

    Returns:
        Dictionary containing extracted fields matching InfoSection schema.
    """
    logger.info(f"Submitting 'info' crop to Gemini Flash-Lite: {crop_path}")

    with open(crop_path, "rb") as image_file:
        encoded_image = base64.b64encode(image_file.read()).decode("utf-8")

    prompt = (
        "You are an expert logistics document transcription AI specializing in Air Waybills (AWB).\n"
        "Carefully read the provided cropped image of the 'info' / header section of an Air Waybill.\n"
        "Extract the following 16 fields exactly as printed on the document:\n"
        "1. airline_prefix: exactly 3 numeric digits (e.g. '001', '020').\n"
        "2. awb_number: exactly 8 numeric digits.\n"
        "3. shipper_name: shipping party company or individual name.\n"
        "4. shipper_address: street-level physical address only (street name, building number, suite, floor, unit). "
        "CRITICAL: MUST NOT include city, state/province, postal/ZIP code, country, telephone/fax tags (e.g. TE, TEL, PHONE, FAX), or tax registration numbers (e.g. EIN, CNPJ, VAT, TAX ID).\n"
        "5. shipper_city: city or municipality name, or null/empty if not present.\n"
        "6. shipper_state_province: state, province, or region code/name, or null/empty if not present.\n"
        "7. shipper_postal_code: postal or ZIP code, or null/empty if not present.\n"
        "8. shipper_country: country name or standard 2-letter ISO code (e.g. 'US', 'BR').\n"
        "9. consignee_name: receiving party company or individual name.\n"
        "10. consignee_address: street-level physical address only (street name, building number, suite, floor, unit). "
        "CRITICAL: MUST NOT include city, state/province, postal/ZIP code, country, telephone/fax tags (e.g. TE, TEL, PHONE, FAX), or tax registration numbers (e.g. EIN, CNPJ, VAT, TAX ID).\n"
        "11. consignee_city: city or municipality name, or null/empty if not present.\n"
        "12. consignee_state_province: state, province, or region code/name, or null/empty if not present.\n"
        "13. consignee_postal_code: postal or ZIP code, or null/empty if not present.\n"
        "14. consignee_country: country name or standard 2-letter ISO code (e.g. 'US', 'BR').\n"
        "15. issuing_agent_name: cargo agent name.\n"
        "16. issuing_agent_city: cargo agent city.\n\n"
        "Return ONLY a valid JSON object with these 16 keys. Do not include markdown code block formatting or explanations."
    )

    if error_context:
        prompt += f"\n\nCRITICAL SELF-CORRECTION NOTICE:\nThe previous extraction failed validation with the following error:\n{error_context}\nPlease carefully inspect the image to correct these specific discrepancies."

    # In production, invoke Gemini via langchain-google-genai
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        logger.warning(
            "GEMINI_API_KEY not configured. Raising error or using fallback."
        )
        raise ValueError("GEMINI_API_KEY environment variable is not configured.")

    llm = ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=api_key,
        temperature=0.0,
    )

    message = HumanMessage(
        content=[
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{encoded_image}"},
            },
        ]
    )

    response = await llm.ainvoke([message])

    # Unpack response content: handles str, list[dict], or list of objects
    raw_content = response.content
    if isinstance(raw_content, list):
        text_parts: list[str] = []
        for part in raw_content:
            if isinstance(part, dict):
                text_parts.append(part.get("text", ""))
            elif hasattr(part, "text"):
                text_parts.append(getattr(part, "text", ""))
            elif isinstance(part, str):
                text_parts.append(part)
        content = "".join(text_parts).strip()
    elif isinstance(raw_content, str):
        content = raw_content.strip()
    else:
        content = str(raw_content).strip()

    # Clean potential markdown wrapping (e.g. ```json ... ```)
    if "```" in content:
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
        if match:
            content = match.group(1)
        else:
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
            content = content.strip()

    # Isolate JSON object between the outermost curly braces
    start_idx = content.find("{")
    end_idx = content.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
        content = content[start_idx : end_idx + 1]

    try:
        return json.loads(content)
    except (json.JSONDecodeError, TypeError) as exc:
        logger.error(
            f"Failed to decode JSON from LLM extraction response: {exc}. Content snippet: {content[:200]}"
        )
        raise


async def triage_node(state: GraphState) -> dict[str, Any]:
    """
    Renders document pages and classifies them via FastMCP classify_document_pages.
    Determines active AWB pages meeting the >=5 sections at >=85% confidence rule.
    """
    doc_path = state["document_path"]
    logger.info(f"Triage node starting for: {doc_path}")

    mcp_client = MCPClientAdapter()
    classification_result = await mcp_client.classify_document_pages(doc_path)
    if not isinstance(classification_result, dict):
        logger.warning(
            f"Expected dictionary from classify_document_pages, got {type(classification_result)}"
        )
        if isinstance(classification_result, str):
            try:
                classification_result = json.loads(classification_result)
            except (json.JSONDecodeError, TypeError):
                classification_result = {}
        else:
            classification_result = {}

    pages = classification_result.get("pages", [])
    active_awb_pages = [p["page_number"] for p in pages if p.get("is_awb", False)]

    status = "extracting" if active_awb_pages else "rejected"

    return {
        "document_name": Path(doc_path).name,
        "total_pages": classification_result.get("total_pages", len(pages)),
        "page_classifications": pages,
        "active_awb_pages": active_awb_pages,
        "current_page_index": 0,
        "correction_attempts": 0,
        "status": status,
        "raw_extractions": {},
        "cropped_snippets": {},
        "validated_waybills": [],
        "missing_mandatory_fields": [],
    }


async def crop_node(state: GraphState) -> dict[str, Any]:
    """
    Physically crops the 'info' section locally using DocumentCropper (Pillow).
    """
    active_pages = state.get("active_awb_pages", [])
    current_idx = state.get("current_page_index", 0)

    if not active_pages or current_idx >= len(active_pages):
        return {}

    page_number = active_pages[current_idx]
    doc_path = state["document_path"]

    # Render page to image if not already available
    renderer = PDFRenderer()
    rendered_images = renderer.render_document(doc_path)
    page_img_path = rendered_images[page_number - 1]

    # Find bounding box for 'info' section from classifications
    info_bbox = [0.05, 0.02, 0.95, 0.32]  # Default fallback
    for p in state.get("page_classifications", []):
        if p.get("page_number") == page_number:
            for s in p.get("sections", []):
                if s.get("section_name") == "info":
                    info_bbox = s.get("bbox", info_bbox)
                    break

    cropper = DocumentCropper()
    crop_path = cropper.crop_section(
        image_path=page_img_path,
        bbox=info_bbox,
        section_name="info",
        page_number=page_number,
    )

    snippets = dict(state.get("cropped_snippets", {}))
    snippet_key = f"p{page_number}_info"
    snippets[snippet_key] = crop_path

    logger.info(f"Cropped 'info' section for Page {page_number} to {crop_path}")
    return {"cropped_snippets": snippets}


async def extract_info_node(state: GraphState) -> dict[str, Any]:
    """
    Submits the cropped 'info' snippet to Gemini Flash-Lite for structured transcription.
    """
    active_pages = state.get("active_awb_pages", [])
    current_idx = state.get("current_page_index", 0)
    if not active_pages or current_idx >= len(active_pages):
        return {}

    page_number = active_pages[current_idx]
    snippet_key = f"p{page_number}_info"
    crop_path = state.get("cropped_snippets", {}).get(snippet_key)

    if not crop_path:
        raise RuntimeError(f"Missing cropped snippet for Page {page_number}")

    # Build error context if in self-correction loop
    error_context: str | None = None
    if state.get("correction_attempts", 0) > 0 and state.get("validation_issues"):
        from src.models.validation import format_validation_error_context

        error_context = format_validation_error_context(
            state.get("validation_issues", [])
        )

    try:
        raw_data = await extract_info_with_llm(crop_path, error_context=error_context)
    except Exception as exc:
        logger.error(
            f"Extraction failed for Page {page_number}: {exc}. Setting empty raw extraction for validation/self-correction."
        )
        raw_data = {}

    raw_extractions = dict(state.get("raw_extractions", {}))
    raw_extractions[page_number] = raw_data

    return {"raw_extractions": raw_extractions}


async def validate_node(state: GraphState) -> dict[str, Any]:
    """
    Validates extracted 'info' data via FastMCP validate_awb_section tool.
    Handles pass/fail and tracks validation issues.
    """
    active_pages = state.get("active_awb_pages", [])
    current_idx = state.get("current_page_index", 0)
    if not active_pages or current_idx >= len(active_pages):
        return {}

    page_number = active_pages[current_idx]
    raw_data = state.get("raw_extractions", {}).get(page_number, {})

    mcp_client = MCPClientAdapter()
    val_result = await mcp_client.validate_awb_section("info", raw_data)
    if not isinstance(val_result, dict):
        logger.warning(
            f"Expected dictionary from validate_awb_section, got {type(val_result)}"
        )
        if isinstance(val_result, str):
            try:
                val_result = json.loads(val_result)
            except (json.JSONDecodeError, TypeError):
                val_result = {}
        else:
            val_result = {}

    validated_waybills = list(state.get("validated_waybills", []))
    correction_attempts = state.get("correction_attempts", 0)

    if val_result.get("is_valid", False):
        info_data = val_result.get("validated_data", raw_data)
        info_model = InfoSection(**info_data)
        status = (
            ValidationStatus.AUTO_CORRECTED
            if correction_attempts > 0
            else ValidationStatus.VALID
        )

        waybill_record = AirWaybillRecord(
            waybill_id=f"AWB-{info_model.airline_prefix}-{info_model.awb_number}",
            waybill_type=WaybillType.MAWB,
            source_page_number=page_number,
            validation_status=status,
            info_section=info_model,
            validation_issues=[],
        )
        validated_waybills.append(waybill_record.model_dump())
        logger.info(
            f"Page {page_number} AWB {waybill_record.waybill_id} validated successfully."
        )

        return {
            "validated_waybills": validated_waybills,
            "correction_attempts": 0,
            "validation_issues": [],
        }

    # Validation failed
    errors = val_result.get("errors", [])
    logger.warning(f"Validation failed for Page {page_number}: {errors}")

    validation_issue_objs = [
        ValidationIssue(
            field_name=err.get("field", "unknown"),
            attempted_value=str(raw_data.get(err.get("field", ""))),
            error_message=err.get("message", "Validation error"),
            resolution="unresolved",
        )
        for err in errors
    ]

    new_attempts = correction_attempts + 1

    if new_attempts > 2:
        logger.warning(
            f"Max retries reached for Page {page_number}. Recording as incomplete."
        )
        fallback_info = InfoSection.model_construct(
            airline_prefix=raw_data.get("airline_prefix", "000"),
            awb_number=raw_data.get("awb_number", "00000000"),
            shipper_name=raw_data.get("shipper_name", ""),
            shipper_address=raw_data.get("shipper_address", ""),
            shipper_city=raw_data.get("shipper_city"),
            shipper_state_province=raw_data.get("shipper_state_province"),
            shipper_postal_code=raw_data.get("shipper_postal_code"),
            shipper_country=raw_data.get("shipper_country", "US"),
            consignee_name=raw_data.get("consignee_name", ""),
            consignee_address=raw_data.get("consignee_address", ""),
            consignee_city=raw_data.get("consignee_city"),
            consignee_state_province=raw_data.get("consignee_state_province"),
            consignee_postal_code=raw_data.get("consignee_postal_code"),
            consignee_country=raw_data.get("consignee_country", "US"),
            issuing_agent_name=raw_data.get("issuing_agent_name", ""),
            issuing_agent_city=raw_data.get("issuing_agent_city", ""),
        )
        waybill_record = AirWaybillRecord.model_construct(
            waybill_id=f"AWB-{raw_data.get('airline_prefix', '000')}-{raw_data.get('awb_number', '00000000')}",
            waybill_type=WaybillType.MAWB,
            source_page_number=page_number,
            validation_status=ValidationStatus.INCOMPLETE,
            info_section=fallback_info,
            validation_issues=validation_issue_objs,
        )
        validated_waybills.append(waybill_record.model_dump())
        return {
            "validated_waybills": validated_waybills,
            "correction_attempts": new_attempts,
            "validation_issues": [
                issue.model_dump() for issue in validation_issue_objs
            ],
        }

    return {
        "correction_attempts": new_attempts,
        "validation_issues": [issue.model_dump() for issue in validation_issue_objs],
    }


MANDATORY_INFO_FIELDS = [
    ("airline_prefix", "Airline Prefix (airline_prefix)"),
    ("awb_number", "AWB Serial Number (awb_number)"),
    ("shipper_name", "Shipper Company Name (shipper_name)"),
    ("shipper_address", "Shipper Street Address (shipper_address)"),
    ("shipper_country", "Shipper Country (shipper_country)"),
    ("consignee_name", "Consignee Company Name (consignee_name)"),
    ("consignee_address", "Consignee Street Address (consignee_address)"),
    ("consignee_country", "Consignee Country (consignee_country)"),
    ("issuing_agent_name", "Issuing Carrier Agent Name (issuing_agent_name)"),
    ("issuing_agent_city", "Issuing Carrier Agent City (issuing_agent_city)"),
]


async def assemble_node(state: GraphState) -> dict[str, Any]:
    """
    Assembles extracted records across pages and advances to the next page or finalizes.
    Evaluates mandatory 'info' field completeness: if any fields are missing or unreadable,
    flags them for Human-in-the-Loop review and sets status='hitl'.
    """
    active_pages = state.get("active_awb_pages", [])
    current_idx = state.get("current_page_index", 0)

    if current_idx + 1 < len(active_pages):
        # Advance to next page
        return {
            "current_page_index": current_idx + 1,
            "correction_attempts": 0,
        }

    # All active pages processed: check for missing mandatory fields across waybills
    missing_fields: list[dict[str, Any]] = []
    for w in state.get("validated_waybills", []):
        info = w.get("info_section", {}) if isinstance(w, dict) else w.info_section
        p_num = (
            w.get("source_page_number", 1)
            if isinstance(w, dict)
            else w.source_page_number
        )
        for field_key, field_label in MANDATORY_INFO_FIELDS:
            val = (
                info.get(field_key)
                if isinstance(info, dict)
                else getattr(info, field_key, None)
            )
            if not val or not str(val).strip():
                missing_fields.append(
                    {
                        "page_number": p_num,
                        "field_name": field_key,
                        "field_label": field_label,
                        "reason": f"Text in '{field_key}' block was obscured, unreadable, or missing.",
                    }
                )

    if missing_fields:
        logger.info(
            f"Assembly found {len(missing_fields)} missing mandatory field(s). Setting status='hitl'."
        )
        return {
            "status": "hitl",
            "missing_mandatory_fields": missing_fields,
        }

    return {"status": "completed"}


async def apply_hitl_injection(
    state: GraphState, injected_values: dict[str, str]
) -> GraphState:
    """
    Validates and merges operator-injected values into the waybill state,
    updates validation status to USER_INJECTED, and triggers persistence.
    """
    mcp_client = MCPClientAdapter()
    updated_waybills = []

    for w in state.get("validated_waybills", []):
        w_dict = w.model_dump() if isinstance(w, AirWaybillRecord) else dict(w)
        info_data = dict(w_dict.get("info_section", {}))

        # Apply relevant injected values
        modified = False
        for field_name, value in injected_values.items():
            if field_name in info_data or field_name in [
                f[0] for f in MANDATORY_INFO_FIELDS
            ]:
                info_data[field_name] = value
                modified = True

        if modified:
            val_result = await mcp_client.validate_awb_section("info", info_data)
            if val_result.get("is_valid"):
                w_dict["info_section"] = val_result.get("validated_data", info_data)
                w_dict["validation_status"] = ValidationStatus.USER_INJECTED.value
                w_dict["validation_issues"] = []
                w_dict["waybill_id"] = (
                    f"AWB-{info_data.get('airline_prefix')}-{info_data.get('awb_number')}"
                )
            else:
                w_dict["info_section"] = info_data

        updated_waybills.append(w_dict)

    updated_state: GraphState = cast(GraphState, dict(state))
    updated_state["validated_waybills"] = updated_waybills
    updated_state["missing_mandatory_fields"] = []
    updated_state["status"] = "completed"

    persist_res = await persist_node(updated_state)
    if "output_file_path" in persist_res:
        updated_state["output_file_path"] = persist_res["output_file_path"]

    return updated_state


async def persist_node(state: GraphState) -> dict[str, Any]:
    """
    Constructs DocumentShipmentRecord and writes single consolidated JSON to ./output/<document_name>.json.
    """
    doc_name = state.get("document_name", "output.pdf")
    output_dir = Path(state.get("output_dir") or settings.OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_stem = Path(doc_name).stem
    output_path = output_dir / f"{json_stem}.json"

    raw_waybills = state.get("validated_waybills", [])
    master_waybills: list[AirWaybillRecord] = []
    for w in raw_waybills:
        if isinstance(w, AirWaybillRecord):
            master_waybills.append(w)
        elif isinstance(w, dict):
            status = w.get("validation_status")
            if status in ("incomplete", ValidationStatus.INCOMPLETE):
                info_data = w.get("info_section", {})
                info_obj = (
                    InfoSection.model_construct(**info_data)
                    if isinstance(info_data, dict)
                    else info_data
                )
                issues_data = w.get("validation_issues", [])
                issues_objs = [
                    ValidationIssue(**iss) if isinstance(iss, dict) else iss
                    for iss in issues_data
                ]
                record_obj = AirWaybillRecord.model_construct(
                    waybill_id=w.get("waybill_id", "AWB-UNKNOWN"),
                    waybill_type=WaybillType.MAWB,
                    source_page_number=w.get("source_page_number", 1),
                    validation_status=ValidationStatus.INCOMPLETE,
                    info_section=info_obj,
                    validation_issues=issues_objs,
                )
                master_waybills.append(record_obj)
            else:
                master_waybills.append(AirWaybillRecord(**w))

    triage_outcome = (
        TriageOutcome.MAWB_ONLY if master_waybills else TriageOutcome.NO_AWB
    )

    shipment_record = DocumentShipmentRecord(
        document_name=doc_name,
        total_pages=state.get(
            "total_pages", max(1, len(state.get("active_awb_pages", [])))
        ),
        triage_outcome=triage_outcome,
        processed_at=datetime.now(UTC),
        master_waybills=master_waybills,
        metadata={
            "model": settings.GEMINI_MODEL,
            "total_waybills": len(master_waybills),
        },
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(shipment_record.model_dump_json(indent=2))

    logger.info(f"Persisted shipment record to {output_path}")
    return {"output_file_path": str(output_path)}
