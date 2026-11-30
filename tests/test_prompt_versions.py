"""Prompt versioning: extract-v1 must stay byte-identical (its hash is recorded in saved runs), and
extract-v2 must differ from it by exactly one added instruction line."""
import difflib

import app.extract as e


def test_v1_prompt_hash_pinned():
    assert e.prompt_hash(e.PROMPT_V1) == "943c60ee67849c97"


def test_default_is_v1():
    assert e.PROMPT_VERSION == "extract-v1" and e.SYSTEM_PROMPT == e.PROMPT_V1


def test_v2_is_v1_plus_one_bank_line():
    diff = [l for l in difflib.ndiff(e.PROMPT_V1.splitlines(), e.PROMPT_V2.splitlines()) if l[:2] in ("+ ", "- ")]
    assert len(diff) == 1 and diff[0].startswith("+ - Bank identifiers")
    assert "character by character" in diff[0] and "never guess missing characters" in diff[0]
