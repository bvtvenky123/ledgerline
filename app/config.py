"""Single configuration module. Every environment variable is read here and nowhere else.

Secrets are held as SecretStr so they never appear in reprs, logs or API responses.
"""
from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- OpenAI (application credential; never the Claude subscription) ---
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-6-luna"
    openai_judge_model: str = "gpt-6-luna"
    openai_reasoning_effort: str = "low"  # none|low|medium|high ; bounded for cost
    extraction_prompt_version: str = "extract-v1"  # see app/extract.py PROMPTS; runs record version + hash
    openai_timeout_s: float = 60.0
    max_output_tokens: int = 4000  # hard cap per extraction call (includes reasoning tokens)
    judge_max_output_tokens: int = 1500
    max_retries: int = 1  # our own bounded retry loop; SDK retries disabled
    max_concurrency: int = 2

    # --- Langfuse (optional; failures never lose local results) ---
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str = "https://us.cloud.langfuse.com"

    # --- Budget / live mode ---
    live_calls_enabled: bool = False
    budget_ceiling_usd: Decimal = Decimal("2.00")
    live_demo_token: SecretStr | None = None
    live_max_docs_per_hour: int = 10
    app_mode: str = "replay"  # replay | live

    # --- Routing thresholds (heuristic, NOT statistically calibrated) ---
    min_model_confidence: float = 0.85
    vendor_match_threshold: float = 90.0
    invoice_number_dup_threshold: float = 90.0
    money_tolerance: Decimal = Decimal("0.01")

    # --- Upload limits (enforced server-side) ---
    max_upload_bytes: int = 5 * 1024 * 1024
    max_pdf_pages: int = 1
    max_image_side_px: int = 4000
    min_image_side_px: int = 300

    # --- Paths ---
    data_dir: Path = ROOT / "data"
    var_dir: Path = ROOT / "var"
    port: int = 8000

    @property
    def db_path(self) -> Path:
        return self.var_dir / "ledgerline.sqlite"

    @property
    def ledger_path(self) -> Path:
        return self.var_dir / "spend_ledger.sqlite"

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    def presence_report(self) -> dict[str, bool]:
        """Which credentials are present — booleans only, never values."""
        return {
            "OPENAI_API_KEY": bool(self.openai_api_key and self.openai_api_key.get_secret_value()),
            "LANGFUSE_PUBLIC_KEY": bool(self.langfuse_public_key and self.langfuse_public_key.get_secret_value()),
            "LANGFUSE_SECRET_KEY": bool(self.langfuse_secret_key and self.langfuse_secret_key.get_secret_value()),
            "LIVE_DEMO_TOKEN": bool(self.live_demo_token and self.live_demo_token.get_secret_value()),
        }


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.var_dir.mkdir(parents=True, exist_ok=True)
    return s
