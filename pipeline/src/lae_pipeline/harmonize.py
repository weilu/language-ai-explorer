"""Builds the canonical language, country and association tables keyed on
Glottocode (design spec sections 4.2-4.3)."""
from __future__ import annotations

from lae_pipeline.models import CountryLanguageRecord, CountryRecord, LanguageRecord, QAIssue
from lae_pipeline.sources.glottolog import GlottologTables

EXCLUDED_CATEGORIES = frozenset({"Sign_Language", "Unclassifiable", "Artificial_Language", "Bookkeeping"})
AES_EXTINCT = "6"
# Glottolog codes.csv labels for the agglomerated endangerment status values.
AES_LABELS = {"1": "not_endangered", "2": "threatened", "3": "shifting",
              "4": "moribund", "5": "nearly_extinct", "6": "extinct"}
ISOLATE = "Isolate"
# Glottolog territories the World Bank counts inside another economy, by ISO2.
TERRITORY_ECONOMY = {
    "JE": "JG", "GG": "JG",  # Jersey and Guernsey: Channel Islands
    "GF": "FR", "GP": "FR", "MQ": "FR", "RE": "FR", "YT": "FR",  # French overseas departments
}


def _exclusion_reason(glottocode: str, t: GlottologTables) -> str | None:
    category = t.categories.get(glottocode)
    if category in EXCLUDED_CATEGORIES:
        return f"category:{category}"
    if t.aes.get(glottocode) == AES_EXTINCT:
        return "aes:extinct"
    return None


def build_languages(t: GlottologTables, release_id: str) -> tuple[list[LanguageRecord], list[QAIssue]]:
    family_names = dict(zip(t.languages["ID"], t.languages["Name"]))
    records = []
    for row in t.languages[t.languages["Level"] == "language"].itertuples(index=False):
        reason = _exclusion_reason(row.ID, t)
        records.append(LanguageRecord(
            language_key=row.ID,
            glottocode=row.ID,
            iso639_3=row.ISO639P3code or None,
            name=row.Name,
            family_key=row.Family_ID or None,
            family_name=family_names.get(row.Family_ID, ISOLATE) if row.Family_ID else ISOLATE,
            macroarea=row.Macroarea or None,
            classification_path=tuple(t.classification.get(row.ID, ())),
            classification_names=tuple(family_names.get(g, g) for g in t.classification.get(row.ID, ())),
            aes_status=AES_LABELS.get(t.aes.get(row.ID, "")),
            in_scope=reason is None,
            scope_exclusion_reason=reason,
        ))
    # No QA issues arise here yet; the signature matches the other builders so
    # build() can collect issues uniformly.
    return records, []


def build_country_languages(
    t: GlottologTables,
    languages: list[LanguageRecord],
    countries: list[CountryRecord],
    release_id: str,
) -> tuple[list[CountryLanguageRecord], list[QAIssue]]:
    """Glottolog's country associations for in-scope languages. These say where a
    language is spoken, not how many speakers it has there."""
    iso3_by_iso2 = {c.iso2: c.country_key for c in countries}
    glottolog_countries = dict(zip(t.languages["ID"], t.languages["Countries"]))
    links, issues = [], []
    for lang in languages:
        if not lang.in_scope:
            continue
        linked: set[str] = set()
        for iso2 in filter(None, glottolog_countries.get(lang.language_key, "").split(";")):
            economy = TERRITORY_ECONOMY.get(iso2, iso2)
            if economy in iso3_by_iso2:
                # Several territories of one economy (Guadeloupe, Martinique) yield one link.
                if iso3_by_iso2[economy] not in linked:
                    linked.add(iso3_by_iso2[economy])
                    links.append(CountryLanguageRecord(iso3_by_iso2[economy], lang.language_key,
                                                       "glottolog" if economy == iso2 else "glottolog_territory", "glottolog"))
            else:
                issues.append(QAIssue(release_id, "glottolog", f"{lang.language_key}:{iso2}",
                                      "country_not_in_wb_list", f"{lang.name} is associated with {iso2}"))
    return links, issues
