import pandas as pd
import pytest

from lae_pipeline.harmonize import build_country_languages
from lae_pipeline.names import NameIndex
from lae_pipeline.population import compute_population_indicators
from lae_pipeline.sources.undata import fetch_undata_population, load_undata_population

from conftest import FIXTURES, RELEASE_ID

CENSUS = FIXTURES / "undata_pop_language" / "2026-12-19" / "population_by_language.csv"
CROSSWALK = FIXTURES / "reference" / "census_language_crosswalk.csv"


@pytest.fixture(scope="module")
def census(countries):
    df, _ = load_undata_population(CENSUS, countries)
    return df


@pytest.fixture(scope="module")
def links(glottolog, languages, countries):
    records, _ = build_country_languages(glottolog, languages, countries, RELEASE_ID)
    return records


@pytest.fixture(scope="module")
def result(census, glottolog, languages, links, classified):
    return compute_population_indicators(census, CROSSWALK, NameIndex.from_glottolog(glottolog, languages),
                                         links, classified.classifications, RELEASE_ID)


def indicator(result, country_key):
    indicators, _, _ = result
    return {i.country_key: i for i in indicators}[country_key]


def test_loader_keeps_total_both_sexes_and_maps_countries(census):
    assert set(census["country_key"]) == {"KHM", "CAN", "IND"}
    assert not (census["language"] == "Total").sum() > 4  # one Total per country-year, no Male row


def test_cambodia_available(result):
    cambodia = indicator(result, "KHM")
    assert cambodia.status in {"available", "partial"}
    assert (cambodia.census_year, cambodia.total) == (2019, 15_552_211)
    assert cambodia.not_stated == 2_937
    _, rows, _ = result
    khmer = [r for r in rows if r.country_key == "KHM" and r.census_label == "Khmer"]
    assert khmer[0].language_key == "cent1989"
    cham = [r for r in rows if r.country_key == "KHM" and r.census_label == "Chaam"]
    assert (cham[0].language_key, cham[0].match_method) == ("west2650", "crosswalk")


def test_immigrant_language_matched_globally(result):
    # Glottolog does not associate Vietnamese with Cambodia; the census counts it.
    _, rows, _ = result
    [vietnamese] = [r for r in rows if r.country_key == "KHM" and r.census_label == "Vietnamese"]
    assert (vietnamese.language_key, vietnamese.match_method) == ("viet1252", "global_exact")


def test_cambodia_share_and_coverage(result):
    cambodia = indicator(result, "KHM")
    denominator = cambodia.total - cambodia.not_stated
    assert cambodia.share_low_or_very_low == pytest.approx(cambodia.low_or_very_low / denominator)
    assert 0 < cambodia.coverage <= 1


def test_canada_not_mutually_exclusive(result):
    canada = indicator(result, "CAN")
    assert (canada.status, canada.share_low_or_very_low) == ("not_mutually_exclusive", None)


def test_india_undersum_counts_shortfall_as_unmatched(result, census):
    india = indicator(result, "IND")
    assert india.status != "not_mutually_exclusive"
    rows = census[census["country_key"] == "IND"]
    categories = rows.loc[rows["language"] != "Total", "value"].sum()
    assert india.unmatched >= india.total - categories


def test_ambiguous_label_unmatched(census, glottolog, languages, links, classified):
    # Glottolog lists "Cambodian" for both Khmer and Western Cham, both spoken in Cambodia.
    extra = pd.DataFrame([{"country_key": "KHM", "year": 2019, "language": "Cambodian",
                           "value": 1, "footnotes": ""}])
    _, rows, qa = compute_population_indicators(
        pd.concat([census, extra]), CROSSWALK, NameIndex.from_glottolog(glottolog, languages),
        links, classified.classifications, RELEASE_ID)
    [row] = [r for r in rows if r.census_label == "Cambodian"]
    assert (row.language_key, row.match_method) == (None, "ambiguous")
    assert ("KHM:Cambodian", "ambiguous_name") in {(i.identifier, i.issue_type) for i in qa}


def test_unmapped_census_country_goes_to_qa(countries, tmp_path):
    path = tmp_path / "census.csv"
    path.write_text(CENSUS.read_text().splitlines()[0] + "\n"
                    'Tokelau,2016,Total,Both Sexes,Total,Census,"Final figure, complete",2020,"1,499",,\n')
    df, qa = load_undata_population(path, countries)
    assert df.empty
    assert ("Tokelau", "census_country_unmapped") in {(i.identifier, i.issue_type) for i in qa}


def test_fetch_stub_raises():
    with pytest.raises(NotImplementedError, match="TODO"):
        fetch_undata_population()


def _run(census, glottolog, languages, links, classified, extra_rows):
    extra = pd.DataFrame([{"country_key": "IND", "year": 2030, "footnotes": "", **row} for row in extra_rows])
    return compute_population_indicators(
        pd.concat([census, extra]), CROSSWALK, NameIndex.from_glottolog(glottolog, languages),
        links, classified.classifications, RELEASE_ID)


