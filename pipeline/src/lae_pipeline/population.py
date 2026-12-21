"""Share of a country's population whose census language is low-resource
(design spec section 4.6). Only census tabulations where each person is counted
once are used, and coverage is always reported alongside the share."""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from lae_pipeline.models import ClassificationRecord, CountryLanguageRecord, QAIssue
from lae_pipeline.names import NameIndex, normalize
from lae_pipeline.sources.undata import SOURCE_ID

TOTAL = "total"
NOT_STATED = {"not stated", "unknown"}
NO_LANGUAGE = {"none", "no language"}
OTHER = {"other", "others"}
# Footnote wording in the UN table that marks a tabulation as unusable for a
# share of people even when its categories sum to the total.
MULTIPLE_RESPONSE = re.compile(r"more than one (main )?language|multiple[- ]response|multiple languages"
                               r"|counted in each language|two mother tongues|as one of several languages", re.I)
NOT_PERSONS = re.compile(r"households rather than persons", re.I)
SUBGROUP_ONLY = re.compile(r"identify as indigenous|persons speaking indigenous languages|selected nationalities", re.I)
LOW_TIERS = {"very_low", "low"}
KNOWN_TIERS = {"very_low", "low", "medium", "high"}
# Categories summing above the total mean people could report several languages.
EXCLUSIVITY_TOLERANCE = 1.01
MIN_COVERAGE = 0.80
# Unmatched people stay in the denominator, so a share is a lower bound that
# becomes meaningless once most people are unmatched.
MIN_REPORTABLE_COVERAGE = 0.50

Status = Literal["available", "partial", "low_coverage", "not_mutually_exclusive", "combined_categories", "not_person_count",
                 "subgroup_only", "inconsistent_counts"]


@dataclass(frozen=True)
class CensusLanguageRow:
    country_key: str
    census_year: int
    census_label: str
    language_key: str | None
    population: int
    match_method: str


@dataclass(frozen=True)
class CountryPopulationIndicator:
    country_key: str
    census_year: int
    total: int
    not_stated: int
    low_or_very_low: int
    unknown_tier: int
    unmatched: int
    coverage: float | None
    share_low_or_very_low: float | None
    status: Status
    footnotes: str


def _load_crosswalk(path: Path) -> dict[tuple[str, str], str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {(r["country_iso3"], normalize(r["census_label"])): r["glottocode"] for r in csv.DictReader(f)}


def _is_combination(label: str, name_index: NameIndex) -> bool:
    """True for labels like "Arabic and French" or "English and Other", which mean
    the table counts languages a person reads or uses rather than one first
    language. Group names ("Burmese and Related Languages, nec") don't qualify
    because not every part is a language name."""
    parts = [p.strip() for p in re.split(r",| and ", label, flags=re.I) if p.strip()]
    if len(parts) < 2 or " and " not in f" {label.casefold()} ":
        return False
    return all(normalize(p) in OTHER or name_index.match(p).status != "none" for p in parts)


def _match(label: str, country: str, crosswalk, name_index: NameIndex,
           local: set[str]) -> tuple[str | None, str]:
    if (country, normalize(label)) in crosswalk:
        return crosswalk[(country, normalize(label))], "crosswalk"
    match = name_index.match(label, restrict_to=local)
    if match.status == "none":
        # Glottolog's country associations omit immigrant languages, so fall
        # back to a global match, which must still be unambiguous.
        match = name_index.match(label)
        if match.glottocode:
            return match.glottocode, f"global_{match.status}"
    return match.glottocode, match.status if match.status != "none" else "unmatched"


def compute_population_indicators(
    census: pd.DataFrame,
    crosswalk_path: Path,
    name_index: NameIndex,
    country_languages: list[CountryLanguageRecord],
    classifications: list[ClassificationRecord],
    release_id: str,
) -> tuple[list[CountryPopulationIndicator], list[CensusLanguageRow], list[QAIssue]]:
    crosswalk = _load_crosswalk(crosswalk_path)
    tiers = {c.language_key: c.tier for c in classifications}
    local: dict[str, set[str]] = defaultdict(set)
    for link in country_languages:
        local[link.country_key].add(link.language_key)

    indicators, rows, issues = [], [], []
    for country, by_country in census.groupby("country_key"):
        with_total = by_country[by_country["language"].map(normalize) == TOTAL]
        if with_total.empty:
            continue
        year = int(with_total["year"].max())
        tab = by_country[by_country["year"] == year]
        labels = tab["language"].map(normalize)
        total = int(tab.loc[labels == TOTAL, "value"].iloc[0])
        categories = tab[labels != TOTAL]
        footnotes = " | ".join(sorted({f for f in tab["footnotes"] if f}))

        excluded: Status | None = None
        if NOT_PERSONS.search(footnotes):
            excluded = "not_person_count"
        elif SUBGROUP_ONLY.search(footnotes):
            # The Total covers one population group, so it can't be a national denominator.
            excluded = "subgroup_only"
        elif categories["value"].sum() > EXCLUSIVITY_TOLERANCE * total or MULTIPLE_RESPONSE.search(footnotes):
            excluded = "not_mutually_exclusive"
        elif categories["language"].map(lambda label: _is_combination(label, name_index)).any():
            excluded = "combined_categories"
        if excluded:
            indicators.append(CountryPopulationIndicator(
                country, year, total, 0, 0, 0, 0, None, None, excluded, footnotes))
            continue

        not_stated = low = unknown = classified = unmatched = 0
        for row in categories.itertuples(index=False):
            label = normalize(row.language)
            if label in NOT_STATED or label in NO_LANGUAGE:
                not_stated += row.value
                method = "not_stated" if label in NOT_STATED else "no_language"
                rows.append(CensusLanguageRow(country, year, row.language, None, row.value, method))
                continue
            key, method = _match(row.language, country, crosswalk, name_index, local[country])
            if method in ("ambiguous", "unmatched"):
                issue = "ambiguous_name" if method == "ambiguous" else "census_label_unmatched"
                issues.append(QAIssue(release_id, SOURCE_ID, f"{country}:{row.language}", issue,
                                      f"{row.value} people"))
            rows.append(CensusLanguageRow(country, year, row.language, key, row.value, method))
            tier = tiers.get(key) if key else None
            if tier in KNOWN_TIERS:
                classified += row.value
                low += row.value if tier in LOW_TIERS else 0
            elif key:
                unknown += row.value
            else:
                unmatched += row.value

        denominator = total - not_stated
        stated = classified + unknown + unmatched
        # People in no listed category (a tabulation summing below its total)
        # are unmatched too.
        unmatched += max(total - int(categories["value"].sum()), 0)
        if denominator <= 0 or stated > EXCLUSIVITY_TOLERANCE * denominator:
            indicators.append(CountryPopulationIndicator(
                country, year, total, not_stated, low, unknown, unmatched, None, None, "inconsistent_counts",
                footnotes))
            continue
        # Within the tolerance an excess is rounding noise; cap at 100%.
        coverage = min(classified / denominator, 1.0)
        if coverage < MIN_REPORTABLE_COVERAGE:
            indicators.append(CountryPopulationIndicator(
                country, year, total, not_stated, low, unknown, unmatched, coverage, None, "low_coverage", footnotes))
            continue
        indicators.append(CountryPopulationIndicator(
            country, year, total, not_stated, low, unknown, unmatched, coverage, min(low / denominator, 1.0),
            "available" if coverage >= MIN_COVERAGE else "partial", footnotes))
    return indicators, rows, issues
