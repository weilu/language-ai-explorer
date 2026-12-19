"""Country and region rollups. A language spoken in several countries of a
region is counted once for the region."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from lae_pipeline.models import ClassificationRecord, CountryLanguageRecord, CountryRecord

TIERS = ("very_low", "low", "medium", "high", "unknown")
LOW_TIERS = {"very_low", "low"}


@dataclass(frozen=True)
class GeoAggregate:
    geo_type: Literal["country", "region"]
    geo_key: str
    languages_total: int
    languages_known: int
    languages_low_or_very_low: int
    languages_unknown: int
    tier_counts: dict[str, int]
    low_share: float | None


def _summarise(geo_type, geo_key: str, language_keys: set[str], tiers: dict[str, str]) -> GeoAggregate:
    counts = {tier: 0 for tier in TIERS}
    for key in language_keys:
        counts[tiers.get(key, "unknown")] += 1
    known = len(language_keys) - counts["unknown"]
    low = counts["very_low"] + counts["low"]
    return GeoAggregate(geo_type, geo_key, len(language_keys), known, low, counts["unknown"], counts,
                        low / known if known else None)


def aggregate_geographies(country_languages: list[CountryLanguageRecord], countries: list[CountryRecord],
                          classifications: list[ClassificationRecord]) -> list[GeoAggregate]:
    tiers = {c.language_key: c.tier for c in classifications}
    region_of = {c.country_key: c.wb_region_code for c in countries}
    by_country: dict[str, set[str]] = defaultdict(set)
    by_region: dict[str, set[str]] = defaultdict(set)
    for link in country_languages:
        by_country[link.country_key].add(link.language_key)
        by_region[region_of[link.country_key]].add(link.language_key)
    return ([_summarise("country", k, v, tiers) for k, v in sorted(by_country.items())]
            + [_summarise("region", k, v, tiers) for k, v in sorted(by_region.items())])
