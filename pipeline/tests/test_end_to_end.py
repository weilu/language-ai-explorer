import dataclasses
import hashlib
import json

import pandas as pd
import pytest

from lae_pipeline.export import export_bundle


@pytest.fixture(scope="module")
def bundle(fixture_config, built_release):
    return export_bundle(fixture_config, built_release)


def load(bundle, name):
    return json.loads((bundle / name).read_text())


def test_manifest_checksums_match_files(bundle):
    manifest = load(bundle, "manifest.json")
    assert (manifest["mode"], manifest["schema_version"], manifest["release_id"]) == ("fixture", "1", "test")
    assert "languages.json" in manifest["files"]
    for rel, digest in manifest["files"].items():
        assert hashlib.sha256((bundle / rel).read_bytes()).hexdigest() == digest, rel


def test_languages_json_shape(bundle):
    languages = {lang["key"]: lang for lang in load(bundle, "languages.json")}
    khmer = languages["cent1989"]
    assert (khmer["name"], khmer["iso"], khmer["family"], khmer["tier"]) == ("Central Khmer", "khm", "Austroasiatic", "low")
    assert set(khmer["countries"]) == {"KHM", "LAO", "THA", "VNM"}
    assert isinstance(khmer["words"], int) and isinstance(khmer["speakers"], int)
    assert "cent2045" not in languages  # extinct, out of scope
    assert languages["haus1257"]["unplotted_reason"] == "no_speaker_estimate"


def test_equate_published_with_attribution(bundle):
    languages = {lang["key"]: lang for lang in load(bundle, "languages.json")}
    assert isinstance(languages["cent1989"]["equate_ai_resources"], float)
    notice = (bundle / "NOTICE.md").read_text()
    sources = {s["source_id"]: s for s in load(bundle, "sources.json")}
    for text in (notice, sources["equate"]["citation"]):
        assert "arXiv:2602.12018" in text
    assert "CC BY-SA 4.0" in notice and "ShareAlike" in notice


def test_non_redistributable_source_withheld(fixture_config, built_release, tmp_path):
    registry = pd.read_parquet(built_release.tables["source_registry"])
    registry.loc[registry["source_id"] == "equate", "redistributable"] = False
    patched = tmp_path / "source_registry.parquet"
    registry.to_parquet(patched, index=False)
    release = dataclasses.replace(built_release, tables={**built_release.tables, "source_registry": patched})
    cfg = dataclasses.replace(fixture_config, dist_dir=tmp_path / "dist")
    out = export_bundle(cfg, release)
    assert all(lang["equate_ai_resources"] is None for lang in load(out, "languages.json"))
    assert load(out, "manifest.json")["withheld"]["equate_ai_resources"] == "not_licensed_for_publication"
    detail = load(out, "lang/cent1989.json")
    assert detail["equate"] is None


def test_language_detail_files_for_every_language(bundle):
    keys = {lang["key"] for lang in load(bundle, "languages.json")}
    files = {p.stem for p in (bundle / "lang").glob("*.json")}
    assert files == keys
    assert max(p.stat().st_size for p in (bundle / "lang").glob("*.json")) < 50_000
    vietnamese = load(bundle, "lang/viet1252.json")
    assert vietnamese["similarity"]["genetic"]
    assert {"key", "name", "distance", "shared_features", "total_features"} <= set(vietnamese["similarity"]["genetic"][0])
    assert any(r["key"] == "muon1246" for r in vietnamese["relatives"])


def test_countries_and_population(bundle):
    countries = {c["key"]: c for c in load(bundle, "countries.json")}
    cambodia = countries["KHM"]
    assert (cambodia["region_name"], cambodia["population"]["census_year"]) == ("East Asia & Pacific", 2019)
    assert countries["CAN"]["population"]["status"] == "not_mutually_exclusive"
    regions = {r["key"]: r for r in load(bundle, "regions.json")}
    assert "KHM" in regions[cambodia["region_code"]]["countries"]


def test_no_composite_equate_fields_anywhere(bundle):
    for path in bundle.rglob("*"):
        if path.is_file():
            text = path.read_text()
            for field in ("Overall_Readiness_Score", "socioeconomic_readiness", "infrastructural_readiness"):
                assert field not in text, (path, field)
