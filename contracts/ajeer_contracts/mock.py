"""Mock mode helper. Every service returns these fixtures when MOCK=true."""

import json
from functools import lru_cache
from pathlib import Path

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


@lru_cache
def load_fixture(name: str) -> dict:
    """load_fixture("vision/inspect.json") -> parsed JSON."""
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))
