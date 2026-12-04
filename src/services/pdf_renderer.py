"""Document rendering service: converts PDF or raster images into per-page local image files."""

from pathlib import Path

from pdf2image import convert_from_path

from src.config.settings import settings


class PDFRenderer:
    """Renders documents (PDF or images) into local image files per page."""

    def __init__(self, output_dir: str | Path | None = None):
        self.output_dir = Path(output_dir or settings.TEMP_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render_document(self, document_path: str | Path) -> list[str]:
        """
        Converts the provided document into a list of page image file paths.

        Supports:
        - PDF documents (.pdf): renders each page to PNG at 150 DPI.
        - Raster images (.png, .jpg, .jpeg, .tiff): returns the direct path or a normalized copy.
        """
        path = Path(document_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Document file does not exist: {path}")

        suffix = path.suffix.lower()
        if suffix in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"):
            return [str(path)]

        if suffix == ".pdf":
            # Convert PDF pages to local PNG files
            images = convert_from_path(str(path), dpi=150)
            rendered_paths: list[str] = []
            stem = path.stem

            for idx, img in enumerate(images, start=1):
                page_filename = self.output_dir / f"{stem}_page_{idx}.png"
                img.save(str(page_filename), format="PNG")
                rendered_paths.append(str(page_filename))

            return rendered_paths

        raise ValueError(
            f"Unsupported document format '{suffix}'. Supported: PDF, PNG, JPG, JPEG."
        )