def test_combined_language_categories_excluded(census, glottolog, languages, links, classified):
    # Literacy-style tables ("Arabic and French") count languages read, not first language.
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100}, {"language": "Hausa", "value": 60},
        {"language": "Hausa and English", "value": 40}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.census_year, india.status, india.share_low_or_very_low) == (2030, "combined_categories", None)


def test_none_label_is_not_a_language(census, glottolog, languages, links, classified):
    indicators, rows, qa = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100}, {"language": "None", "value": 10},
        {"language": "English", "value": 90}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert india.not_stated == 10
    assert [r.match_method for r in rows if r.census_label == "None"] == ["no_language"]
    assert not [i for i in qa if i.identifier == "IND:None"]


def test_group_names_with_and_are_not_combinations(census, glottolog, languages, links, classified):
    # Australia's census uses group labels such as "Burmese and Related Languages, nec".
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100}, {"language": "English", "value": 90},
        {"language": "Burmese and Related Languages, nec", "value": 10}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert india.status != "combined_categories"


def test_language_and_other_is_a_combination(census, glottolog, languages, links, classified):
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100}, {"language": "English", "value": 90},
        {"language": "English and Other", "value": 10}])
    assert {i.country_key: i for i in indicators}["IND"].status == "combined_categories"


def test_unmatched_labels_reported(result):
    _, _, qa = result
    assert ("KHM:Chaaraay", "census_label_unmatched") in {(i.identifier, i.issue_type) for i in qa}


def test_unmatched_not_reduced_by_excess_over_total(census, glottolog, languages, links, classified):
    # Categories may exceed the total by up to 1%; that excess must not hide unmatched people.
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 200}, {"language": "English", "value": 180},
        {"language": "Unlisted Tongue", "value": 21}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert india.unmatched == 21


@pytest.mark.parametrize("footnote, status", [
    ("The total does not equal the total population count due to multiple-response options.",
     "not_mutually_exclusive"),
    ("A person could speak more than one language.", "not_mutually_exclusive"),
    ("Data refer to language or dialect generally spoken in the household. Figures refer to number of "
     "households rather than persons.", "not_person_count"),
])
def test_footnotes_exclude_non_person_or_multiple_response_tables(census, glottolog, languages, links,
                                                                  classified, footnote, status):
    # Belize 2022 sums exactly to its Total yet is annotated as multiple-response;
    # Philippines 2020 counts households.
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100, "footnotes": footnote},
        {"language": "English", "value": 100, "footnotes": footnote}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.status, india.share_low_or_very_low) == (status, None)


@pytest.mark.parametrize("footnote", [
    "Data refer to people in private homes who identify as Indigenous or native and speak their traditional language",
    "Data refer to persons speaking indigenous languages and who are 3 years of age and over.",
    "Data refer to selected nationalities by mother tongue.",
])
def test_subgroup_only_tables_excluded(census, glottolog, languages, links, classified, footnote):
    # Argentina 2022's Total covers only Indigenous-language speakers, not the country.
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100, "footnotes": footnote},
        {"language": "English", "value": 100, "footnotes": footnote}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.status, india.share_low_or_very_low) == ("subgroup_only", None)


@pytest.mark.parametrize("label", ["Hausa AND English", "Hausa And English"])
def test_combination_detection_ignores_case(census, glottolog, languages, links, classified, label):
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 100}, {"language": "Hausa", "value": 60},
        {"language": label, "value": 40}])
    assert {i.country_key: i for i in indicators}["IND"].status == "combined_categories"


def test_counts_inconsistent_after_removing_not_stated(census, glottolog, languages, links, classified):
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 200}, {"language": "Not stated", "value": 199},
        {"language": "Hausa", "value": 2}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.status, india.share_low_or_very_low, india.coverage) == ("inconsistent_counts", None, None)


def test_rounding_excess_capped_at_one(census, glottolog, languages, links, classified):
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 1000}, {"language": "Hausa", "value": 1005}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert india.coverage == india.share_low_or_very_low == 1.0


def test_share_withheld_when_most_people_are_unmatched(census, glottolog, languages, links, classified):
    # Albania 2023: "Albanian" is an ISO macrolanguage Glottolog splits, so nobody matched and the share read 0%.
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 1000}, {"language": "Unlisted Tongue", "value": 600},
        {"language": "Hausa", "value": 400}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.status, india.share_low_or_very_low, india.coverage) == ("low_coverage", None, 0.4)


def test_share_shown_with_caution_between_half_and_most_matched(census, glottolog, languages, links, classified):
    indicators, _, _ = _run(census, glottolog, languages, links, classified, [
        {"language": "Total", "value": 1000}, {"language": "Unlisted Tongue", "value": 400},
        {"language": "Hausa", "value": 600}])
    india = {i.country_key: i for i in indicators}["IND"]
    assert (india.status, india.share_low_or_very_low) == ("partial", 0.6)
