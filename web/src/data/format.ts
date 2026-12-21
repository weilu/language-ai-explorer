import type { PopulationStatus, Tier, UnplottedReason } from "./types";

const DASH = "—";
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return DASH;
  return value < 1000 ? String(value) : compact.format(value);
}

export function formatShare(value: number | null | undefined): string {
  if (value === null || value === undefined) return DASH;
  return `${Math.round(value * 100)}%`;
}

export const TIERS: Tier[] = ["very_low", "low", "medium", "high", "unknown"];

// "Unknown" means no measurement exists; it is never presented as extreme-low.
export const TIER_LABEL: Record<Tier, string> = {
  very_low: "Extreme-low",
  low: "Low",
  medium: "Mid",
  high: "High",
  unknown: "No measurement",
};

export const UNPLOTTED_TEXT: Record<UnplottedReason, string> = {
  no_word_count: "no text-data measurement",
  zero_words: "measured zero words",
  no_speaker_estimate: "no speaker estimate",
};

export const POPULATION_STATUS_TEXT: Record<PopulationStatus, string> = {
  available: "Census coverage is high enough to report the share.",
  partial: "Shown with caution: under 80% of the census population could be matched to a classified language, so the true share may be higher.",
  low_coverage: "Not shown: fewer than half of the people in this census could be matched to a classified language, so a share would mislead.",
  not_mutually_exclusive:
    "Not shown: this census counts people once per language they report, so shares of people can’t be computed.",
  combined_categories:
    "Not shown: this census groups people by combinations of languages (for example “Arabic and French”), not by a single first language.",
  not_person_count: "Not shown: this census table counts households rather than people.",
  subgroup_only: "Not shown: this census table covers only one population group, not the whole country.",
  inconsistent_counts: "Not shown: the census categories don’t add up to the reported total.",
};

// Keyed by the pipeline's QA issue_type; a type missing here falls back to its raw name.
export const QA_ISSUE_TEXT: Record<string, string> = {
  unmatched_iso: "A language code in this source that matches no language in scope: it may be retired, a dialect, or excluded from scope.",
  unmatched_iso_macrolanguage: "A macrolanguage code (such as Arabic or Malay) that covers several languages; its data can’t be split among them, so it’s left out.",
  country_not_in_wb_list: "Glottolog places the language in a territory outside the World Bank’s list of economies; that country link is left out.",
  census_country_unmapped: "A census table for a country or area outside the World Bank’s list; it isn’t used.",
  census_label_unmatched: "A census language label that couldn’t be matched to a language; its people lower that country’s coverage.",
  ambiguous_name: "A census label that could mean several languages; it’s left unmatched rather than guessed.",
  equate_out_of_scope: "An EQUATE language that isn’t among this release’s languages; its score isn’t shown.",
  joshi_conflict: "Joshi et al. (2020) list names for the same language under different classes; no class is shown.",
  joshi_unmatched: "A language name in Joshi et al. (2020) that couldn’t be matched to a single Glottolog language.",
  nllb2022_script_conflict: "A language with different levels for different scripts; the best-resourced script’s level is shown.",
  omt_script_conflict: "A language with different levels for different scripts; the best-resourced script’s level is shown.",
  opus_variant_skipped: "An OPUS code for a regional or script variant (such as pt_BR); only plain language codes are counted.",
  urielplus_missing: "A language URIEL+ has no typological data for, so no related languages can be suggested.",
};

const approx = new Intl.NumberFormat("en", { notation: "compact", compactDisplay: "long", maximumSignificantDigits: 2 });

// For sentences: "83 million", "6.6 billion".
export function formatApprox(value: number): string {
  return approx.format(value);
}
