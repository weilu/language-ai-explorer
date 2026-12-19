import dataclasses
import json
import shutil

import pandas as pd
import pytest

from lae_pipeline.aggregate import aggregate_geographies
from lae_pipeline.build import TABLES, BuildResult, _observation_frame, _registry, build
from lae_pipeline.models import ClassificationRecord, CountryLanguageRecord, CountryRecord, IndicatorObservation



def country(key, region):
    return CountryRecord(key, key[:2], key, region, region, "r")


def classification(key, tier):
    return ClassificationRecord(key, tier, None, None, "m", "r", tier != "unknown", None)


def test_region_counts_distinct_languages():
    countries = [country("AAA", "R1"), country("BBB", "R1")]
    links = [CountryLanguageRecord("AAA", "eng", "glottolog", "glottolog"),
             CountryLanguageRecord("BBB", "eng", "glottolog", "glottolog"),
             CountryLanguageRecord("BBB", "xyz", "glottolog", "glottolog")]
    aggregates = aggregate_geographies(links, countries, [classification("eng", "high"),
                                                           classification("xyz", "unknown")])
    region = [a for a in aggregates if a.geo_type == "region"][0]
    assert (region.geo_key, region.languages_total, region.languages_unknown) == ("R1", 2, 1)


def test_low_share_denominator_excludes_unknown():
    countries = [country("AAA", "R1")]
    links = [CountryLanguageRecord("AAA", k, "glottolog", "glottolog") for k in ("a", "b", "c", "d")]
    tiers = [classification("a", "very_low"), classification("b", "low"),
             classification("c", "high"), classification("d", "unknown")]
    [aaa] = [a for a in aggregate_geographies(links, countries, tiers) if a.geo_type == "country"]
    assert (aaa.languages_known, aaa.languages_low_or_very_low) == (3, 2)
    assert aaa.low_share == 2 / 3
    assert aaa.tier_counts == {"very_low": 1, "low": 1, "medium": 0, "high": 1, "unknown": 1}


def test_no_known_languages_gives_no_share():
    [aaa] = [a for a in aggregate_geographies(
        [CountryLanguageRecord("AAA", "d", "glottolog", "glottolog")], [country("AAA", "R1")],
        [classification("d", "unknown")]) if a.geo_type == "country"]
    assert aaa.low_share is None


def test_build_writes_all_tables(built_release):
    assert set(built_release.tables) == set(TABLES)
    for name in TABLES:
        assert not pd.read_parquet(built_release.tables[name]).empty, name


def test_built_tables_are_consistent(built_release):
    languages = pd.read_parquet(built_release.tables["languages"])
    classified = pd.read_parquet(built_release.tables["language_classification"])
    assert set(classified["language_key"]) == set(languages.loc[languages["in_scope"], "language_key"])
    observations = pd.read_parquet(built_release.tables["indicator_observations"])
    assert {"value_num", "value_text"} <= set(observations.columns)
    registry = pd.read_parquet(built_release.tables["source_registry"]).set_index("source_id")
    assert registry.loc["equate", "license"] == "CC BY-SA 4.0"
    assert "arXiv:2602.12018" in registry.loc["equate", "citation"]
    assert built_release.qa_count == len(pd.read_parquet(built_release.tables["qa_issues"]))


def test_registry_reads_object_manifests_and_fingerprints_all_files(fixture_config, tmp_path):
    raw = tmp_path / "raw"
    shutil.copytree(fixture_config.raw_dir, raw)
    (raw / "equate" / "_fetch.json").write_text(json.dumps({"provided_at": "2026-12-19", "file": "x.csv"}))
    cfg = dataclasses.replace(fixture_config, raw_dir=raw, manual_dir=raw)
    before = {e.source_id: e for e in _registry(cfg)}
    assert before["equate"].retrieved_at == "2026-12-19"
    (raw / "opus" / "2026-12-19" / "pairs" / "km.json").write_text('{"corpora": []}')
    (raw / "glottolog" / "v5.4" / "names.csv").write_text("ID,Language_ID,Name,Provider,lang\n")
    after = {e.source_id: e for e in _registry(cfg)}
    assert after["opus"].sha256 != before["opus"].sha256
    assert after["glottolog"].sha256 != before["glottolog"].sha256


def test_provenance_columns(built_release):
    for name in ("country_aggregates", "region_aggregates", "country_population_indicator"):
        assert (pd.read_parquet(built_release.tables[name])["release_id"] == "test").all(), name
    census = pd.read_parquet(built_release.tables["census_language_population"])
    assert (census["source_id"] == "undata_pop_language").all()


def test_crosswalk_change_changes_census_fingerprint(fixture_config, tmp_path):
    reference = tmp_path / "reference"
    shutil.copytree(fixture_config.reference_dir, reference)
    cfg = dataclasses.replace(fixture_config, reference_dir=reference)
    before = {e.source_id: e.sha256 for e in _registry(cfg)}["undata_pop_language"]
    with (reference / "census_language_crosswalk.csv").open("a") as f:
        f.write("KHM,Phnong,xxxx1234,test,\n")
    assert {e.source_id: e.sha256 for e in _registry(cfg)}["undata_pop_language"] != before


def test_failed_rebuild_keeps_previous_tables(fixture_config, tmp_path, monkeypatch):
    reference = tmp_path / "reference"
    shutil.copytree(fixture_config.reference_dir, reference)
    cfg = dataclasses.replace(fixture_config, curated_dir=tmp_path / "curated", reference_dir=reference)
    first = build(cfg)
    before = {name: path.read_bytes() for name, path in first.tables.items()}
    # Different inputs, so a partially overwritten release would differ byte-wise.
    with (reference / "census_language_crosswalk.csv").open("a") as f:
        f.write("KHM,Phnong,xxxx1234,test,\n")
    real = pd.DataFrame.to_parquet
    calls = {"n": 0}

    def flaky(self, path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 5:
            raise OSError("disk full")
        return real(self, path, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", flaky)
    with pytest.raises(OSError):
        build(cfg)
    monkeypatch.undo()
    assert {name: path.read_bytes() for name, path in first.tables.items()} == before


def test_rebuild_keeps_history_after_interrupted_promotion(fixture_config, tmp_path):
    cfg = dataclasses.replace(fixture_config, curated_dir=tmp_path / "curated")
    first = build(cfg)
    history = first.tables["qa_issues"].parent / "publication_releases.parquet"
    pd.DataFrame([{"release_id": "test", "publish_status": "exported"}]).to_parquet(history)
    release_dir = history.parent
    release_dir.rename(release_dir.with_name(release_dir.name + ".previous"))  # simulated crash
    build(cfg)
    assert pd.read_parquet(history)["publish_status"].tolist() == ["exported"]


def test_observation_value_columns_have_stable_types():
    from_numeric = _observation_frame([IndicatorObservation("a", "x", 1.0, "u", None, "s", "r", None, "m")])
    from_missing = _observation_frame([IndicatorObservation("a", "x", None, "u", None, "s", "r", "no_observation", "m")])
    for df in (from_numeric, from_missing):
        assert str(df["value_text"].dtype) == "string" and str(df["value_num"].dtype) == "float64"


def test_load_recovers_interrupted_promotion(fixture_config, tmp_path):
    cfg = dataclasses.replace(fixture_config, curated_dir=tmp_path / "curated")
    first = build(cfg)
    release_dir = first.tables["qa_issues"].parent
    release_dir.rename(release_dir.with_name(release_dir.name + ".previous"))
    assert BuildResult.load(cfg).qa_count == first.qa_count
