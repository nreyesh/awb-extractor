"""FastMCP tool for document page layout classification and AWB triage."""

import logging
from pathlib import Path
from typing import Any

from src.models.enums import SectionName
from src.services.pdf_renderer import PDFRenderer

logger = logging.getLogger("classifier_tool")


class LayoutDetector:
    """Detects layout sections in document page images using YOLO model inference."""

    _model: Any = None
    _model_loaded: bool = False

    @classmethod
    def get_model(cls) -> Any:
        """Dynamically loads and caches the YOLO model from modelRecorte.pt."""
        if not cls._model_loaded:
            cls._model_loaded = True
            model_path = Path(__file__).parent / "modelRecorte.pt"
            if model_path.exists():
                try:
                    from ultralytics import YOLO

                    cls._model = YOLO(str(model_path))
                    logger.info(f"Loaded YOLO model from {model_path}")
                except Exception as exc:
                    logger.warning(f"Failed to load YOLO model: {exc}")
                    cls._model = None
            else:
                logger.warning(f"YOLO model weights not found at {model_path}")
        return cls._model

    @classmethod
    def detect_sections_with_yolo(
        cls,
        image_path: str,
        page_number: int = 1,
        document_name: str = "",
    ) -> list[dict[str, Any]]:
        """
        Runs YOLO model inference on the provided image and returns detected sections.
        Deduplicates sections by picking the detection with the highest confidence.
        """
        model = cls.get_model()
        if model is None:
            logger.error(
                f"YOLO layout model not available; cannot detect sections for {document_name or image_path} (page {page_number})."
            )
            return []

        try:
            results = model(image_path, verbose=False)
        except Exception as exc:
            logger.warning(f"YOLO inference failed on {image_path}: {exc}")
            return []

        best_sections: dict[str, dict[str, Any]] = {}
        valid_labels = {s.value for s in SectionName}

        for r in results:
            if not hasattr(r, "boxes") or r.boxes is None:
                continue
            for box in r.boxes:
                cls_id = int(box.cls[0])
                label = model.names.get(cls_id, "").lower()
                if label not in valid_labels:
                    continue

                conf = float(box.conf[0])
                xyxyn = box.xyxyn[0].tolist()

                # Clamp normalized coordinates to [0.0, 1.0]
                x_min = max(0.0, min(1.0, float(xyxyn[0])))
                y_min = max(0.0, min(1.0, float(xyxyn[1])))
                x_max = max(0.0, min(1.0, float(xyxyn[2])))
                y_max = max(0.0, min(1.0, float(xyxyn[3])))

                if x_max <= x_min or y_max <= y_min:
                    continue

                if (
                    label not in best_sections
                    or conf > best_sections[label]["confidence"]
                ):
                    best_sections[label] = {
                        "section_name": label,
                        "bbox": [
                            round(x_min, 4),
                            round(y_min, 4),
                            round(x_max, 4),
                            round(y_max, 4),
                        ],
                        "confidence": round(conf, 4),
                    }

        return list(best_sections.values())


async def classify_document_pages(document_path: str) -> dict[str, Any]:
    """
    Renders pages of a document and detects layout sections to classify each page as an AWB.

    Classification Rule:
    A page is classified as an AWB if and only if >= 5 of the 6 sections are detected
    with a confidence score >= 0.85 (85%).
    Pages with 3-4 qualifying sections are flagged with a borderline notice.

    Args:
        document_path: Absolute or relative path to the PDF or image document.

    Returns:
        Dictionary conforming to FastMCP classify_document_pages contract:
        - document_name: str
        - total_pages: int
        - has_awb: bool
        - pages: list of PageClassificationResult dicts
    """
    path = Path(document_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found at path: {document_path}")

    renderer = PDFRenderer()
    page_image_paths = renderer.render_document(path)
    total_pages = len(page_image_paths)

    pages: list[dict[str, Any]] = []
    has_any_awb = False

    for page_idx, img_path in enumerate(page_image_paths, start=1):
        raw_sections = LayoutDetector.detect_sections_with_yolo(
            image_path=img_path,
            page_number=page_idx,
            document_name=path.name,
        )

        # Count sections with confidence >= 0.85
        qualifying_sections = [
            sec for sec in raw_sections if sec.get("confidence", 0.0) >= 0.85
        ]
        qualifying_count = len(qualifying_sections)

        is_awb = qualifying_count >= 5
        if is_awb:
            has_any_awb = True

        borderline_notice: str | None = None
        if qualifying_count in (3, 4):
            borderline_notice = (
                f"Page {page_idx}: Borderline layout confidence "
                f"({qualifying_count}/6 sections detected). Skipped."
            )

        pages.append(
            {
                "page_number": page_idx,
                "is_awb": is_awb,
                "detected_sections_count": qualifying_count,
                "borderline_notice": borderline_notice,
                "sections": raw_sections,
            }
        )

    logger.info(
        f"Classified {total_pages} page(s) for '{path.name}': has_awb={has_any_awb}"
    )

    return {
        "document_name": path.name,
        "total_pages": total_pages,
        "has_awb": has_any_awb,
        "pages": pages,
    }
