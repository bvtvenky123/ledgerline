"""One bounded pipeline: validate file -> ONE extraction call -> evidence -> deterministic checks -> route.

No loops, no tool use, no agent planning. Every failure becomes a visible ERROR/REVIEW record.
The pipeline receives only the document and reference fixtures; it has no access to evaluation labels.
"""
from __future__ import annotations

import time

from . import telemetry
from .evidence import ground
from .extract import Extractor
from .files import DocumentInput
from .schemas import Finding, PipelineResult, Route, Severity
from .validate import decide_route, normalize, run_checks

PIPELINE_VERSION = "pipeline-v2"  # v2: rules-v2 (bank identifiers checked against PDF source text)


def process(doc: DocumentInput, fixtures: dict, extractor: Extractor, extra_prior: list[dict] | None = None,
            run_ref: str | None = None, case_ref: str | None = None) -> PipelineResult:
    t0 = time.perf_counter()
    with telemetry.span("ledgerline.process", input={"sha256": doc.sha256[:16], "media_type": doc.media_type,
                                                     "case": case_ref, "run": run_ref},
                        metadata={"pipeline_version": PIPELINE_VERSION}) as root:
        trace_id = telemetry.current_trace_id()
        res = _process(doc, fixtures, extractor, extra_prior)
        res.trace_id = trace_id
        res.pipeline_latency_ms = (time.perf_counter() - t0) * 1000
        root.update(output={"route": res.route.value, "findings": [f.code for f in res.findings],
                            "duplicate": res.duplicate},
                    metadata={"model": res.meta.model_id, "prompt_hash": res.meta.prompt_hash,
                              "source": res.meta.source, "pipeline_version": PIPELINE_VERSION},
                    level="ERROR" if res.route == Route.ERROR else "DEFAULT")
    return res


def _process(doc, fixtures, extractor, extra_prior) -> PipelineResult:
    with telemetry.span("extraction", as_type="generation") as g:
        out = extractor.extract(doc)
        m = out.meta
        g.update(model=m.model_id, output=out.raw, version=m.prompt_hash,
                 usage_details={"input": m.input_tokens or 0, "output": m.output_tokens or 0},
                 cost_details={"total": float(m.cost_usd)} if m.cost_usd is not None else None,
                 metadata={"prompt_version": m.prompt_version, "latency_ms": m.latency_ms, "retries": m.retries,
                           "source": m.source, "invalid_schema": m.invalid_schema},
                 level="ERROR" if m.error else "DEFAULT", status_message=m.error)
    if out.parsed is None:
        code = "INVALID_SCHEMA" if m.invalid_schema else "EXTRACTION_FAILED"
        f = Finding(code=code, severity=Severity.BLOCK, message=m.error or "Extraction failed.")
        route, reasons = decide_route([f], error=True)
        return PipelineResult(document_sha256=doc.sha256, media_type=doc.media_type, invoice=None,
                              raw_extraction=None, findings=[f], route=route, route_reasons=reasons, meta=m,
                              pipeline_version=PIPELINE_VERSION)
    try:
        with telemetry.span("normalize_and_evidence") as sp:
            inv, nfind = normalize(out.parsed)
            evidence = ground(doc, out.parsed, inv)
            sp.update(output={"evidence": {e.field: e.status for e in evidence}})
        with telemetry.span("validation_duplicates_routing") as sp:
            findings, vid, dup = run_checks(inv, out.parsed, evidence, fixtures, doc.text_layer, extra_prior)
            findings = nfind + findings
            route, reasons = decide_route(findings)
            sp.update(output={"route": route.value, "findings": [x.code for x in findings], "vendor_id": vid,
                              "duplicate": dup})
    except Exception as e:  # visible error record, never a silent drop
        f = Finding(code="PIPELINE_ERROR", severity=Severity.BLOCK, message=f"{type(e).__name__}: {str(e)[:200]}")
        route, reasons = decide_route([f], error=True)
        return PipelineResult(document_sha256=doc.sha256, media_type=doc.media_type, invoice=None,
                              raw_extraction=out.raw, findings=[f], route=route, route_reasons=reasons, meta=m,
                              pipeline_version=PIPELINE_VERSION)
    return PipelineResult(document_sha256=doc.sha256, media_type=doc.media_type, invoice=inv, raw_extraction=out.raw,
                          evidence=evidence, findings=findings, route=route, route_reasons=reasons, vendor_id=vid,
                          duplicate=dup, meta=m, pipeline_version=PIPELINE_VERSION)


def revalidate(doc: DocumentInput, raw: dict, corrections: dict, fixtures: dict, extra_prior=None):
    """Apply human corrections to the original raw extraction and rerun deterministic checks.
    Corrected fields are evidenced by the human reviewer (status 'verified', method 'human_review')."""
    from .schemas import EvidenceRecord, ModelExtraction
    data = dict(raw)
    data.update({k: v for k, v in corrections.items()})
    ext = ModelExtraction.model_validate(data)
    inv, nfind = normalize(ext)
    evidence = ground(doc, ext, inv)
    for i, e in enumerate(evidence):
        if e.field in corrections:
            evidence[i] = EvidenceRecord(field=e.field, quote=str(corrections[e.field]), status="verified",
                                         method="human_review")
    findings, vid, dup = run_checks(inv, ext, evidence, fixtures, doc.text_layer, extra_prior)
    findings = nfind + findings
    route, reasons = decide_route(findings)
    return inv, evidence, findings, route, reasons, vid, dup
