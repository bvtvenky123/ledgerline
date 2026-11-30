"""Error handling and upload validation (MOCKED model)."""
import io

import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from app.extract import MockExtractor
from app.files import FileRejected, load_document
from app.pipeline import process
from tests.helpers import case_doc


def test_extraction_exception_is_visible_error_record():
    doc, fx = case_doc("H02")
    r = process(doc, fx, MockExtractor(lambda d: TimeoutError("simulated timeout")))
    assert r.route.value == "error" and r.findings[0].code == "EXTRACTION_FAILED"


def test_invalid_schema_is_visible_error_record():
    doc, fx = case_doc("H02")
    r = process(doc, fx, MockExtractor(lambda d: None))
    assert r.route.value == "error" and r.meta.invalid_schema and r.findings[0].code == "INVALID_SCHEMA"


def make_pdf(pages):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i in range(pages):
        c.drawString(100, 700, f"page {i} some invoice text here")
        c.showPage()
    c.save()
    return b.getvalue()


def make_png(w, h):
    b = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(b, "PNG")
    return b.getvalue()


def test_multi_page_pdf_rejected():
    with pytest.raises(FileRejected, match="single-page"):
        load_document(make_pdf(2), "x.pdf")


def test_single_page_pdf_accepted():
    d = load_document(make_pdf(1), "x.pdf")
    assert d.media_type == "application/pdf" and d.page_png.startswith(b"\x89PNG")


def test_wrong_type_rejected():
    with pytest.raises(FileRejected):
        load_document(b"MZ\x90\x00 not a document", "evil.pdf")


def test_declared_type_mismatch_rejected():
    with pytest.raises(FileRejected, match="does not match"):
        load_document(make_pdf(1), "x.png", "image/png")


def test_oversize_rejected():
    with pytest.raises(FileRejected, match="limit"):
        load_document(b"%PDF-" + b"0" * (6 * 1024 * 1024), "big.pdf")


def test_image_dimension_limits():
    with pytest.raises(FileRejected, match="dimensions"):
        load_document(make_png(100, 100), "tiny.png")
    with pytest.raises(FileRejected, match="dimensions"):
        load_document(make_png(5000, 400), "huge.png")
    assert load_document(make_png(800, 1100), "ok.png").media_type == "image/png"


def test_corrupt_png_rejected():
    with pytest.raises(FileRejected):
        load_document(b"\x89PNG\r\n\x1a\n" + b"garbage" * 100, "bad.png")
