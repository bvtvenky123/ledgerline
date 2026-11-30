"""Label separation and secret exclusion (static checks)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "node_modules", ".git", "var", ".next", "out", "__pycache__", ".pytest_cache"}


def test_app_code_never_references_eval_labels():
    for p in (ROOT / "app").rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert not re.search(r"evals|golden|labels_v\d|expected_", src), p


def test_public_data_contains_no_answers():
    for p in (ROOT / "data").rglob("*.json"):
        txt = p.read_text(encoding="utf-8")
        assert '"expected' not in txt and "PENDING_HUMAN_REVIEW" not in txt, p


def test_docker_context_excludes_evals_and_env():
    di = (ROOT / ".dockerignore").read_text().splitlines()
    assert "evals" in di and ".env" in di and "tests" in di


def test_gitignore_excludes_env_and_state():
    gi = (ROOT / ".gitignore").read_text().splitlines()
    assert ".env" in gi and "var/" in gi


def test_env_example_has_no_values_for_secrets():
    for line in (ROOT / ".env.example").read_text().splitlines():
        if line.split("=")[0] in ("OPENAI_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LIVE_DEMO_TOKEN"):
            assert line.strip().endswith("="), line


def test_settings_repr_hides_secrets(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-should-not-appear")
    from app.config import Settings
    s = Settings()
    assert "sk-test-should-not-appear" not in repr(s) and s.presence_report()["OPENAI_API_KEY"] is True


def test_no_secret_like_strings_in_repo_files():
    pat = re.compile(r"sk-(proj-)?[A-Za-z0-9_\-]{24,}|sk-lf-[0-9a-f\-]{20,}|pk-lf-[0-9a-f\-]{20,}")
    for p in ROOT.rglob("*"):
        if SKIP_DIRS & set(p.parts) or not p.is_file() or p.name == ".env":
            continue
        if p.suffix.lower() in (".png", ".pdf", ".jpg", ".sqlite", ".ico", ".woff2", ".woff"):
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:
            continue
        assert not pat.search(txt), p
