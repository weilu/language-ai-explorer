import json

import pytest
import requests
import responses

from lae_pipeline.config import PipelineConfig
from lae_pipeline.schema import SourceSchemaError
from lae_pipeline.sources.opus import API_URL, IncompleteSnapshotError, fetch_opus, load_opus, opus_code_to_iso3

from conftest import FIXTURES, RELEASE_ID

DATE = "2026-12-19"


@pytest.mark.parametrize("code, iso3", [
    ("sw", "swa"), ("km", "khm"), ("hau", "hau"), ("pt_BR", None), ("ady_cyrl", None), ("784", None), ("xx", None),
])
def test_code_mapping(code, iso3, iso639):
    assert opus_code_to_iso3(code, iso639) == iso3


@pytest.fixture(scope="module")
def opus(iso639, languages):
    return load_opus(FIXTURES, DATE, iso639, languages, RELEASE_ID)


def pairs(opus, language_key):
    observations, _, _ = opus
    [obs] = [o for o in observations if o.language_key == language_key and o.indicator_id == "opus_en_pairs_raw"]
    return obs


def expected_sum(*codes):
    total = 0
    for code in codes:
        for corpus in json.loads((FIXTURES / "opus" / DATE / "pairs" / f"{code}.json").read_text())["corpora"]:
            if corpus["latest"] == "True" and isinstance(corpus["alignment_pairs"], int):
                total += corpus["alignment_pairs"]
    return total


def test_raw_pairs_sum_latest_and_skip_blank_counts(opus):
    assert pairs(opus, "cent1989").value == expected_sum("km")
    _, corpora, _ = opus
    ubuntu = [c for c in corpora["cent1989"] if c.corpus == "Ubuntu"]
    assert ubuntu and ubuntu[0].alignment_pairs is None


def test_pairs_combined_across_codes_for_one_language(opus):
    # OPUS lists Hausa under both "ha" and "hau"; QED appears only under "hau".
    assert pairs(opus, "haus1257").value == expected_sum("ha", "hau")
    _, corpora, _ = opus
    assert "QED" in {c.corpus for c in corpora["haus1257"]}


def test_macrolanguage_code_goes_to_qa(opus):
    _, _, qa = opus
    assert ("swa", "unmatched_iso_macrolanguage") in {(i.identifier, i.issue_type) for i in qa}
    swahili = pairs(opus, "swah1253")
    assert (swahili.value, swahili.missing_reason) == (None, "no_observation")


def test_variant_codes_reported(opus):
    _, _, qa = opus
    assert ("pt_BR", "opus_variant_skipped") in {(i.identifier, i.issue_type) for i in qa}


def _pairs_query(code):
    return [responses.matchers.query_param_matcher(
        {"source": code, "target": "en", "preprocessing": "moses", "version": "latest"})]


@responses.activate
def test_fetch_resumable_and_returns_cached_metadata(tmp_path):
    cfg = PipelineConfig(raw_dir=tmp_path, snapshot_date=DATE)
    responses.get(API_URL, match=[responses.matchers.query_param_matcher({"languages": "True"})],
                  json={"languages": ["km", "ha", "pt_BR"]})
    responses.get(API_URL, match=_pairs_query("km"), json={"corpora": []})
    responses.get(API_URL, match=_pairs_query("ha"), json={"corpora": []})
    first = fetch_opus(requests.Session(), cfg, delay_s=0)
    second = fetch_opus(requests.Session(), cfg, delay_s=0)
    assert len(responses.calls) == 3  # language list + km + ha once; pt_BR is a variant
    assert sorted(m.file_path.name for m in second) == sorted(m.file_path.name for m in first)
    assert len(second) == 3


@responses.activate
def test_fetch_repairs_corrupted_cached_file(tmp_path):
    cfg = PipelineConfig(raw_dir=tmp_path, snapshot_date=DATE)
    responses.get(API_URL, match=[responses.matchers.query_param_matcher({"languages": "True"})],
                  json={"languages": ["km"]})
    responses.get(API_URL, match=_pairs_query("km"), json={"corpora": []})
    fetch_opus(requests.Session(), cfg, delay_s=0)
    (tmp_path / "opus" / DATE / "pairs" / "km.json").write_text("{trunc")
    fetch_opus(requests.Session(), cfg, delay_s=0)
    assert json.loads((tmp_path / "opus" / DATE / "pairs" / "km.json").read_text()) == {"corpora": []}


def test_known_count_preferred_over_blank_for_duplicate_corpus(tmp_path, iso639, languages):
    directory = tmp_path / "opus" / DATE
    (directory / "pairs").mkdir(parents=True)
    (directory / "languages.json").write_text(json.dumps({"languages": ["ha", "hau"]}))
    row = {"corpus": "X", "version": "v1", "latest": "True", "source_tokens": "", "target_tokens": ""}
    (directory / "pairs" / "ha.json").write_text(json.dumps({"corpora": [row | {"alignment_pairs": ""}]}))
    (directory / "pairs" / "hau.json").write_text(json.dumps({"corpora": [row | {"alignment_pairs": 0}]}))
    observations, _, _ = load_opus(tmp_path, DATE, iso639, languages, RELEASE_ID)
    [hausa] = [o for o in observations if o.language_key == "haus1257"]
    assert (hausa.value, hausa.missing_reason) == (0, None)


def test_incomplete_snapshot_fails_closed(tmp_path, iso639, languages):
    directory = tmp_path / "opus" / DATE
    (directory / "pairs").mkdir(parents=True)
    (directory / "languages.json").write_text(json.dumps({"languages": ["ha", "hau"]}))
    (directory / "pairs" / "ha.json").write_text(json.dumps({"corpora": []}))
    with pytest.raises(IncompleteSnapshotError, match="hau"):
        load_opus(tmp_path, DATE, iso639, languages, RELEASE_ID)


def test_unlisted_pair_files_ignored(tmp_path, iso639, languages):
    directory = tmp_path / "opus" / DATE
    (directory / "pairs").mkdir(parents=True)
    (directory / "languages.json").write_text(json.dumps({"languages": ["ha"]}))
    row = {"corpus": "X", "version": "v1", "latest": "True", "source_tokens": "", "target_tokens": ""}
    (directory / "pairs" / "ha.json").write_text(json.dumps({"corpora": [row | {"alignment_pairs": 5}]}))
    stale = row | {"corpus": "Y", "alignment_pairs": 1000}
    (directory / "pairs" / "hau.json").write_text(json.dumps({"corpora": [stale]}))
    observations, _, _ = load_opus(tmp_path, DATE, iso639, languages, RELEASE_ID)
    [hausa] = [o for o in observations if o.language_key == "haus1257"]
    assert hausa.value == 5


def test_opus_row_missing_field_raises_schema_error(tmp_path, iso639, languages):
    directory = tmp_path / "opus" / DATE
    (directory / "pairs").mkdir(parents=True)
    (directory / "languages.json").write_text(json.dumps({"languages": ["ha"]}))
    (directory / "pairs" / "ha.json").write_text(json.dumps({"corpora": [{"corpus": "X", "latest": "True"}]}))
    with pytest.raises(SourceSchemaError, match=r"opus.*alignment_pairs"):
        load_opus(tmp_path, DATE, iso639, languages, RELEASE_ID)
