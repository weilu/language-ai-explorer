import json

import pytest
import requests
import responses

from lae_pipeline.config import PipelineConfig
from lae_pipeline.sources.opus import API_URL, fetch_opus, load_opus, opus_code_to_iso3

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


@responses.activate
def test_fetch_resumable(tmp_path):
    cfg = PipelineConfig(raw_dir=tmp_path, release_id=DATE)
    responses.get(API_URL, match=[responses.matchers.query_param_matcher({"languages": "True"})],
                  json={"languages": ["km", "ha", "pt_BR"]})
    responses.get(API_URL, match=[responses.matchers.query_param_matcher(
        {"source": "ha", "target": "en", "preprocessing": "moses", "version": "latest"})],
        json={"corpora": []})
    existing = tmp_path / "opus" / DATE / "pairs" / "km.json"
    existing.parent.mkdir(parents=True)
    existing.write_text('{"corpora": []}')
    fetch_opus(requests.Session(), cfg, delay_s=0)
    assert len(responses.calls) == 2  # language list + "ha"; km is cached, pt_BR is a variant
