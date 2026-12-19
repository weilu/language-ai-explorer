import pandas as pd

from lae_pipeline.aggregate import aggregate_geographies
from lae_pipeline.models import ClassificationRecord, CountryLanguageRecord, CountryRecord

TABLES = ("source_registry", "languages", "countries", "country_languages", "indicator_observations",
          "language_classification", "country_aggregates", "region_aggregates",
          "country_population_indicator", "census_language_population", "language_similarity",
          "language_relatives", "opus_corpora", "fineweb2_scripts", "qa_issues")


def country(key, region):
    return CountryRecord(key, key[:2], key, region, region, "r")


def classification(key, tier):
    return ClassificationRecord(key, tier, None, None, "m", "r", tier != "unknown", None)


def test_region_counts_distinct_languages():
    countries = [country("AAA", "R1"), country("BBB", "R1")]
    links = [CountryLanguageRecord("AAA", "eng", "glottolog", "glottolog"),
             CountryLanguageRecord("BBB", "eng", "glottolog", "glottolog"),
             CountryLanguageRecord("BBB", "xyz", "glottolog", "glottolog")]
    aggregates = aggregate_geographies(links, countries, [classification("eng", "high"),
                                                           classification("xyz", "unknown")])
    region = [a for a in aggregates if a.geo_type == "region"][0]
    assert (region.geo_key, region.languages_total, region.languages_unknown) == ("R1", 2, 1)


def test_low_share_denominator_excludes_unknown():
    countries = [country("AAA", "R1")]
    links = [CountryLanguageRecord("AAA", k, "glottolog", "glottolog") for k in ("a", "b", "c", "d")]
    tiers = [classification("a", "very_low"), classification("b", "low"),
             classification("c", "high"), classification("d", "unknown")]
    [aaa] = [a for a in aggregate_geographies(links, countries, tiers) if a.geo_type == "country"]
    assert (aaa.languages_known, aaa.languages_low_or_very_low) == (3, 2)
    assert aaa.low_share == 2 / 3
    assert aaa.tier_counts == {"very_low": 1, "low": 1, "medium": 0, "high": 1, "unknown": 1}


def test_no_known_languages_gives_no_share():
    [aaa] = [a for a in aggregate_geographies(
        [CountryLanguageRecord("AAA", "d", "glottolog", "glottolog")], [country("AAA", "R1")],
        [classification("d", "unknown")]) if a.geo_type == "country"]
    assert aaa.low_share is None


def test_build_writes_all_tables(built_release):
    assert set(built_release.tables) == set(TABLES)
    for name in TABLES:
        assert not pd.read_parquet(built_release.tables[name]).empty, name


def test_built_tables_are_consistent(built_release):
    languages = pd.read_parquet(built_release.tables["languages"])
    classified = pd.read_parquet(built_release.tables["language_classification"])
    assert set(classified["language_key"]) == set(languages.loc[languages["in_scope"], "language_key"])
    observations = pd.read_parquet(built_release.tables["indicator_observations"])
    assert {"value_num", "value_text"} <= set(observations.columns)
    registry = pd.read_parquet(built_release.tables["source_registry"]).set_index("source_id")
    assert registry.loc["equate", "license"] == "CC BY-SA 4.0"
    assert "arXiv:2602.12018" in registry.loc["equate", "citation"]
    assert built_release.qa_count == len(pd.read_parquet(built_release.tables["qa_issues"]))
