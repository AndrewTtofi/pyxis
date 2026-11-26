import json
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path(__file__).resolve().parents[2] / "fixtures"


def load_fixture(relative_path: str) -> Any:
    """Load a JSON file from api/fixtures/."""
    return json.loads((FIXTURES_DIR / relative_path).read_text(encoding="utf-8"))
