"""Nadaje testom znacznik poziomu piramidy na podstawie katalogu."""

from pathlib import Path

import pytest

ROOT = Path(__file__).parent


def pytest_collection_modifyitems(items):
    for item in items:
        level = Path(item.path).relative_to(ROOT).parts[0]
        item.add_marker(getattr(pytest.mark, level))
