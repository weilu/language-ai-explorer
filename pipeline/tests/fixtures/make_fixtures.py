"""Regenerate test fixtures by slicing the real raw source files.

Fixtures are real values, never invented: each `slice_<source>` reads the full
raw files produced by `lae fetch` and keeps only the rows for the fixture
world below, so tests exercise the same shapes and quirks as production data.

    uv run python tests/fixtures/make_fixtures.py --source glottolog --raw ../data/raw
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent

FIXTURE_GLOTTOCODES = (
    "cent1989",  # Khmer
    "west2650",  # Western Cham
    "viet1252",  # Vietnamese
    "muon1246",  # Muong: Vietic sibling of Vietnamese, for the relatives ranking
    "khmu1256",  # Khmu: URIEL+ reference pair with Vietnamese
    "laoo1244",  # Lao
    "thai1261",  # Thai
    "haus1257",  # Hausa: FineWeb2 but no BYOL speakers
    "yoru1245",  # Yoruba
    "nucl1417",  # Igbo
    "swah1253",  # Swahili (individual language swh)
    "stan1293",  # English: corpus size from BYOL, many countries
    "stan1288",  # Spanish
    "nige1257",  # Nigerian Pidgin: category Pidgin must stay in scope
    "krio1253",  # Krio
    "mend1266",  # Mende
    "timn1235",  # Temne
    "finn1318",  # Finnish
    "amha1245",  # Amharic
    "nyan1308",  # Chichewa
    "kiny1244",  # Kinyarwanda
)

# Glottolog categories / AES values for which the first matching language-level
# row is added, so scope exclusion is exercised on real rows.
EDGE_CATEGORIES = ("Sign_Language", "Bookkeeping")
EDGE_AES_EXTINCT = "6"

GLOTTOLOG_VALUE_PARAMS = {"category", "aes", "classification"}
NAMES_PER_LANGUAGE = 12
REQUIRED_NAMES = {"Cambodian", "Khmer"}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def glottolog_selection(languages: list[dict], values: list[dict]) -> set[str]:
    """Fixture world plus one real row per edge case and one in-scope isolate."""
    selected = set(FIXTURE_GLOTTOCODES)
    lang_level = [r for r in languages if r["Level"] == "language"]
    category = {v["Language_ID"]: v["Value"] for v in values if v["Parameter_ID"] == "category"}
    aes = {v["Language_ID"]: v["Value"] for v in values if v["Parameter_ID"] == "aes"}
    for wanted in EDGE_CATEGORIES:
        selected.add(next(r["ID"] for r in lang_level if category.get(r["ID"]) == wanted))
    selected.add(next(r["ID"] for r in lang_level if aes.get(r["ID"]) == EDGE_AES_EXTINCT
                      and category.get(r["ID"]) == "Spoken_L1_Language"))
    selected.add(next(r["ID"] for r in lang_level if not r["Family_ID"]
                      and category.get(r["ID"]) == "Spoken_L1_Language"
                      and aes.get(r["ID"]) != EDGE_AES_EXTINCT))
    return selected


def slice_glottolog(raw: Path, release: str = "v5.4") -> None:
    src = raw / "glottolog" / release
    dest = FIXTURES_DIR / "glottolog" / release
    languages = _read(src / "languages.csv")
    values = _read(src / "values.csv")
    names = _read(src / "names.csv")

    selected = glottolog_selection(languages, values)
    by_id = {r["ID"]: r for r in languages}
    # Family rows are needed for family-name lookup; deeper ancestors are not,
    # because classification paths in values.csv already carry the tree.
    families = {by_id[gc]["Family_ID"] for gc in selected if by_id[gc]["Family_ID"]}
    keep = selected | families

    _write(dest / "languages.csv", [by_id[i] for i in sorted(keep) if i in by_id],
           list(languages[0].keys()))
    _write(dest / "values.csv",
           [v for v in values if v["Language_ID"] in keep and v["Parameter_ID"] in GLOTTOLOG_VALUE_PARAMS],
           list(values[0].keys()))
    _write(dest / "names.csv", _sample_names(names, selected), list(names[0].keys()))


def _sample_names(names: list[dict], selected: set[str]) -> list[dict]:
    """Up to NAMES_PER_LANGUAGE distinct alternates per language, always keeping
    the ones tests rely on, to keep the fixture small."""
    kept: dict[str, list[dict]] = {}
    seen: set[tuple[str, str]] = set()
    for n in names:
        gc = n["Language_ID"]
        key = (gc, n["Name"].casefold())
        if gc not in selected or key in seen:
            continue
        bucket = kept.setdefault(gc, [])
        if len(bucket) < NAMES_PER_LANGUAGE or n["Name"] in REQUIRED_NAMES:
            bucket.append(n)
            seen.add(key)
    return [n for bucket in kept.values() for n in bucket]


WB_FIELDS = ("id", "iso2Code", "name", "region")
WB_AGGREGATE_SAMPLE = "AFE"
# India is referenced only by the census fixture, not by any fixture language.
WB_EXTRA_ISO2 = {"IN"}


def slice_worldbank(raw: Path, release: str = "2026-12-19") -> None:
    """World Bank rows for every ISO2 the fixture languages reference, plus one
    aggregate row, so Glottolog ISO2s absent from the WB list stay absent."""
    meta, rows = json.loads((raw / "worldbank" / release / "countries.json").read_text())
    languages = _read(FIXTURES_DIR / "glottolog" / "v5.4" / "languages.csv")
    iso2s = {c for r in languages if r["Level"] == "language" for c in r["Countries"].split(";") if c}
    iso2s |= WB_EXTRA_ISO2
    kept = [{k: row[k] for k in WB_FIELDS} for row in rows
            if row["iso2Code"] in iso2s or row["id"] == WB_AGGREGATE_SAMPLE]
    meta = meta | {"total": len(kept)}
    dest = FIXTURES_DIR / "worldbank" / release / "countries.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = ",\n".join(json.dumps(r, ensure_ascii=False) for r in kept)
    dest.write_text(f"[{json.dumps(meta)},\n[\n{lines}\n]]\n", encoding="utf-8")


FINEWEB2_COMMIT = "d0defb24f193bb9a5a11b8b14524a03c4858e1b6"
BYOL_COMMIT = "54c7597b9588a55ed5a586723095c6f522458b36"
# Codes outside the fixture languages that exercise QA paths: a macrolanguage
# (fas, and swa which OPUS uses for Swahili) and a BYOL code with no
# language-level Glottolog row (ltg).
EXTRA_SOURCE_CODES = {"fas", "ltg", "swa"}


def _fixture_iso_codes() -> set[str]:
    languages = _read(FIXTURES_DIR / "glottolog" / "v5.4" / "languages.csv")
    return {r["ISO639P3code"] for r in languages if r["Level"] == "language" and r["ISO639P3code"]}


def _slice_csv(src: Path, dest: Path, keep, **reader_kwargs) -> None:
    with src.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, **reader_kwargs)
        rows = [r for r in reader if keep(r)]
        fieldnames = reader.fieldnames
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, **reader_kwargs)
        writer.writeheader()
        writer.writerows(rows)


def slice_fineweb2(raw: Path) -> None:
    codes = _fixture_iso_codes() | EXTRA_SOURCE_CODES
    name = "fineweb2-language-distribution.csv"
    _slice_csv(raw / "fineweb2" / FINEWEB2_COMMIT / name, FIXTURES_DIR / "fineweb2" / FINEWEB2_COMMIT / name,
               lambda r: r["code"] in codes)


def slice_byol(raw: Path) -> None:
    codes = _fixture_iso_codes() | EXTRA_SOURCE_CODES
    name = "language_digital_presence.csv"
    _slice_csv(raw / "byol" / BYOL_COMMIT / name, FIXTURES_DIR / "byol" / BYOL_COMMIT / name,
               lambda r: r["lang_code"] in codes)


def slice_iso639(raw: Path, release: str = "2026-12-19") -> None:
    codes = _fixture_iso_codes() | EXTRA_SOURCE_CODES
    name = "iso-639-3.tab"
    _slice_csv(raw / "iso639" / release / name, FIXTURES_DIR / "iso639" / release / name,
               lambda r: r["Id"] in codes, delimiter="\t")
    macro = "iso-639-3-macrolanguages.tab"
    _slice_csv(raw / "iso639" / release / macro, FIXTURES_DIR / "iso639" / release / macro,
               lambda r: r["I_Id"] in codes, delimiter="\t")


JOSHI_COMMIT = "3de11b764f272a397028b31daf1900af84acac99"
OMT_COMMIT = "f7e8295785a6ce1bb7d22910bc0dc2362186a29f"
REPO_ROOT = FIXTURES_DIR.parents[2]


def _fixture_language_rows() -> list[dict[str, str]]:
    return [r for r in _read(FIXTURES_DIR / "glottolog" / "v5.4" / "languages.csv") if r["Level"] == "language"]


def slice_equate(raw: Path) -> None:
    del raw  # EQUATE is a committed manual download, not a fetched raw file.
    glottocodes = {r["ID"] for r in _fixture_language_rows()}
    name = "equate_index_data_2026-12-19.csv"
    _slice_csv(REPO_ROOT / "data" / "manual" / "equate" / name, FIXTURES_DIR / "equate" / name,
               lambda r: r["glottocode"] in glottocodes)


def slice_joshi(raw: Path) -> None:
    names = {r["Name"].casefold() for r in _fixture_language_rows()} | {
        "khmer", "spanish", "yoruba", "igbo", "lao", "cham", "mende", "temne", "swahili",
        "chichewa", "muong", "nigerian pidgin"}
    src = raw / "joshi" / JOSHI_COMMIT / "lang2tax.txt"
    lines = [line for line in src.read_text(encoding="utf-8").splitlines() if line.rsplit(",", 1)[0] in names]
    dest = FIXTURES_DIR / "joshi" / JOSHI_COMMIT / "lang2tax.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def slice_nllb(raw: Path) -> None:
    del raw  # Committed reference file.
    codes = _fixture_iso_codes() | {"zul", "ace"}
    name = "nllb_2022_table1.csv"
    _slice_csv(REPO_ROOT / "data" / "reference" / name, FIXTURES_DIR / "reference" / name,
               lambda r: r["code"].split("_")[0] in codes)
    # The reviewed crosswalk is copied whole so fixture builds use the same file layout.
    crosswalk = "census_language_crosswalk.csv"
    (FIXTURES_DIR / "reference" / crosswalk).write_bytes((REPO_ROOT / "data" / "reference" / crosswalk).read_bytes())


def slice_omt(raw: Path) -> None:
    """Keeps the module's real layout (header, thresholds, dict) with only the
    fixture languages' entries, so the AST-based loader sees production shape."""
    codes = _fixture_iso_codes() | {"afr", "zul"}
    src = (raw / "omt" / OMT_COMMIT / "resource_levels.py").read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(src) if line.startswith("LANG2RESOURCELEVEL"))
    entries = [line for line in src[start + 1:] if line.strip().startswith('"')
               and line.strip()[1:4] in codes]
    dest = FIXTURES_DIR / "omt" / OMT_COMMIT / "resource_levels.py"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(src[:start + 1] + entries + ["}"]) + "\n", encoding="utf-8")


