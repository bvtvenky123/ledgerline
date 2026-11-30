# ADR 0002: Vision-capable model input, no separate OCR service

Status: accepted (2026-11-29).

## Context
Invoices arrive as born-digital PDFs and as scans or photos. A separate OCR service adds infrastructure, cost
and a second failure point, and is out of scope for this demo.

## Decision
- The model receives the rendered page image. For PDFs with a text layer, it also receives that text,
  marked as untrusted data.
- Evidence is checked differently by format:
  - **Born-digital PDF:** each quoted evidence string is located in the real PDF text boxes (pdfplumber).
    Found means `verified`, with coordinates.
  - **Image:** there is no text layer and no OCR, so the model's estimated region is kept but labelled
    `unverified`.
- Missing or unverified evidence for a required field blocks auto-posting, so images always go to review.

## Consequences
- PDFs can auto-post with verifiable evidence; images cannot.
- Image reading errors are the main failure mode observed: SWIFT codes misread on H08, H04 and D01. See
  [evaluation results](../evaluation-results.md).
- A production version would add OCR, or a second independent read of images, before allowing image
  straight-through processing.
