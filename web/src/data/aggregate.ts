import { TIERS } from "./format";
import type { Language, Tier } from "./types";

export interface Summary {
  total: number;
  known: number;
  lowOrVeryLow: number;
  unknown: number;
  lowShare: number | null;
  tierCounts: Record<Tier, number>;
}

// Measured means both a word count and a speaker estimate, zero included; the
// log-scale chart plots only the positive ones (`plottable`).
export const isMeasured = (l: Language) => l.words !== null && l.speakers !== null;

// Same rule as pipeline aggregate._summarise: the share's denominator is
// languages with a measured tier, so "no measurement" never counts as low.
export function summarise(languages: Language[]): Summary {
  const tierCounts = Object.fromEntries(TIERS.map((t) => [t, 0])) as Record<Tier, number>;
  for (const language of languages) tierCounts[language.tier] += 1;
  const unknown = tierCounts.unknown;
  const known = languages.length - unknown;
  const lowOrVeryLow = tierCounts.very_low + tierCounts.low;
  return {
    total: languages.length, known, lowOrVeryLow, unknown, lowShare: known ? lowOrVeryLow / known : null,
    tierCounts,
  };
}