UNDATA_SNAPSHOT = "2026-12-19"
# Country-years exercising each census rule: Cambodia passes (and 2008 tests
# latest-year selection), Canada fails exclusivity (1.19), India under-sums (0.97).
UNDATA_COUNTRY_YEARS = {("Cambodia", "2019"), ("Cambodia", "2008"), ("Canada", "2021"), ("India", "2001")}


def slice_undata(raw: Path) -> None:
    del raw  # The census table is a committed one-time snapshot.
    name = "population_by_language.csv"
    src = REPO_ROOT / "data" / "raw" / "undata_pop_language" / UNDATA_SNAPSHOT / name

    def keep(r: dict) -> bool:
        if (r["country_or_area"], r["year"]) not in UNDATA_COUNTRY_YEARS or r["area"] != "Total":
            return False
        # One non-"Both Sexes" row proves the loader filters by sex.
        return r["sex"] == "Both Sexes" or (r["country_or_area"] == "Cambodia" and r["year"] == "2019"
                                            and r["sex"] == "Male" and r["language"] == "Total")

    _slice_csv(src, FIXTURES_DIR / "undata_pop_language" / UNDATA_SNAPSHOT / name, keep)


SLICERS = {
    "glottolog": slice_glottolog,
    "undata": slice_undata,
    "equate": slice_equate,
    "joshi": slice_joshi,
    "nllb": slice_nllb,
    "omt": slice_omt,
    "worldbank": slice_worldbank,
    "fineweb2": slice_fineweb2,
    "byol": slice_byol,
    "iso639": slice_iso639,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=sorted(SLICERS), required=True)
    parser.add_argument("--raw", type=Path, required=True, help="directory produced by `lae fetch`")
    args = parser.parse_args()
    SLICERS[args.source](args.raw)


if __name__ == "__main__":
    main()
