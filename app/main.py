"""FastAPI app: JSON API under /api, static frontend at /."""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, service
from .budget import SpendLedger
from .config import get_settings
from .files import FileRejected
from .pipeline import PIPELINE_VERSION

logging.basicConfig(level=logging.INFO)
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app):
    from . import telemetry
    telemetry.warm_up()  # before any request thread can trigger first-time imports/init
    service.seed(reset=False)
    yield


app = FastAPI(title="Ledgerline (synthetic demo)", docs_url="/api/docs", openapi_url="/api/openapi.json",
              lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok", "pipeline_version": PIPELINE_VERSION}


@app.get("/api/config")
def config():
    s = get_settings()
    return {
        "mode": "live-capable" if s.live_calls_enabled else "replay",
        "live_calls_enabled": s.live_calls_enabled,
        "live_requires_token": True,
        "replay": service.replay_info(),
        "limits": {"max_upload_mb": s.max_upload_bytes // (1024 * 1024), "max_pdf_pages": s.max_pdf_pages,
                   "image_px": [s.min_image_side_px, s.max_image_side_px], "types": ["PDF", "PNG", "JPEG"]},
        "thresholds": {"min_model_confidence": s.min_model_confidence, "vendor_match": s.vendor_match_threshold,
                       "note": "Heuristic thresholds, not statistically calibrated."},
        "budget": SpendLedger().summary() if s.live_calls_enabled else None,
        "disclaimer": "Simulated engagement with synthetic data. ERP posting is SIMULATED; no payments.",
    }


@app.get("/api/documents")
def documents():
    return service.inbox()


@app.post("/api/documents")
async def upload(file: UploadFile = File(...), x_live_token: str | None = Header(default=None)):
    s = get_settings()
    data = await file.read(s.max_upload_bytes + 1)
    try:
        return service.upload(data, file.filename or "upload", file.content_type, x_live_token)
    except FileRejected as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/api/documents/{did}")
def document(did: str):
    try:
        return service.detail(did)
    except KeyError:
        raise HTTPException(404, "Not found")


@app.get("/api/documents/{did}/preview")
def preview(did: str):
    d = db.get_document(did)
    if not d:
        raise HTTPException(404, "Not found")
    try:
        doc = service.doc_input(d)
    except FileRejected as e:
        raise HTTPException(422, str(e))
    return Response(doc.page_png, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


class Corrections(BaseModel):
    changes: dict[str, str | None]


@app.post("/api/documents/{did}/corrections")
def correct(did: str, body: Corrections):
    try:
        return service.correct(did, body.changes)
    except service.ActionRefused as e:
        raise HTTPException(409, str(e))


class Decision(BaseModel):
    action: str
    note: str = ""
    handling_seconds: float | None = None


@app.post("/api/documents/{did}/decision")
def decision(did: str, body: Decision):
    try:
        return service.decide(did, body.action, body.note, body.handling_seconds)
    except service.ActionRefused as e:
        raise HTTPException(409, str(e))


class ResetBody(BaseModel):
    confirm: bool = False


@app.post("/api/reset")
def reset(body: ResetBody):
    if not body.confirm:
        raise HTTPException(400, "Reset requires {\"confirm\": true}. This clears all demo state.")
    n = service.seed(reset=True)
    return {"reset": True, "seeded": n}


@app.get("/api/results")
def results():
    s = get_settings()
    f = s.data_dir / "replay" / "public_metrics.json"
    metrics = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return {"evaluation": metrics, "evaluation_status": "available" if metrics else
            "PENDING: no real evaluation run has been published yet.", "operations": service.operational_counts()}


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logging.getLogger("ledgerline").exception("Unhandled error")
    return JSONResponse(status_code=500, content={"detail": f"Internal error ({type(exc).__name__})."})


if STATIC.exists():
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
else:
    @app.get("/")
    def no_frontend():
        return {"message": "Frontend not built. Run the frontend build (see README)."}
