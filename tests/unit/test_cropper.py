"""Unit tests for DocumentCropper service."""

from pathlib import Path

import pytest
from PIL import Image

from src.services.cropper import DocumentCropper


def test_crop_section_valid(synthetic_awb_image: Path, test_temp_dir: Path):
    cropper = DocumentCropper(output_dir=test_temp_dir)
    # Crop the top 30% of the image (the info section)
    bbox = [0.05, 0.02, 0.95, 0.30]
    cropped_path = cropper.crop_section(
        image_path=synthetic_awb_image,
        bbox=bbox,
        section_name="info",
        page_number=1,
    )

    assert Path(cropped_path).exists()
    with (
        Image.open(cropped_path) as cropped_img,
        Image.open(synthetic_awb_image) as orig_img,
    ):
        # Expected width ~ 90% of original, height ~ 28% of original
        expected_width = int(0.90 * orig_img.width)
        expected_height = int(0.28 * orig_img.height)
        assert abs(cropped_img.width - expected_width) <= 2
        assert abs(cropped_img.height - expected_height) <= 2


def test_crop_section_invalid_bbox(synthetic_awb_image: Path, test_temp_dir: Path):
    cropper = DocumentCropper(output_dir=test_temp_dir)
    # x_min >= x_max
    with pytest.raises(ValueError):
        cropper.crop_section(
            image_path=synthetic_awb_image,
            bbox=[0.8, 0.1, 0.2, 0.5],
            section_name="info",
        )


def test_crop_missing_file(test_temp_dir: Path):
    cropper = DocumentCropper(output_dir=test_temp_dir)
    with pytest.raises(FileNotFoundError):
        cropper.crop_section(
            image_path="missing.png",
            bbox=[0.1, 0.1, 0.9, 0.9],
            section_name="info",
        )
