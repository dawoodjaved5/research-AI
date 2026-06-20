"""Root conftest.py — ensures the project root is on sys.path so that
'import app.*' works without requiring an editable install or manual PYTHONPATH."""

import sys
from pathlib import Path

# Insert the project root (the directory containing this file) at the front of
# sys.path so that pytest can always find the `app` package regardless of how
# it is invoked (e.g., plain `pytest`, `python -m pytest`, or from an IDE).
sys.path.insert(0, str(Path(__file__).parent))

import pytest
from app.config import settings

@pytest.fixture(autouse=True)
def configure_test_settings(monkeypatch):
    monkeypatch.setattr(settings, "checkpoint_db_path", ":memory:")
