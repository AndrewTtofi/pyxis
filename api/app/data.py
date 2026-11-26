import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_data(relative_path: str) -> Any:
    """Load a JSON file from api/data/ (mocked datasets: VAT calendar, footfall)."""
    return json.loads((DATA_DIR / relative_path).read_text(encoding="utf-8"))
