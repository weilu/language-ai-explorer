import csv
import dataclasses

import pytest

from lae_pipeline.classify import classify_languages, tier_for
from lae_pipeline.sources.fineweb2 import load_fineweb2

from conftest import FINEWEB2_COMMIT, RELEASE_ID


@pytest.mark.parametrize("words, tier", [
    (0, "very_low"),
    (5_000_000, "very_low"),
    (5_000_001, "low"),
    (2_000_000_000, "low"),
    (2_000_000_001, "medium"),
    (100_000_000_000, "medium"),
    (100_000_000_001, "high"),
    (None, "unknown"),
])
def test_tier_boundaries(words, tier):
    assert tier_for(words) == tier


def _write_fineweb2(raw, rows):
    path = raw / "fineweb2" / FINEWEB2_COMMIT / "fineweb2-language-distribution.csv"
    path.parent.mkdir(parents=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["subset", "split", "code", "script", "words"])
        writer.writeheader()
        writer.writerows(rows)


def test_fineweb2_sums_scripts_and_splits_skips_removed(tmp_path):
    _write_fineweb2(tmp_path, [
        {"subset": "srp_Cyrl", "split": "train", "code": "srp", "script": "Cyrl", "words": "100"},
        {"subset": "srp_Cyrl", "split": "test", "code": "srp", "script": "Cyrl", "words": "10"},
        {"subset": "srp_Latn", "split": "train", "code": "srp", "script": "Latn", "words": "50"},
        {"subset": "srp_Latn_removed", "split": "train", "code": "srp", "script": "Latn", "words": "999"},
        {"subset": "srp_Grek", "split": "train", "code": "srp", "script": "Grek", "words": "-"},
    ])
    srp = load_fineweb2(tmp_path, FINEWEB2_COMMIT)["srp"]
    assert srp.words == 160
    assert srp.by_script == {"Cyrl": 110, "Latn": 50}


def test_byol_corpus_matches_fineweb2_on_fixture(fineweb2, byol):
    shared = set(fineweb2) & set(byol)
    assert shared
    assert {code: byol[code].corpus_words for code in shared} == {code: fineweb2[code].words for code in shared}


def records(classified):
    return {c.language_key: c for c in classified.classifications}


def observations(classified, language_key):
    return {o.indicator_id: o for o in classified.observations if o.language_key == language_key}


def test_english_from_byol(classified):
    english = records(classified)["stan1293"]
    assert (english.tier, english.basis_indicator) == ("high", "byol_corpus_words")
    assert english.plottable


def test_hausa_has_tier_but_no_speakers(classified):
    hausa = records(classified)["haus1257"]
    assert hausa.tier == "low"
    assert (hausa.plottable, hausa.unplotted_reason) == (False, "no_speaker_estimate")
    assert observations(classified, "haus1257")["byol_speakers"].missing_reason == "no_observation"


def test_unmeasured_language_is_unknown(classified):
    cham = records(classified)["west2650"]
    assert (cham.tier, cham.basis_value, cham.unplotted_reason) == ("unknown", None, "no_word_count")


def test_zero_words_not_plottable(languages, fineweb2, byol, iso639):
    fineweb2 = dict(fineweb2)
    fineweb2["khm"] = fineweb2["khm"].__class__("khm", 0, {"Khmr": 0})
    result = classify_languages(languages, fineweb2, byol, iso639, RELEASE_ID)
    khmer = records(result)["cent1989"]
    assert (khmer.tier, khmer.basis_value) == ("very_low", 0)
    assert (khmer.plottable, khmer.unplotted_reason) == (False, "zero_words")


def test_unmatched_codes_to_qa(classified):
    issues = {(i.identifier, i.issue_type) for i in classified.qa}
    assert ("ltg", "unmatched_iso") in issues
    assert ("fas", "unmatched_iso_macrolanguage") in issues


def test_byol_cluster_kept_separately(classified):
    vietnamese = observations(classified, "viet1252")
    assert vietnamese["byol_cluster"].value is not None
    assert records(classified)["viet1252"].tier == tier_for(vietnamese["fineweb2_words"].value)


def test_out_of_scope_languages_not_classified(classified):
    assert "cent2045" not in records(classified)


def test_byol_fallback_is_english_only(languages, fineweb2, byol, iso639):
    fineweb2 = {code: fw for code, fw in fineweb2.items() if code != "khm"}
    result = classify_languages(languages, fineweb2, byol, iso639, RELEASE_ID)
    khmer = records(result)["cent1989"]
    assert (khmer.tier, khmer.basis_indicator) == ("unknown", None)


def test_zero_speaker_estimate_not_plottable(languages, fineweb2, byol, iso639):
    byol = dict(byol)
    byol["khm"] = dataclasses.replace(byol["khm"], speakers=0)
    khmer = records(classify_languages(languages, fineweb2, byol, iso639, RELEASE_ID))["cent1989"]
    assert (khmer.tier, khmer.plottable, khmer.unplotted_reason) == ("low", False, "no_speaker_estimate")
