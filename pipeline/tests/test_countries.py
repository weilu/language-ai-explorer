import dataclasses
import json

import pytest
import requests
import responses

from lae_pipeline.config import PipelineConfig
from lae_pipeline.harmonize import build_country_languages
from lae_pipeline.models import CountryRecord
from lae_pipeline.schema import SourceSchemaError
from lae_pipeline.sources.worldbank import WB_URL, fetch_worldbank_countries, load_worldbank_countries

RELEASE_ID = "test"


def test_aggregates_excluded_and_region_names_stripped(countries):
    keys = {c.country_key: c for c in countries}
    assert "AFE" not in keys
    cambodia = keys["KHM"]
    assert (cambodia.iso2, cambodia.name) == ("KH", "Cambodia")
    assert cambodia.wb_region_name == "East Asia & Pacific"
    assert cambodia.region_version == "2026-12-19"


def test_multi_country_language(glottolog, languages, countries):
    links, _ = build_country_languages(glottolog, languages, countries, RELEASE_ID)
    khmer = {link.country_key for link in links if link.language_key == "cent1989"}
    assert khmer == {"KHM", "LAO", "THA", "VNM"}


def test_unknown_iso2_goes_to_qa(glottolog, languages, countries):
    links, qa = build_country_languages(glottolog, languages, countries, RELEASE_ID)
    cook = [i for i in qa if i.identifier == "stan1293:CK"]
    assert len(cook) == 1 and cook[0].issue_type == "country_not_in_wb_list"
    assert all(link.country_key != "CK" for link in links)


def test_taiwan_is_added_because_the_api_omits_it(countries):
    taiwan = {c.country_key: c for c in countries}["TWN"]
    assert (taiwan.iso2, taiwan.name, taiwan.wb_region_code) == ("TW", "Taiwan, China", "EAS")
    assert taiwan.region_version == "2026-12-19"


def test_territories_map_to_the_economy_that_includes_them(glottolog, languages, countries):
    languages_df = glottolog.languages.copy()
    languages_df.loc[languages_df["ID"] == "cent1989", "Countries"] = "GP;MQ;JE;GG;TW"
    tables = dataclasses.replace(glottolog, languages=languages_df)
    channel_islands = CountryRecord("CHI", "JG", "Channel Islands", "ECS", "Europe & Central Asia", "2026-12-19")
    links, qa = build_country_languages(tables, languages, [*countries, channel_islands], RELEASE_ID)
    khmer = [link for link in links if link.language_key == "cent1989"]
    assert sorted(link.country_key for link in khmer) == ["CHI", "FRA", "TWN"]
    assert {link.association_type for link in khmer} == {"glottolog_territory", "glottolog"}
    assert not [i for i in qa if i.identifier.startswith("cent1989:")]


def test_out_of_scope_languages_have_no_links(glottolog, languages, countries):
    links, _ = build_country_languages(glottolog, languages, countries, RELEASE_ID)
    assert all(link.language_key != "cent2045" for link in links)  # extinct Jalaa, NG


@responses.activate
def test_fetch_follows_pages(tmp_path):
    responses.get(WB_URL, match=[responses.matchers.query_param_matcher(
        {"format": "json", "per_page": "400", "page": "1"})],
        json=[{"page": 1, "pages": 2, "total": 2}, [{"id": "AAA"}]])
    responses.get(WB_URL, match=[responses.matchers.query_param_matcher(
        {"format": "json", "per_page": "400", "page": "2"})],
        json=[{"page": 2, "pages": 2, "total": 2}, [{"id": "BBB"}]])
    cfg = PipelineConfig(raw_dir=tmp_path, snapshot_date="2026-12-19")
    fetch_worldbank_countries(requests.Session(), cfg)
    meta, rows = json.loads((tmp_path / "worldbank" / "2026-12-19" / "countries.json").read_text())
    assert [r["id"] for r in rows] == ["AAA", "BBB"]
    assert meta["total"] == 2


def test_schema_guard_checks_nested_region_on_every_row(tmp_path):
    rows = [{"id": "KHM", "iso2Code": "KH", "name": "Cambodia", "region": {"id": "EAS", "value": "East Asia"}},
            {"id": "LAO", "iso2Code": "LA", "name": "Lao PDR", "region": {"id": "EAS"}}]
    path = tmp_path / "worldbank" / "r" / "countries.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([{"pages": 1}, rows]))
    with pytest.raises(SourceSchemaError, match=r"worldbank.*region\.value"):
        load_worldbank_countries(tmp_path, "r")


@responses.activate
def test_refetch_failure_keeps_previous_snapshot(tmp_path, monkeypatch):
    responses.get(WB_URL, json=[{"page": 1, "pages": 1, "total": 1}, [{"id": "AAA"}]])
    cfg = PipelineConfig(raw_dir=tmp_path, snapshot_date="r")
    fetch_worldbank_countries(requests.Session(), cfg)
    snapshot = tmp_path / "worldbank" / "r" / "countries.json"
    original = snapshot.read_text()

    def fail_midway(self, data, *args, **kwargs):
        self.open("w").close()
        raise OSError("disk full")

    monkeypatch.setattr("pathlib.Path.write_text", fail_midway)
    with pytest.raises(OSError):
        fetch_worldbank_countries(requests.Session(), cfg)
    monkeypatch.undo()
    assert snapshot.read_text() == original


@responses.activate
def test_fetch_records_merged_snapshot_in_manifest(tmp_path):
    responses.get(WB_URL, json=[{"page": 1, "pages": 1, "total": 1}, [{"id": "AAA"}]])
    fetch_worldbank_countries(requests.Session(), PipelineConfig(raw_dir=tmp_path, snapshot_date="r"))
    manifest = json.loads((tmp_path / "worldbank" / "r" / "_fetch.json").read_text())
    entry = {e["file_path"]: e for e in manifest}["countries.json"]
    assert entry["retrieved_at"] and entry["source_id"] == "worldbank"


@responses.activate
def test_cached_refetch_keeps_retrieval_time(tmp_path):
    responses.get(WB_URL, json=[{"page": 1, "pages": 1, "total": 1}, [{"id": "AAA"}]])
    cfg = PipelineConfig(raw_dir=tmp_path, snapshot_date="r")
    first = fetch_worldbank_countries(requests.Session(), cfg)[-1]
    second = fetch_worldbank_countries(requests.Session(), cfg)[-1]
    assert second.retrieved_at == first.retrieved_at
    page = json.loads((tmp_path / "worldbank" / "r" / "pages" / "_fetch.json").read_text())[0]
    assert first.retrieved_at == page["retrieved_at"]
