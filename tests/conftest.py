"""Shared fixtures for PDF splitter tests."""

import io
import os
import tempfile

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from pypdf import PdfWriter, PdfReader


@pytest.fixture
def tmp_dir():
    """Provide a temporary directory for test outputs."""
    with tempfile.TemporaryDirectory() as d:
        yield d


def _create_text_page(c, page_num, text_lines=10):
    """Add a lightweight text page to a canvas."""
    c.setFont("Helvetica", 12)
    for i in range(text_lines):
        c.drawString(72, A4[1] - 72 - (i * 20), f"Página {page_num} - Linha {i + 1}: texto de exemplo para teste.")
    c.showPage()


def _create_heavy_page(c, page_num):
    """Add a heavy page with a large image-like drawing to a canvas."""
    c.setFont("Helvetica", 12)
    c.drawString(72, A4[1] - 72, f"Página pesada {page_num}")
    # Draw many filled rectangles to increase page size
    for y in range(50):
        for x in range(20):
            c.setFillColorRGB(x / 20.0, y / 50.0, 0.5)
            c.rect(x * 28 + 10, y * 14 + 10, 26, 12, fill=1)
    c.showPage()


@pytest.fixture
def small_pdf(tmp_dir):
    """Create a small PDF (few KB, 3 pages) that should be below most limits."""
    path = os.path.join(tmp_dir, "small.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    for i in range(3):
        _create_text_page(c, i + 1, text_lines=5)
    c.save()
    return path


@pytest.fixture
def multi_page_pdf(tmp_dir):
    """Create a PDF with 20 uniform text pages."""
    path = os.path.join(tmp_dir, "multi_page.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    for i in range(20):
        _create_text_page(c, i + 1)
    c.save()
    return path


@pytest.fixture
def heterogeneous_pdf(tmp_dir):
    """Create a PDF with mix of light and heavy pages."""
    path = os.path.join(tmp_dir, "heterogeneous.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    for i in range(15):
        if i % 3 == 0:
            _create_heavy_page(c, i + 1)
        else:
            _create_text_page(c, i + 1, text_lines=5)
    c.save()
    return path


@pytest.fixture
def single_page_pdf(tmp_dir):
    """Create a 1-page PDF."""
    path = os.path.join(tmp_dir, "single_page.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    _create_text_page(c, 1)
    c.save()
    return path


@pytest.fixture
def bookmarked_pdf(tmp_dir):
    """Create a PDF with bookmarks."""
    # First create a regular PDF
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for i in range(10):
        _create_text_page(c, i + 1)
    c.save()
    buf.seek(0)

    # Add bookmarks with pypdf
    reader = PdfReader(buf)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    writer.add_outline_item("Capítulo 1", 0)
    writer.add_outline_item("Capítulo 2", 3)
    writer.add_outline_item("Capítulo 3", 6)
    writer.add_outline_item("Capítulo 4", 9)

    path = os.path.join(tmp_dir, "bookmarked.pdf")
    with open(path, "wb") as f:
        writer.write(f)
    return path


@pytest.fixture
def password_pdf(tmp_dir):
    """Create a password-protected PDF."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _create_text_page(c, 1)
    c.save()
    buf.seek(0)

    reader = PdfReader(buf)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("secretpassword")

    path = os.path.join(tmp_dir, "protected.pdf")
    with open(path, "wb") as f:
        writer.write(f)
    return path


@pytest.fixture
def corrupted_pdf(tmp_dir):
    """Create a corrupted/invalid PDF file."""
    path = os.path.join(tmp_dir, "corrupted.pdf")
    with open(path, "wb") as f:
        f.write(b"This is not a valid PDF file content at all.")
    return path


@pytest.fixture
def special_name_pdf(tmp_dir):
    """Create a PDF with special characters and accents in the filename."""
    path = os.path.join(tmp_dir, "relatório_análise (cópia) [2024].pdf")
    c = canvas.Canvas(path, pagesize=A4)
    for i in range(5):
        _create_text_page(c, i + 1)
    c.save()
    return path
