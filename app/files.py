"""Server-side upload validation and document preparation.

Accepted: single-page PDF, PNG, JPEG. Type is sniffed from magic bytes, not trusted from the client.
"""
from __future__ import annotations

import hashlib
import io
import threading
from dataclasses import dataclass, field

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from .config import get_settings

Image.MAX_IMAGE_PIXELS = 30_000_000  # decompression-bomb guard

ALLOWED = {"application/pdf", "image/png", "image/jpeg"}
_PDFIUM_LOCK = threading.Lock()


class FileRejected(ValueError):
    pass


@dataclass
class Word:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float


@dataclass
class DocumentInput:
    data: bytes
    media_type: str
    sha256: str
    filename: str
    page_png: bytes                  # what the model sees (and the UI previews)
    page_size: tuple[float, float]   # PDF points or image px
    text_layer: str | None = None    # born-digital PDFs only
    has_text_layer: bool = False
    meta: dict = field(default_factory=dict)


def sniff(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def load_document(data: bytes, filename: str, declared_type: str | None = None) -> DocumentInput:
    s = get_settings()
    if not data:
        raise FileRejected("Empty file.")
    if len(data) > s.max_upload_bytes:
        raise FileRejected(f"File exceeds {s.max_upload_bytes // (1024 * 1024)} MB limit.")
    media = sniff(data)
    if media not in ALLOWED:
        raise FileRejected("Unsupported file type. Use a single-page PDF, PNG or JPEG.")
    if declared_type and declared_type not in ("application/octet-stream", "") and declared_type != media:
        raise FileRejected(f"Declared type {declared_type} does not match file content ({media}).")
    sha = hashlib.sha256(data).hexdigest()
    if media == "application/pdf":
        return _load_pdf(data, filename, sha)
    return _load_image(data, filename, sha, media)


def _load_pdf(data: bytes, filename: str, sha: str) -> DocumentInput:
    s = get_settings()
    # PDFium is not thread-safe. Concurrent use from worker threads corrupted the heap in run
    # 20261130T060000Z (Windows 0xc0000374 at exit). All PDFium work, including closing every object it
    # created, happens under one process-wide lock; the PIL image is copied out before the lock is released.
    with _PDFIUM_LOCK:
        try:
            pdf = pdfium.PdfDocument(data)
        except Exception as e:  # encrypted or corrupt
            raise FileRejected(f"Unreadable or encrypted PDF ({type(e).__name__}).") from None
        page = bitmap = None
        try:
            n = len(pdf)
            if n != s.max_pdf_pages:
                raise FileRejected(f"PDF has {n} pages; only single-page PDFs are supported in this demo.")
            page = pdf[0]
            w, h = page.get_size()
            if not (100 < w < 2000 and 100 < h < 2000):
                raise FileRejected("PDF page size outside supported range.")
            bitmap = page.render(scale=1.4)
            img = bitmap.to_pil().convert("RGB")  # convert() makes an independent copy
        finally:
            if bitmap is not None:
                bitmap.close()
            if page is not None:
                page.close()
            pdf.close()
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    text = None
    try:
        with pdfplumber.open(io.BytesIO(data)) as p:
            text = p.pages[0].extract_text() or None
    except Exception:
        text = None
    has_text = bool(text and len(text.strip()) > 20)
    return DocumentInput(data, "application/pdf", sha, filename, buf.getvalue(), (w, h),
                         text if has_text else None, has_text)


def _load_image(data: bytes, filename: str, sha: str, media: str) -> DocumentInput:
    s = get_settings()
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        img = Image.open(io.BytesIO(data))
        img.load()
    except Image.DecompressionBombError:
        raise FileRejected("Image too large.") from None
    except Exception:
        raise FileRejected("Corrupt or unreadable image.") from None
    if getattr(img, "n_frames", 1) > 1:
        raise FileRejected("Multi-frame images are not supported.")
    w, h = img.size
    if max(w, h) > s.max_image_side_px or min(w, h) < s.min_image_side_px:
        raise FileRejected(f"Image dimensions {w}x{h} outside {s.min_image_side_px}-{s.max_image_side_px} px.")
    img = img.convert("RGB")
    if max(w, h) > 1800:  # bound model input tokens
        img.thumbnail((1800, 1800))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return DocumentInput(data, media, sha, filename, buf.getvalue(), (float(w), float(h)))
