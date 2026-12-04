"""Unit tests for document page rendering service."""

from pathlib import Path

import pytest
from PIL import Image

from src.services.pdf_renderer import PDFRenderer


def test_render_direct_image(synthetic_awb_image: Path, test_temp_dir: Path):
    renderer = PDFRenderer(output_dir=test_temp_dir)
    rendered_pages = renderer.render_document(synthetic_awb_image)
    assert len(rendered_pages) == 1
    assert Path(rendered_pages[0]).exists()


def test_render_pdf_pages(synthetic_awb_pdf: Path, test_temp_dir: Path):
    renderer = PDFRenderer(output_dir=test_temp_dir)
    rendered_pages = renderer.render_document(synthetic_awb_pdf)
    assert len(rendered_pages) == 1
    assert Path(rendered_pages[0]).exists()

    # Verify rendered image is openable and has dimensions
    with Image.open(rendered_pages[0]) as img:
        assert img.width > 0
        assert img.height > 0


def test_render_nonexistent_file(test_temp_dir: Path):
    renderer = PDFRenderer(output_dir=test_temp_dir)
    with pytest.raises(FileNotFoundError):
        renderer.render_document(Path("non_existent_file.pdf"))
