"""Offline test setup. All model outputs in tests are MOCKED; passing tests say nothing about model accuracy."""
import os

import pytest

os.environ["LIVE_CALLS_ENABLED"] = "false"   # env overrides any local .env
os.environ["OPENAI_API_KEY"] = ""
os.environ["LANGFUSE_PUBLIC_KEY"] = ""
os.environ["LANGFUSE_SECRET_KEY"] = ""


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setenv("VAR_DIR", str(tmp_path))
    from app import config, telemetry
    config.get_settings.cache_clear()
    telemetry._init_done, telemetry._client = False, None
    yield
    config.get_settings.cache_clear()
