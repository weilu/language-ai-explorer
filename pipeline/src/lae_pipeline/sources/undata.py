"""UN Demographic Yearbook table 27, "Population by language, sex and urban/rural
residence": national census counts by language. Read from the frozen
2026-12-19 snapshot because UNdata's download service is broken."""
from __future__ import annotations

from pathlib import Path
from typing import NoReturn

import pandas as pd

from lae_pipeline.models import CountryRecord, QAIssue
from lae_pipeline.schema import read_source_csv

SOURCE_ID = "undata_pop_language"
FILE = "population_by_language.csv"
COLUMNS = ("country_or_area", "year", "area", "sex", "language", "value", "footnote_text")
# UN names that differ from World Bank names, mapped to ISO3.
UN_TO_ISO3 = {
    "Bahamas": "BHS",
    "Bolivia (Plurinational State of)": "BOL",
    "China, Hong Kong SAR": "HKG",
    "China, Macao SAR": "MAC",
    "Kyrgyzstan": "KGZ",
    "Micronesia (Federated States of)": "FSM",
    "Puerto Rico": "PRI",
    "Republic of Moldova": "MDA",
    "Slovakia": "SVK",
    "United Kingdom of Great Britain and Northern Ireland": "GBR",
    "United States of America": "USA",
}


def fetch_undata_population(*_args, **_kwargs) -> NoReturn:
    raise NotImplementedError(
        "TODO: UNdata table 27 CSV/paging API is broken (404) as of 2026-12-19; re-check and wire up a "
        "programmatic fetch — see data/raw/undata_pop_language/2026-12-19/_fetch.json for the one-time "
        "scrape this currently depends on")


def load_undata_population(path: Path, countries: list[CountryRecord],
                           release_id: str = "") -> tuple[pd.DataFrame, list[QAIssue]]:
    """Whole-country, both-sexes rows with ISO3 keys and integer values."""
    df = read_source_csv(path, COLUMNS, SOURCE_ID)
    df = df[(df["area"] == "Total") & (df["sex"] == "Both Sexes")]
    iso3 = {c.name: c.country_key for c in countries} | UN_TO_ISO3
    known = {c.country_key for c in countries}
    df = df.assign(country_key=df["country_or_area"].map(iso3))
    unmapped = sorted(set(df.loc[~df["country_key"].isin(known), "country_or_area"]))
    issues = [QAIssue(release_id, SOURCE_ID, name, "census_country_unmapped", "not in the World Bank list")
              for name in unmapped]
    df = df[df["country_key"].isin(known)]
    return pd.DataFrame({
        "country_key": df["country_key"],
        "year": df["year"].astype(int),
        "language": df["language"],
        "value": df["value"].str.replace(",", "", regex=False).astype(int),
        "footnotes": df["footnote_text"],
    }).reset_index(drop=True), issues
