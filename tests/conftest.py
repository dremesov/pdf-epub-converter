"""Test configuration and shared fixtures."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# Default test fixture path (can be overridden via env var)
DEFAULT_FIXTURE = Path(
    "/Users/dvremezov/Library/CloudStorage/"
    "Nextcloud-dmitry@cloud․remesov․ru/Documents/Books/"
    "Learning_Domain_Driven_Design_Aligning_Software_Architecture_and.pdf"
)

FIXTURE_ENV = "PDF2EPUB_TEST_FIXTURE"


def get_test_fixture() -> Path | None:
    """Get the test PDF fixture path, or None if not available."""
    env_path = os.environ.get(FIXTURE_ENV)
    if env_path:
        p = Path(env_path)
        return p if p.exists() else None
    if DEFAULT_FIXTURE.exists():
        return DEFAULT_FIXTURE
    return None


@pytest.fixture
def test_pdf() -> Path:
    """Provide the test PDF fixture, skip if not available."""
    fixture = get_test_fixture()
    if fixture is None:
        pytest.skip("No test PDF fixture available. Set PDF2EPUB_TEST_FIXTURE env var.")
    return fixture
