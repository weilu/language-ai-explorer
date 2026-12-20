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

// "Unknown" means no measurement exists; it is never presented as very low.
export const TIER_LABEL: Record<Tier, string> = {
  very_low: "Very low",
  low: "Low",
  medium: "Medium",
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
  partial: "Shown with caution: under 80% of the census population could be matched to a classified language.",
  not_mutually_exclusive:
    "Not shown: this census counts people once per language they report, so shares of people can’t be computed.",
  combined_categories:
    "Not shown: this census groups people by combinations of languages (for example “Arabic and French”), not by a single first language.",
  not_person_count: "Not shown: this census table counts households rather than people.",
  subgroup_only: "Not shown: this census table covers only one population group, not the whole country.",
  inconsistent_counts: "Not shown: the census categories don’t add up to the reported total.",
};
