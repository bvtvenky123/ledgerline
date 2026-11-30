"""Langfuse tracing that can never break the pipeline.

If keys are missing, the SDK is unavailable, or any telemetry call raises, everything degrades to no-ops
and local results are still written. Page images are NOT sent to Langfuse; only metadata and JSON outputs.
"""
from __future__ import annotations

import contextvars
import logging
import threading
from contextlib import contextmanager
from typing import Any, Callable, TypeVar

from .config import get_settings

log = logging.getLogger("ledgerline.telemetry")
_client = None
_init_done = False
_errors = 0
_lock = threading.Lock()
_test_span_exporter = None  # tests only: in-memory OTel exporter instead of the network
T = TypeVar("T")


def client():
    """Thread-safe, initialise-once Langfuse client.

    Fixes a cold-start race seen in run 20261130T034742Z (reproduced): the old version marked init as done
    *before* the client existed, so a concurrent worker got None (no root span -> missing/orphaned traces).
    Also closes a suspected (not independently reproduced) race: the lazy `import langfuse` (which imports
    httpx) ran inside a worker while openai 3.60 inspects sys.modules['httpx'] in another worker.
    """
    global _client, _init_done
    if _init_done:
        return _client
    with _lock:
        if _init_done:
            return _client
        s = get_settings()
        if s.langfuse_enabled:
            try:
                from langfuse import Langfuse
                kw = dict(public_key=s.langfuse_public_key.get_secret_value(),
                          secret_key=s.langfuse_secret_key.get_secret_value(),
                          base_url=s.langfuse_base_url, environment="ledgerline-demo")
                if _test_span_exporter is not None:
                    kw["span_exporter"] = _test_span_exporter
                _client = Langfuse(**kw)
            except Exception as e:  # never propagate
                log.warning("Langfuse init failed: %s", type(e).__name__)
                _client = None
        _init_done = True  # only after the client (or None) is fully settled
    return _client


def warm_up():
    """Call on the main thread before starting worker threads or serving requests.

    Fully imports httpx (used by langfuse; openai 3.60 inspects it if loaded) and builds the telemetry
    client, so no worker ever performs a first-time import or init concurrently with another.
    """
    try:
        import httpx  # noqa: F401
    except Exception:
        pass
    client()


def isolated(fn: Callable[..., T]) -> Callable[..., T]:
    """Run each call in a fresh, empty contextvars context so a document's trace can never inherit an
    OpenTelemetry parent from whatever a reused worker thread ran before."""
    def run(*a, **kw):
        return contextvars.Context().run(fn, *a, **kw)
    return run


class SafeObs:
    def __init__(self, obs=None):
        self._o = obs

    def update(self, **kw):
        global _errors
        if self._o is None:
            return
        try:
            self._o.update(**kw)
        except Exception as e:
            _errors += 1
            log.warning("Langfuse update failed: %s", type(e).__name__)


@contextmanager
def span(name: str, as_type: str = "span", **kw: Any):
    global _errors
    c = client()
    cm = obs = None
    if c is not None:
        try:
            cm = c.start_as_current_observation(name=name, as_type=as_type, **kw)
            obs = cm.__enter__()
        except Exception as e:
            _errors += 1
            log.warning("Langfuse span start failed: %s", type(e).__name__)
            cm = obs = None
    try:
        yield SafeObs(obs)
    finally:
        if cm is not None:
            try:
                cm.__exit__(None, None, None)
            except Exception:
                _errors += 1


def current_trace_id() -> str | None:
    c = client()
    if c is None:
        return None
    try:
        return c.get_current_trace_id()
    except Exception:
        return None


def score(trace_id: str | None, name: str, value: float | str, comment: str | None = None):
    global _errors
    c = client()
    if c is None or not trace_id:
        return
    try:
        c.create_score(trace_id=trace_id, name=name, value=value, comment=comment)
    except Exception as e:
        _errors += 1
        log.warning("Langfuse score failed: %s", type(e).__name__)


def flush():
    c = client()
    if c is None:
        return
    try:
        c.flush()
    except Exception as e:
        log.warning("Langfuse flush failed: %s", type(e).__name__)


def trace_url(trace_id: str | None) -> str | None:
    c = client()
    if c is None or not trace_id:
        return None
    try:
        return c.get_trace_url(trace_id=trace_id)
    except Exception:
        return None


def error_count() -> int:
    return _errors
