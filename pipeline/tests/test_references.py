import pandas as pd
import pytest

from lae_pipeline.names import NameIndex
from lae_pipeline.references import build_reference_observations
from lae_pipeline.sources.equate import EQUATE_MEASURES, load_equate
from lae_pipeline.sources.joshi import load_joshi
from lae_pipeline.sources.nllb import load_nllb_2022
from lae_pipeline.sources.omt import load_omt

from conftest import FIXTURES, RELEASE_ID

JOSHI_COMMIT = "3de11b764f272a397028b31daf1900af84acac99"
OMT_COMMIT = "f7e8295785a6ce1bb7d22910bc0dc2362186a29f"
EQUATE_FIXTURE = FIXTURES / "equate" / "equate_index_data_2026-12-19.csv"


@pytest.fixture(scope="module")
def references(glottolog, languages, iso639):
    name_index = NameIndex.from_glottolog(glottolog, languages)
    return build_reference_observations(
        languages, name_index, iso639, load_equate(EQUATE_FIXTURE),
        load_joshi(FIXTURES, JOSHI_COMMIT),
        load_nllb_2022(FIXTURES / "reference" / "nllb_2022_table1.csv"),
        load_omt(FIXTURES, OMT_COMMIT), RELEASE_ID)


def value(references, language_key, indicator_id):
    observations, _ = references
    matches = [o.value for o in observations if o.language_key == language_key and o.indicator_id == indicator_id]
    assert len(matches) <= 1
    return matches[0] if matches else None


def test_equate_only_ai_resource_columns():
    df = load_equate(EQUATE_FIXTURE)
    assert set(df.columns) == {"glottocode", "AI_resource_readiness", *EQUATE_MEASURES}
    assert "Overall_Readiness_Score" not in df.columns


def test_equate_bom_and_index_column(tmp_path):
    raw = EQUATE_FIXTURE.read_bytes()
    with_bom = tmp_path / "equate.csv"
    with_bom.write_bytes(b"\xef\xbb\xbf" + raw)
    assert len(load_equate(with_bom)) == len(load_equate(EQUATE_FIXTURE)) == 23


def test_equate_observations_and_out_of_scope_qa(references):
    assert value(references, "cent1989", "equate_ai_resources") == pytest.approx(
        float(pd.read_csv(EQUATE_FIXTURE).set_index("glottocode").loc["cent1989", "AI_resource_readiness"]))
    assert value(references, "cent1989", "equate_models_n") is not None
    _, qa = references
    assert ("cent2045", "equate_out_of_scope") in {(i.identifier, i.issue_type) for i in qa}
    assert value(references, "cent2045", "equate_ai_resources") is None


def test_missing_equate_file_yields_empty_frame(tmp_path):
    assert load_equate(tmp_path / "absent.csv").empty


def test_omt_parsed_without_exec(tmp_path):
    assert load_omt(FIXTURES, OMT_COMMIT)["zul_Latn"] == "1_mid"
    module = tmp_path / "omt" / "x" / "resource_levels.py"
    module.parent.mkdir(parents=True)
    marker = tmp_path / "PWNED"
    module.write_text(f'import os\nos.system("touch {marker}")\nLANG2RESOURCELEVEL = {{"afr_Latn": "1_mid"}}\n')
    assert load_omt(tmp_path, "x") == {"afr_Latn": "1_mid"}
    assert not marker.exists()


def test_nllb_and_omt_reference_levels(references):
    assert value(references, "haus1257", "nllb2022_level") == "Low"
    assert value(references, "stan1288", "nllb2022_level") == "High"
    assert value(references, "yoru1245", "omt_level") == "1_mid"


def test_omt_script_conflict_reports_highest_level(languages, iso639):
    omt = {"khm_Khmr": "2_low", "khm_Latn": "3_very_low"}
    observations, qa = build_reference_observations(
        languages, NameIndex({}, {}), iso639, load_equate(FIXTURES / "absent.csv"), [], {}, omt, RELEASE_ID)
    khmer = [o.value for o in observations if o.language_key == "cent1989" and o.indicator_id == "omt_level"]
    assert khmer == ["2_low"]
    assert ("khm", "omt_script_conflict") in {(i.identifier, i.issue_type) for i in qa}


def test_joshi_unique_primary_name_matches(references):
    # "Spanish" is also an alternate name of Asturian; only Spanish has it as primary.
    assert value(references, "stan1288", "joshi_class") == 5
    assert value(references, "haus1257", "joshi_class") == 2


def test_joshi_ambiguous_names_unmatched(glottolog, languages, iso639):
    # Glottolog lists "Cambodian" for both Khmer and Western Cham, neither as primary.
    observations, qa = build_reference_observations(
        languages, NameIndex.from_glottolog(glottolog, languages), iso639, load_equate(FIXTURES / "absent.csv"),
        [("cambodian", 1)], {}, {}, RELEASE_ID)
    assert not [o for o in observations if o.indicator_id == "joshi_class"]
    [issue] = [i for i in qa if i.issue_type == "joshi_unmatched"]
    assert issue.identifier == "cambodian"
    assert "cent1989" in issue.detail and "west2650" in issue.detail


def test_name_index_prefer_primary():
    index = NameIndex({"stan1288": ["Spanish"]}, {"astu1245": ["Spanish"]})
    assert index.match("Spanish").status == "ambiguous"
    match = index.match("Spanish", prefer_primary=True)
    assert (match.glottocode, match.status) == ("stan1288", "exact")


def test_equate_earliest_model_date(references):
    observations, _ = references
    lao = next(o for o in observations if o.language_key == "laoo1244" and o.indicator_id == "equate_models_earliest_date")
    assert lao.value == "2021-03-08"
    # English has 105,792 models but no recorded date, so the date is unobserved.
    english = next(o for o in observations
                   if o.language_key == "stan1293" and o.indicator_id == "equate_models_earliest_date")
    assert (english.value, english.missing_reason) == (None, "no_observation")


def test_unmatched_reference_codes_to_qa(references):
    _, qa = references
    issues = {(i.source_id, i.identifier, i.issue_type) for i in qa}
    # Zulu and Afrikaans are in the NLLB/OMT fixtures but not in the fixture language universe.
    assert ("nllb2022", "zul", "unmatched_iso") in issues
    assert ("omt", "afr", "unmatched_iso") in issues


def test_joshi_aliases_deduplicated_and_conflicts_reported(languages, iso639):
    index = NameIndex({"cent1989": ["Central Khmer"], "laoo1244": ["Lao"]},
                      {"cent1989": ["Khmer", "Cambodian"], "laoo1244": ["Laotian"]})
    observations, qa = build_reference_observations(
        languages, index, iso639, load_equate(FIXTURES / "absent.csv"),
        [("khmer", 1), ("cambodian", 2), ("lao", 2), ("laotian", 2)], {}, {}, RELEASE_ID)
    joshi = {(o.language_key, o.value) for o in observations if o.indicator_id == "joshi_class"}
    assert joshi == {("laoo1244", 2)}
    [conflict] = [i for i in qa if i.issue_type == "joshi_conflict"]
    assert conflict.identifier == "cent1989" and "1" in conflict.detail and "2" in conflict.detail
