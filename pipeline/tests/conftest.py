from pathlib import Path

import pytest

from lae_pipeline.harmonize import build_languages
from lae_pipeline.sources.glottolog import load_glottolog

FIXTURES = Path(__file__).parent / "fixtures"
RELEASE_ID = "test"


@pytest.fixture(scope="session")
def fixture_raw_dir() -> Path:
    return FIXTURES


@pytest.fixture(scope="session")
def glottolog(fixture_raw_dir):
    return load_glottolog(fixture_raw_dir, "v5.4")


@pytest.fixture(scope="session")
def languages(glottolog):
    records, _ = build_languages(glottolog, RELEASE_ID)
    return records


@pytest.fixture(scope="session")
def countries(fixture_raw_dir):
    from lae_pipeline.sources.worldbank import load_worldbank_countries
    return load_worldbank_countries(fixture_raw_dir, "2026-12-19")
