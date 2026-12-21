import dataclasses
import hashlib
import json

import pandas as pd
import pytest

from lae_pipeline.export import UnpublishableSourceError, export_bundle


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


def test_languages_carry_their_macrolanguage(bundle):
    languages = {lang["iso"]: lang for lang in load(bundle, "languages.json") if lang["iso"]}
    assert languages["swh"]["macrolanguage"] == "swa"
    assert languages["khm"]["macrolanguage"] is None


def test_equate_published_with_attribution(bundle):
    languages = {lang["key"]: lang for lang in load(bundle, "languages.json")}
    assert isinstance(languages["cent1989"]["equate_ai_resources"], float)
    notice = (bundle / "NOTICE.md").read_text()
    sources = {s["source_id"]: s for s in load(bundle, "sources.json")}
    for text in (notice, sources["equate"]["citation"]):
        assert "arXiv:2602.12018" in text
    assert "CC BY-SA 4.0" in notice and "ShareAlike" in notice


def _export_with(fixture_config, built_release, tmp_path, blocked=(), empty=()):
    tables = dict(built_release.tables)
    registry = pd.read_parquet(tables["source_registry"])
    registry.loc[registry["source_id"].isin(blocked), "redistributable"] = False
    tables["source_registry"] = tmp_path / "source_registry.parquet"
    registry.to_parquet(tables["source_registry"], index=False)
    for name in empty:
        tables[name] = tmp_path / f"{name}.parquet"
        pd.DataFrame().to_parquet(tables[name], index=False)
    cfg = dataclasses.replace(fixture_config, dist_dir=tmp_path / "dist")
    return export_bundle(cfg, dataclasses.replace(built_release, tables=tables))


def test_non_redistributable_source_withheld(fixture_config, built_release, tmp_path):
    out = _export_with(fixture_config, built_release, tmp_path, blocked=("equate", "opus"))
    languages = load(out, "languages.json")
    assert all(lang["equate_ai_resources"] is None and lang["opus_pairs"] is None for lang in languages)
    withheld = load(out, "manifest.json")["withheld"]
    assert withheld["equate_ai_resources"] == withheld["opus_pairs"] == "not_licensed_for_publication"
    detail = load(out, "lang/cent1989.json")
    assert detail["equate"] is None and detail["opus_corpora"] is None


@pytest.mark.parametrize("source", ["fineweb2", "byol", "undata_pop_language", "urielplus"])
def test_export_refuses_sources_without_a_withholding_path(fixture_config, built_release, tmp_path, source):
    with pytest.raises(UnpublishableSourceError, match=source):
        _export_with(fixture_config, built_release, tmp_path, blocked=(source,))


def test_export_tolerates_empty_tables(fixture_config, built_release, tmp_path):
    out = _export_with(fixture_config, built_release, tmp_path,
                       empty=("country_population_indicator", "country_aggregates", "census_language_population"))
    countries = {c["key"]: c for c in load(out, "countries.json")}
    assert countries["KHM"]["population"] is None and countries["KHM"]["languages_total"] == 0


def test_ancestor_names_exported(bundle):
    khmer = load(bundle, "lang/cent1989.json")
    assert khmer["classification_path"][0] == "Austroasiatic"
    # The fixture keeps family rows only, so family-level ancestors are named;
    # production has every subgroup row too.
    vietnamese = load(bundle, "lang/viet1252.json")
    family_level = [r for r in vietnamese["relatives"] if r["depth"] == 1]
    assert family_level and all(r["shared_ancestor"] == "Austroasiatic" for r in family_level)


def test_publication_release_records_source_versions(fixture_config, bundle):
    releases = pd.read_parquet(fixture_config.curated_dir / "test" / "publication_releases.parquet")
    versions = json.loads(releases.iloc[-1]["source_versions"])
    assert versions["glottolog"] == "v5.4" and versions["fineweb2"] == fixture_config.fineweb2_commit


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


def test_non_default_missing_reasons_exported(bundle):
    manifest = load(bundle, "manifest.json")
    assert manifest["default_missing_reason"] == "no_observation"
    english = load(bundle, "lang/stan1293.json")
    # English has models but no recorded date: the default reason, so not repeated.
    assert english["equate"]["models_earliest_date"] is None
    assert "models_earliest_date" not in english.get("equate_missing", {})


def test_failed_export_keeps_previous_bundle(fixture_config, built_release, tmp_path, monkeypatch):
    cfg = dataclasses.replace(fixture_config, dist_dir=tmp_path / "dist")
    first = export_bundle(cfg, built_release)
    original = (first / "manifest.json").read_text()

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("lae_pipeline.export._write_language_details", boom)
    with pytest.raises(OSError):
        export_bundle(cfg, built_release)
    assert (first / "manifest.json").read_text() == original


def test_no_models_reason_survives_export(fixture_config, built_release, tmp_path):
    observations = pd.read_parquet(built_release.tables["indicator_observations"])
    target = (observations["language_key"] == "cent1989") & (
        observations["indicator_id"] == "equate_models_earliest_date")
    observations.loc[target, ["value_text", "missing_reason"]] = [None, "no_models"]
    patched = tmp_path / "indicator_observations.parquet"
    observations.to_parquet(patched, index=False)
    release = dataclasses.replace(built_release, tables={**built_release.tables, "indicator_observations": patched})
    out = export_bundle(dataclasses.replace(fixture_config, dist_dir=tmp_path / "dist"), release)
    khmer = load(out, "lang/cent1989.json")
    assert khmer["equate"]["models_earliest_date"] is None
    assert khmer["equate_missing"] == {"models_earliest_date": "no_models"}


def test_release_recorded_only_after_promotion(fixture_config, built_release, tmp_path, monkeypatch):
    cfg = dataclasses.replace(fixture_config, dist_dir=tmp_path / "dist",
                              curated_dir=tmp_path / "curated")
    history = cfg.curated_dir / built_release.release_id / "publication_releases.parquet"
    good = export_bundle(cfg, built_release)
    history.unlink()
    real_rename = type(tmp_path).rename

    def failing_rename(self, target):
        if self.name == "data.staging":
            raise PermissionError("read-only target")
        return real_rename(self, target)

    monkeypatch.setattr(type(tmp_path), "rename", failing_rename)
    with pytest.raises(PermissionError):
        export_bundle(cfg, built_release)
    assert not history.exists()
    assert (good / "manifest.json").exists()  # the previous bundle is restored


def test_bundle_json_is_strict(bundle):
    # Browsers' JSON.parse rejects NaN/Infinity; pandas nulls must not leak as NaN.
    def reject(name):
        raise ValueError(name)

    for path in bundle.rglob("*.json"):
        json.loads(path.read_text(), parse_constant=reject)
