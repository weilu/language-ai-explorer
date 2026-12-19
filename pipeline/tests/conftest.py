from pathlib import Path

import pytest

from lae_pipeline.build import build
from lae_pipeline.classify import classify_languages
from lae_pipeline.config import PipelineConfig
from lae_pipeline.harmonize import build_languages
from lae_pipeline.sources.byol import load_byol
from lae_pipeline.sources.fineweb2 import load_fineweb2
from lae_pipeline.sources.glottolog import load_glottolog
from lae_pipeline.sources.iso639 import load_iso639
from lae_pipeline.sources.worldbank import load_worldbank_countries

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
    return load_worldbank_countries(fixture_raw_dir, "2026-12-19")


FINEWEB2_COMMIT = "d0defb24f193bb9a5a11b8b14524a03c4858e1b6"
BYOL_COMMIT = "54c7597b9588a55ed5a586723095c6f522458b36"


@pytest.fixture(scope="session")
def fineweb2(fixture_raw_dir):
    return load_fineweb2(fixture_raw_dir, FINEWEB2_COMMIT)


@pytest.fixture(scope="session")
def byol(fixture_raw_dir):
    return load_byol(fixture_raw_dir, BYOL_COMMIT)


@pytest.fixture(scope="session")
def iso639(fixture_raw_dir):
    return load_iso639(fixture_raw_dir, "2026-12-19")


@pytest.fixture(scope="session")
def classified(languages, fineweb2, byol, iso639):
    return classify_languages(languages, fineweb2, byol, iso639, RELEASE_ID)


@pytest.fixture(scope="session")
def fixture_config(tmp_path_factory) -> PipelineConfig:
    out = tmp_path_factory.mktemp("out")
    return PipelineConfig(release_id=RELEASE_ID, snapshot_date="2026-12-19", mode="fixture",
                          raw_dir=FIXTURES, manual_dir=FIXTURES, reference_dir=FIXTURES / "reference",
                          curated_dir=out / "curated", dist_dir=out / "dist")


@pytest.fixture(scope="session")
def built_release(fixture_config):
    return build(fixture_config)
