"""Physical image cropping service using Pillow for targeted LLM section extraction."""

from pathlib import Path

from PIL import Image

from src.config.settings import settings


class DocumentCropper:
    """Performs in-process physical cropping of document images based on normalized bounding boxes."""

    def __init__(self, output_dir: str | Path | None = None):
        self.output_dir = Path(output_dir or settings.TEMP_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def crop_section(
        self,
        image_path: str | Path,
        bbox: list[float],
        section_name: str,
        page_number: int = 1,
    ) -> str:
        """
        Crops a normalized bounding box [x_min, y_min, x_max, y_max] from an image.

        Args:
            image_path: Path to the source page image file.
            bbox: List of 4 normalized coordinates [x_min, y_min, x_max, y_max] in range [0.0, 1.0].
            section_name: Label for the crop (e.g. 'info', 'routing').
            page_number: 1-based page index.

        Returns:
            The absolute path of the saved cropped image.
        """
        path = Path(image_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Source image file not found: {path}")

        if len(bbox) != 4:
            raise ValueError(
                f"Bounding box must contain exactly 4 coordinates, got {len(bbox)}"
            )

        x_min, y_min, x_max, y_max = bbox

        if not (0.0 <= x_min < x_max <= 1.0) or not (0.0 <= y_min < y_max <= 1.0):
            raise ValueError(
                f"Invalid normalized bounding box coordinates: {bbox}. "
                "Must satisfy 0.0 <= x_min < x_max <= 1.0 and 0.0 <= y_min < y_max <= 1.0."
            )

        with Image.open(path) as img:
            width, height = img.size

            # Translate normalized percentages to pixel boundaries
            left = max(0, int(x_min * width))
            top = max(0, int(y_min * height))
            right = min(width, int(x_max * width))
            bottom = min(height, int(y_max * height))

            cropped_img = img.crop((left, top, right, bottom))

            stem = path.stem
            crop_filename = (
                self.output_dir / f"{stem}_p{page_number}_{section_name}.png"
            )
            cropped_img.save(str(crop_filename), format="PNG")

            return str(crop_filename.resolve())
