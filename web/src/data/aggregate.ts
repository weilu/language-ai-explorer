import { TIERS } from "./format";
import type { Language, Tier } from "./types";

export interface Summary {
  total: number;
  known: number;
  lowOrVeryLow: number;
  unknown: number;
  lowShare: number | null;
  measured: number;
  measuredLow: number;
  measuredVeryLow: number;
  speakerShareLow: number | null;
  speakerShareVeryLow: number | null;
  tierCounts: Record<Tier, number>;
}

const isLow = (tier: Tier) => tier === "very_low" || tier === "low";

// Measured means both a word count and a speaker estimate: the set the chart plots.
export const isMeasured = (l: Language) => l.plottable && l.words !== null && l.speakers !== null;

// Same rule as pipeline aggregate._summarise: the share's denominator is
// languages with a measured tier, so "no measurement" never counts as low.
export function summarise(languages: Language[]): Summary {
  const tierCounts = Object.fromEntries(TIERS.map((t) => [t, 0])) as Record<Tier, number>;
  for (const language of languages) tierCounts[language.tier] += 1;
  const unknown = tierCounts.unknown;
  const known = languages.length - unknown;
  const lowOrVeryLow = tierCounts.very_low + tierCounts.low;
  // BYOL estimates are global and count multilingual people once per language,
  // so these weight languages by speakers; they are not shares of people.
  const measured = languages.filter(isMeasured);
  const speakers = (ls: Language[]) => ls.reduce((t, l) => t + l.speakers!, 0);
  const low = measured.filter((l) => isLow(l.tier));
  const veryLow = measured.filter((l) => l.tier === "very_low");
  const all = speakers(measured);
  return {
    total: languages.length, known, lowOrVeryLow, unknown, lowShare: known ? lowOrVeryLow / known : null,
    measured: measured.length, measuredLow: low.length, measuredVeryLow: veryLow.length,
    speakerShareLow: all ? speakers(low) / all : null, speakerShareVeryLow: all ? speakers(veryLow) / all : null,
    tierCounts,
  };
}
