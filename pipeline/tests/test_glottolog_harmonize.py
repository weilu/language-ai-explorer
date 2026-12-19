import shutil

import pandas as pd
import pytest
import requests
import responses

from lae_pipeline.config import PipelineConfig
from lae_pipeline.names import NameIndex
from lae_pipeline.schema import SourceSchemaError
from lae_pipeline.sources.glottolog import fetch_glottolog, load_glottolog


def by_key(languages):
    return {lang.language_key: lang for lang in languages}


def test_scope_reasons(languages):
    langs = by_key(languages)
    assert langs["bank1251"].scope_exclusion_reason == "category:Sign_Language"
    assert langs["orok1270"].scope_exclusion_reason == "category:Bookkeeping"
    assert langs["cent2045"].scope_exclusion_reason == "aes:extinct"
    khmer = langs["cent1989"]
    assert khmer.in_scope and khmer.scope_exclusion_reason is None
    assert khmer.iso639_3 == "khm"
    assert langs["nige1257"].in_scope  # Pidgin stays in scope


def test_isolate_family_name(languages):
    langs = by_key(languages)
    assert langs["bilu1245"].family_key is None
    assert langs["bilu1245"].family_name == "Isolate"
    assert langs["cent1989"].family_name == "Austroasiatic"


def test_only_language_level_rows(languages, glottolog):
    levels = glottolog.languages.set_index("ID")["Level"]
    assert {levels[lang.language_key] for lang in languages} == {"language"}
    assert "aust1305" not in by_key(languages)


def test_name_index_alternate_match(glottolog, languages):
    index = NameIndex.from_glottolog(glottolog, languages)
    match = index.match("Khmer")
    assert match.glottocode == "cent1989"
    assert match.status == "alternate"
    # Real Glottolog data lists "Cambodian" for both Khmer and Western Cham.
    assert index.match("Cambodian").candidates == ("cent1989", "west2650")
    assert index.match("  central   KHMER ").status == "exact"
    assert index.match("Klingon").status == "none"


def test_name_index_ambiguous_and_restricted():
    index = NameIndex({"krio1253": ["Krio"], "nige1257": ["Nigerian Pidgin"]},
                      {"krio1253": ["Pidgin"], "nige1257": ["Pidgin"]})
    match = index.match("pidgin")
    assert match.status == "ambiguous"
    assert match.glottocode is None
    assert set(match.candidates) == {"krio1253", "nige1257"}
    restricted = index.match("Pidgin", restrict_to={"nige1257"})
    assert (restricted.glottocode, restricted.status) == ("nige1257", "alternate")


def test_schema_guard(tmp_path, fixture_raw_dir):
    dest = tmp_path / "glottolog" / "v5.4"
    shutil.copytree(fixture_raw_dir / "glottolog" / "v5.4", dest)
    df = pd.read_csv(dest / "languages.csv", dtype=str)
    df.drop(columns=["ISO639P3code"]).to_csv(dest / "languages.csv", index=False)
    with pytest.raises(SourceSchemaError, match=r"glottolog.*ISO639P3code"):
        load_glottolog(tmp_path, "v5.4")


@responses.activate
def test_fetch_glottolog_downloads_pinned_files(tmp_path):
    cfg = PipelineConfig(raw_dir=tmp_path)
    for name in ("languages", "values", "names"):
        responses.get(
            f"https://raw.githubusercontent.com/glottolog/glottolog-cldf/v5.4/cldf/{name}.csv",
            body=f"{name}\n",
        )
    metas = fetch_glottolog(requests.Session(), cfg)
    assert sorted(m.file_path.name for m in metas) == ["languages.csv", "names.csv", "values.csv"]
    assert (tmp_path / "glottolog" / "v5.4" / "values.csv").read_text() == "values\n"


def test_primary_name_colliding_with_other_alternate_is_ambiguous():
    index = NameIndex({"laoo1244": ["Lao"], "other123": ["Other"]}, {"other123": ["Lao"]})
    match = index.match("Lao")
    assert (match.glottocode, match.status) == (None, "ambiguous")
    assert index.match("Lao", restrict_to={"laoo1244"}).status == "exact"


def test_language_records_carry_classification_and_aes(languages):
    langs = by_key(languages)
    khmer = langs["cent1989"]
    assert khmer.classification_path[0] == "aust1305"
    assert khmer.aes_status == "not_endangered"
    assert langs["cent2045"].aes_status == "extinct"
    assert langs["bilu1245"].classification_path == ()
